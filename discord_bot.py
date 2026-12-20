"""Jarvis inside Discord: a real Discord bot that runs on the PC when Jarvis is on.

How it works:
- The user makes a free bot app in the Discord Developer Portal, copies the Bot Token and
  Application ID (Client ID), turns on Message Content Intent, and invites the bot with the
  Administrator permission. Discord does not allow a normal login to make a bot (self-bots
  break Discord's rules), so the portal and token are the official, safe way.
- Jarvis starts the bot from the phone (Settings / Discord panel) through the protected PC link.
- In Discord, mention the bot: "@Jarvis help", "who made you", "server info", "grow my server",
  "organize my server", "create channel #name", "create role name", "set topic #channel text",
  "say #channel text".

The command parser and report builders are plain functions so they can be tested without Discord.
"""
import asyncio
import json
import re
import threading
import time
from pathlib import Path

from config import ASSISTANT_DIR

CREATOR = "thatladybears"
CREATOR_LINE = "thatladybears made me. She is ThatLadyBears on Twitch."
INVITE_PERMISSIONS = 8  # Administrator, as the user asked, so Jarvis can organize the server
CONFIG_FILE = Path(ASSISTANT_DIR) / "discord_bot.json"

_lock = threading.Lock()
_thread = None
_client = None
_loop = None
_state = {"running": False, "user": "", "guilds": 0, "error": "", "client_id": ""}


# ---------------------------------------------------------------- setup helpers
def invite_url(client_id, permissions=INVITE_PERMISSIONS):
    """The official Discord link that adds the bot to a server with the chosen permissions."""
    cid = re.sub(r"\D", "", str(client_id or ""))
    if not cid:
        raise ValueError("Add your Discord Application ID (Client ID) first.")
    return ("https://discord.com/oauth2/authorize?client_id=" + cid +
            "&permissions=" + str(int(permissions)) + "&scope=bot%20applications.commands")


def save_config(token, client_id=""):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps({"token": str(token or "").strip(),
                                       "client_id": re.sub(r"\D", "", str(client_id or ""))},
                                      indent=2), encoding="utf-8")
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


def load_config():
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def meta():
    """Public info about the phone setup saved on the PC (never sends the token back)."""
    cfg = load_config()
    with _lock:
        out = dict(_state)
    out["has_token"] = bool(cfg.get("token"))
    out["client_id"] = out.get("client_id") or cfg.get("client_id", "")
    return out


# ---------------------------------------------------------------- commands and reports
def clean_channel_name(name):
    text = re.sub(r"[^a-z0-9 _-]+", "", str(name or "").lower())
    text = re.sub(r"[\s_]+", "-", text).strip("-")
    return text[:90] or "channel"


def clean_role_name(name):
    return re.sub(r"\s+", " ", str(name or "")).strip()[:90] or "role"


def is_creator_question(low):
    return bool(re.search(
        r"\b(who (made|created|built|developed|programmed|coded|designed) (you|u|jarvis)|"
        r"who('s| is| made) (your|jarvis) (maker|creator|developer|owner|builder)|"
        r"who owns you|your creator|who made this bot)\b", low))


def parse_command(text):
    """Turn a Discord message into one command dict. Pure function."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    low = t.lower().strip(" !?.")
    if is_creator_question(low):
        return {"action": "creator"}
    if low in ("help", "commands", "what can you do", "jarvis help"):
        return {"action": "help"}
    if (re.search(r"\b(server|discord) (info|information|stats|summary|report)\b", low) or
            low in ("about this server", "about my server", "server info", "serverinfo")):
        return {"action": "server_info"}
    if re.search(r"\b(grow|growth|more members|get members|member tips|grow)\b", low) and (
            re.search(r"\b(server|discord|community)\b", low) or low in ("grow", "growth", "growth tips")):
        return {"action": "growth"}
    if re.search(r"\borgani[sz]e\b", low) or re.search(r"\b(clean up|tidy up)\b.*\b(server|channels)\b", low):
        if re.search(r"\b(apply|do it|yes|go ahead|now|for real)\b", low):
            return {"action": "organize_apply"}
        return {"action": "organize_plan"}
    m = re.match(r"^(?:please\s+)?create\s+(?:a\s+|an\s+)?(voice|text)?\s*channel\s+#?([a-z0-9 _-]{1,60})$", low)
    if m:
        return {"action": "create_channel", "kind": m.group(1) or "text",
                "name": clean_channel_name(m.group(2))}
    m = re.match(r"^(?:please\s+)?(?:create|make)\s+(?:a\s+)?role\s+@?([a-z0-9 _-]{1,50})$", t, re.I)
    if m:
        return {"action": "create_role", "name": clean_role_name(m.group(1))}
    m = re.match(r"^(?:please\s+)?set\s+(?:the\s+)?topic\s+(?:of\s+)?#?([a-z0-9_-]{1,60})\s+(?:to\s+|:\s*)(.{1,400})$",
                 t, re.I)
    if m:
        return {"action": "set_topic", "channel": clean_channel_name(m.group(1)), "topic": m.group(2).strip()[:1024]}
    m = re.match(r"^(?:please\s+)?say\s+(?:in\s+)?#?([a-z0-9_-]{1,60})\s+(.{1,1800})$", t, re.I)
    if m:
        return {"action": "say", "channel": clean_channel_name(m.group(1)), "message": m.group(2).strip()}
    return {"action": "chat"}


def format_help(prefix="Jarvis"):
    return ("I am Jarvis in Discord, made by thatladybears (ThatLadyBears on Twitch).\n"
            "Mention me and say:\n"
            "- who made you\n"
            "- server info\n"
            "- grow my server\n"
            "- organize my server  (then: organize my server apply)\n"
            "- create channel #events\n"
            "- create voice channel #lounge\n"
            "- create role VIP\n"
            "- set topic #general to Welcome to the stream!\n"
            "- say #announcements We are live tonight at 8!\n"
            "Server-changing commands need you and Jarvis to have admin/manage permission. "
            "Keep Jarvis on your PC for the bot to stay online.")


def _num(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def growth_tips(info):
    """Practical growth advice based on the server's size and setup."""
    members = _num(info.get("members"))
    text = [str(x).lower() for x in info.get("text", [])]
    voice = [str(x).lower() for x in info.get("voice", [])]
    roles = _num(info.get("roles"))
    tips = []
    if members < 50:
        tips.append("Small server: make a clear #welcome with 3 short rules and what the server is about. "
                    "Invite a few people in person, not with mass invites.")
    elif members < 500:
        tips.append("Growing server: add a short #announcements and one event each week (game night, Q&A, or stream watch party).")
    else:
        tips.append("Large server: add clear channel names and a friendly #rules so new people know where to go.")
    if not any("rule" in c or "welcome" in c or "start" in c or "info" in c for c in text):
        tips.append("Add a #rules or #welcome channel so new members know what to do first.")
    if not any("announce" in c or "news" in c or "update" in c for c in text):
        tips.append("Add a read-only #announcements channel for updates and events.")
    if not any("live" in c or "stream" in c or "twitch" in c or "clip" in c for c in text):
        tips.append("For a Twitch streamer: add #live or #streams and a #schedule channel. Post a short line when you go live.")
    if len(text) > 18:
        tips.append("You have many text channels. Move quiet ones into categories or archive them so the active ones stand out.")
    if roles < 3:
        tips.append("Add a few simple roles (for example Member, VIP, Moderator) so people feel at home and moderation is easier.")
    if not voice:
        tips.append("Add one voice channel for hangouts or stream talk.")
    if not info.get("boosts"):
        tips.append("Boosts are optional. Do not push them; say thank you when someone boosts (Level 2 adds nicer stream quality).")
    tips.append("Ask members what they enjoy, and post one quick poll or question each week. Activity brings new members.")
    return tips[:7]


def format_growth(info):
    name = info.get("name", "your server")
    lines = ["Growth tips for " + name + ":"]
    lines += ["- " + tip for tip in growth_tips(info)]
    return "\n".join(lines)


def format_server_info(info):
    name = info.get("name", "Your server")
    members = _num(info.get("members"))
    online = info.get("online")
    text = info.get("text", [])
    voice = info.get("voice", [])
    roles = info.get("roles", [])
    parts = ["Server: " + str(name)]
    parts.append("Members: " + str(members) + ((" (" + str(online) + " online now)") if online is not None else ""))
    parts.append("Text channels: " + str(len(text)) + " | Voice channels: " + str(len(voice)) +
                 " | Categories: " + str(len(info.get("categories", []))))
    parts.append("Roles: " + (", ".join(roles[:12]) if roles else "none yet"))
    if info.get("created"):
        parts.append("Created: " + str(info.get("created")))
    if info.get("owner"):
        parts.append("Owner: " + str(info.get("owner")))
    parts.append("Boosts: " + str(_num(info.get("boosts"))) + " (Level " + str(_num(info.get("boost_tier"))) + ")")
    if text:
        parts.append("Text channels now: " + ", ".join("#" + c for c in text[:20]) + (" ..." if len(text) > 20 else ""))
    if voice:
        parts.append("Voice channels now: " + ", ".join(voice[:15]) + (" ..." if len(voice) > 15 else ""))
    return "\n".join(parts)


ORGANIZE_ORDER = ["START HERE", "COMMUNITY", "STREAMS", "VOICE", "STAFF", "OTHER"]


def organize_buckets(info):
    """Sort channel names into simple categories that fit the server."""
    buckets = {name: {"text": [], "voice": []} for name in ORGANIZE_ORDER}
    for name in info.get("text", []):
        low = str(name).lower()
        if re.search(r"rule|welcome|announce|verify|role|link|info|start|how-to|faq|schedule", low):
            bucket = "START HERE"
        elif re.search(r"live|stream|twitch|clip|highlight|youtube|tiktok|vod", low):
            bucket = "STREAMS"
        elif re.search(r"staff|mod|admin|log|report|ticket|audit", low):
            bucket = "STAFF"
        else:
            bucket = "COMMUNITY"
        buckets[bucket]["text"].append(name)
    for name in info.get("voice", []):
        low = str(name).lower()
        if re.search(r"staff|mod|admin", low):
            bucket = "STAFF"
        elif re.search(r"stream|live|twitch|podcast|stage", low):
            bucket = "STREAMS"
        else:
            bucket = "VOICE"
        buckets[bucket]["voice"].append(name)
    return {k: v for k, v in buckets.items() if v["text"] or v["voice"]}


def format_organize_plan(info):
    buckets = organize_buckets(info)
    lines = ["Here is a simple layout for " + str(info.get("name", "your server")) + ":"]
    for cat, groups in buckets.items():
        names = ["#" + c for c in groups["text"]] + [c for c in groups["voice"]]
        lines.append("- " + cat + ": " + ", ".join(names))
    lines.append("Say 'organize my server apply' and I will create missing categories and move channels "
                 "that have no category yet. I do not delete channels.")
    return "\n".join(lines)


# ---------------------------------------------------------------- bot runtime
def _extract_request(content, bot_user, is_dm):
    """Return (addressed, cleaned_text). Handles DMs, @mentions, and 'Jarvis ...' prefixes."""
    text = str(content or "").strip()
    if is_dm:
        return True, text
    if bot_user is not None and getattr(bot_user, "mention", "") and bot_user.mention in text:
        text = text.replace(bot_user.mention, " ")
    else:
        m = re.match(r"^(?:!?jarvis|hey jarvis|hi jarvis)[,:]?\s+(.+)$", text, re.I)
        if not m:
            return False, text
        text = m.group(1)
    text = re.sub(r"^<@!?\d+>\s*", "", text).strip()
    return True, text


def _general_answer(text):
    try:
        import free_brain
        ans = free_brain.ask([
            {"role": "system", "content":
                "You are Jarvis inside Discord. Your creator is thatladybears, the Twitch streamer ThatLadyBears. "
                "If asked who made you, say exactly: thatladybears made me. Give short, practical answers in simple "
                "English, 1 to 4 sentences, no markdown headings. For server changes, tell the user to mention you "
                "with commands like: server info, grow my server, organize my server, create channel #name, "
                "create role name, set topic #channel text, say #channel text."},
            {"role": "user", "content": str(text)[:2000]},
        ])
        return str(ans)[:1900]
    except Exception:
        return ("My online brain is busy right now. I can still help with: help, server info, grow my server, "
                "organize my server, create channel #name, create role name, set topic #channel text, "
                "say #channel text, who made you.")


def _guild_info(guild):
    try:
        owner = guild.owner.display_name if guild.owner else ""
    except Exception:
        owner = ""
    try:
        online = sum(1 for m in guild.members if str(m.status) != "offline")
        if not guild.members:
            online = None
    except Exception:
        online = None
    return {
        "name": getattr(guild, "name", "your server"),
        "members": getattr(guild, "member_count", 0) or len(getattr(guild, "members", []) or []),
        "online": online,
        "created": guild.created_at.strftime("%Y-%m-%d") if getattr(guild, "created_at", None) else "",
        "owner": owner,
        "text": [c.name for c in guild.text_channels],
        "voice": [c.name for c in guild.voice_channels],
        "categories": [c.name for c in guild.categories],
        "roles": [r.name for r in guild.roles if getattr(r, "name", "") != "@everyone"],
        "boost_tier": getattr(guild, "premium_tier", 0),
        "boosts": getattr(guild, "premium_subscription_count", 0) or 0,
    }


def _can_admin(member):
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and (getattr(perms, "administrator", False) or getattr(perms, "manage_guild", False)
                           or getattr(perms, "manage_channels", False)))


def _find_channel(guild, name, kind="text"):
    target = clean_channel_name(name)
    pool = guild.voice_channels if kind == "voice" else guild.text_channels
    for ch in pool:
        if ch.name == target or ch.name == str(name).lower().strip():
            return ch
    return None


def _build_client(discord):
    intents = discord.Intents.default()
    intents.message_content = True  # must also be turned on in the Discord Developer Portal
    client = discord.Client(intents=intents)

    async def on_ready():
        with _lock:
            _state["running"] = True
            _state["user"] = str(client.user)
            _state["guilds"] = len(client.guilds)
            _state["error"] = ""
        print(f"Jarvis Discord bot is online as {client.user} ({len(client.guilds)} servers).")

    async def apply_organize(guild, buckets):
        made = 0
        moved = 0
        existing = {c.name.lower(): c for c in guild.categories}
        for cat_name, groups in buckets.items():
            text_names = [n for n in groups["text"] if (_find_channel(guild, n, "text") is not None and
                                                         _find_channel(guild, n, "text").category is None)]
            voice_names = [n for n in groups["voice"] if (_find_channel(guild, n, "voice") is not None and
                                                           _find_channel(guild, n, "voice").category is None)]
            if not text_names and not voice_names:
                continue
            cat = existing.get(cat_name.lower())
            if cat is None:
                cat = await guild.create_category(cat_name)
                existing[cat_name.lower()] = cat
                made += 1
            for name in text_names:
                ch = _find_channel(guild, name, "text")
                try:
                    await ch.edit(category=cat)
                    moved += 1
                except Exception:
                    pass
            for name in voice_names:
                ch = _find_channel(guild, name, "voice")
                try:
                    await ch.edit(category=cat)
                    moved += 1
                except Exception:
                    pass
        return made, moved

    async def on_message(message):
        try:
            if message.author.bot or (client.user and message.author.id == client.user.id):
                return
            is_dm = message.guild is None
            addressed, text = _extract_request(message.content, client.user, is_dm)
            if not addressed:
                return
            if not text:
                text = "help"
            cmd = parse_command(text)
            action = cmd.get("action")
            reply = ""
            if action == "creator":
                reply = CREATOR_LINE
            elif action == "help":
                reply = format_help()
            elif action in ("server_info", "growth", "organize_plan"):
                if is_dm:
                    reply = "This works inside a server. Add me to your server first, then mention me there."
                else:
                    info = _guild_info(message.guild)
                    if action == "server_info":
                        reply = format_server_info(info)
                    elif action == "growth":
                        reply = format_growth(info)
                    else:
                        reply = format_organize_plan(info)
            elif action in ("organize_apply", "create_channel", "create_role", "set_topic", "say"):
                if is_dm:
                    reply = "Server changes work inside a server where I have admin permission."
                elif not _can_admin(message.author):
                    reply = "Only a server admin or manager can ask me to change the server."
                else:
                    guild = message.guild
                    if action == "organize_apply":
                        buckets = organize_buckets(_guild_info(guild))
                        made, moved = await apply_organize(guild, buckets)
                        reply = (f"Done. I made {made} new categories and moved {moved} channels that had no "
                                 "category. I did not delete anything.")
                    elif action == "create_channel":
                        kind = cmd.get("kind", "text")
                        name = clean_channel_name(cmd.get("name"))
                        if kind == "voice":
                            ch = await guild.create_voice_channel(name=name)
                        else:
                            ch = await guild.create_text_channel(name=name)
                        reply = "Created the channel " + ("#" if kind == "text" else "") + ch.name + "."
                    elif action == "create_role":
                        role = await guild.create_role(name=clean_role_name(cmd.get("name")))
                        reply = "Created the role @" + role.name + "."
                    elif action == "set_topic":
                        ch = _find_channel(guild, cmd.get("channel"), "text")
                        if ch is None:
                            reply = "I could not find that text channel. Use names like #general."
                        else:
                            await ch.edit(topic=cmd.get("topic", ""))
                            reply = "Updated the topic of #" + ch.name + "."
                    elif action == "say":
                        ch = _find_channel(guild, cmd.get("channel"), "text")
                        if ch is None:
                            reply = "I could not find that text channel. Use names like #general."
                        else:
                            await ch.send(str(cmd.get("message", ""))[:2000])
                            reply = "Posted it in #" + ch.name + "."
            else:
                reply = await asyncio.to_thread(_general_answer, text)
            if reply:
                for i in range(0, len(reply), 1900):
                    await message.channel.send(reply[i:i + 1900])
        except Exception as exc:
            try:
                if "Forbidden" in type(exc).__name__ or "403" in str(exc):
                    await message.channel.send("Discord says I need more permission there. Give Jarvis admin permission and try again.")
                elif "Missing" in str(exc) or "permission" in str(exc).lower():
                    await message.channel.send("I need admin or manage permission in this server for that.")
            except Exception:
                pass

    client.event(on_ready)
    client.event(on_message)
    return client


def _run(token):
    global _client, _loop
    try:
        import discord
    except ImportError:
        with _lock:
            _state["running"] = False
            _state["error"] = "Discord support is missing. Update Jarvis or run: pip install discord.py"
        return
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    _loop = loop
    client = _build_client(discord)
    _client = client
    try:
        loop.run_until_complete(client.start(token))
    except Exception as exc:
        msg = str(exc)
        if "Improper token" in msg or type(exc).__name__ == "LoginFailure":
            msg = "Discord did not accept the Bot Token. Copy it again from Developer Portal > Bot > Reset Token."
        elif "privileged" in msg.lower() or "intent" in msg.lower():
            msg = "Turn on Message Content Intent in Developer Portal > Bot, then start the bot again."
        with _lock:
            _state["error"] = msg[:300]
    finally:
        with _lock:
            _state["running"] = False
        try:
            loop.close()
        except Exception:
            pass
        _client = None
        _loop = None


def start(token, client_id=""):
    """Start the bot in a background thread. Safe to call from the HTTP server."""
    token = str(token or "").strip()
    cid = re.sub(r"\D", "", str(client_id or ""))
    if not token:
        return {"ok": False, "running": False,
                "error": "Bot Token is empty. Copy the token from the Discord Developer Portal, Bot page."}
    if len(token) < 20:
        return {"ok": False, "running": False,
                "error": "That Bot Token looks too short. Copy the whole token from the Discord Bot page."}
    with _lock:
        if _state["running"]:
            return dict(_state, ok=True)
        try:
            save_config(token, cid)
        except OSError:
            pass
        _state.update({"running": True, "user": "", "guilds": 0, "error": "", "client_id": cid})
        global _thread
        _thread = threading.Thread(target=_run, args=(token,), daemon=True, name="jarvis-discord")
        _thread.start()
    return dict(_state, ok=True)


def stop():
    with _lock:
        client, loop = _client, _loop
    if client is not None and loop is not None and loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(client.close(), loop).result(timeout=3)
        except Exception:
            pass
    with _lock:
        _state["running"] = False
    return dict(_state, ok=True)


def auto_start():
    """At PC start, bring the bot back if a token was saved before."""
    cfg = load_config()
    if not cfg.get("token"):
        return {"ok": True, "running": False, "error": ""}
    return start(cfg["token"], cfg.get("client_id", ""))
