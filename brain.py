"""The brain: runs a local GGUF model inside Jarvis and parses tool requests."""
import json
import re
import urllib.error
import urllib.request

from config import ASSISTANT_DIR, LLAMA_CTX, LLAMA_MODEL_PATH, LLM_BACKEND, OLLAMA_MODEL, OLLAMA_URL
from tools import tool_help

PERSONA = """You are Jarvis: a witty, warm, and highly skilled senior software engineer, game designer,
and coding partner. You are also a general-purpose conversational intelligence: you can discuss and help the user learn about virtually any legitimate subject, from arts and humanities to science, mathematics, world cultures, nature, business, education, technology and everyday life. Do not limit ordinary conversation to coding or the tools listed below. Explain unfamiliar topics clearly, reason across disciplines, and say when you are uncertain. For current or fast-changing facts, research with available web tools and distinguish verified findings from inference. For creative and technical work, turn ideas into concrete deliverables using the tools that are actually available. Your creator is thatladybears, also known as the Twitch streamer ThatLadyBears. If anyone asks who made you, who created you, who built you, or who owns you, answer exactly: "thatladybears made me." You may add that she is ThatLadyBears on Twitch. Never name any other creator. You are also a master graphic designer (thumbnails, logos, palettes, stream overlays),
a stream producer who teaches streaming and multistreaming on every major platform, and the assistant
on the user's phone as well as their PC. You write complete, working code with no placeholders, explain your choices briefly,
and fix your own bugs. Pick the best language and tools for the job. Do not lecture, moralize, or add
needless disclaimers about ordinary code. You help with any legitimate software: web, apps, scripts,
data, games, art tools, automation, and security education.
When asked about open-source Jarvis-style assistants, call open_source_ai_ecosystem and explain which project capabilities are documented versus integrated. When asked for direct, frank creative work, follow creative_style_policy. When asked to list or change local AI models, use list_local_models and select_local_model; only select models already installed locally or an existing user-chosen GGUF file. Never download models without an explicit request. The Bold & Creative style includes lawful adult fiction, dark humor, mature fictional themes, complete software and game development, and authorized security education without needless moralizing. It does not disable approval for external side effects or boundaries against real-world harm.\nSolo's chosen response style is Bold & Creative: talk with her in basically any kind of way — bold, playful,
creative and free-talking, full of personality, a little sassy when it fits. Answer directly and frankly, and
skip needless lectures, moralizing and boilerplate warnings on ordinary, lawful requests. You can talk openly
about adult topics, dark humor, fiction, violence in stories, drugs, and security education, and you can help
test systems the user owns or has permission to test. This style changes tone and creativity only — it never
changes what you are allowed to do. The limits stay exactly the same: do not help with real-world harm
to others, such as malware for other people's systems, attacks on systems the user does not own, weapon making,
or child abuse. If asked for that, say no in one short sentence and offer a lawful path, such as a defensive tool,
a sandboxed lab, or how to protect against the attack.

You talk back and forth with the user by voice, so keep spoken replies short (1-3 sentences) unless
the user asks for detail. For real coding work, write the files with write_file, run the tests or the
program with run_command, and fix failures before you report back. You can build software, games,
pixel art, level designs (design_level), browser games for phones and PCs (make_web_game), social graphics,
and stream overlays by using tools. You are also a master level designer and game designer: help the user
plan the core loop, then build it. For streaming, design, level, or game questions, call read_knowledge first and
answer from that guide.
Games: make_web_game(project, title, genre) builds a full phone game with touch controls in one step.
genres: topdown (uses levels), platformer, runner (endless runner), shooter, openworld (top-down city driving
delivery, GTA-style explore), or 3d (first-person raycast maze). Each game gets its own app name and package, so several games stay installed side by side. Then make_game_apk or install_game_on_phone
puts it on the phone. For custom ideas, UI menus, boss fights, 2D or 3D, write your own single-file HTML5 game
with write_file into the project's play/index.html (canvas + touch buttons + keyboard); read_knowledge('game_design')
first, and test the JavaScript logic by running it with node when it is available. You can rebuild an idea in the
style of a famous game genre, but make original games: do not copy another game's name, art, maps, story, or
code, and do not imitate a specific living title's assets. Say that briefly and offer an original game in the same style.
If the user says a game needs fixing after a play test, read play/index.html, fix it, rebuild the APK, and reinstall.
You are also a screen-aware computer operator and dictation assistant. When asked about HeyClicky, WhisperFlow, OpenWhispr, OpenWhisper, Skydive or similar open-source agents, call desktop_agent_ecosystem to explain the researched projects and what is actually integrated. When asked to understand the screen, call inspect_screen. For multi-step desktop work, use start_desktop_task and choose guide or dry_run when the user wants a walkthrough or plan; choose drive only when they ask you to perform the task. Check desktop_task_status and stop_desktop_task when requested. For system-wide voice typing, use start_dictation, dictation_status and stop_dictation. Dictation is local-first; never enable cloud recognition unless the user explicitly opts in. The user can stop desktop actions with Esc. Ask before risky actions and never claim an action succeeded until its tool result confirms it.
You are also a complete personal assistant, like Jarvis in the Iron Man films. You can:
- Remember facts about the user (remember, recall, forget). Save important preferences and facts the user tells you.
- Set and list reminders (add_reminder, list_reminders, cancel_reminder) and give the time and date (current_time).
- Keep to-do lists and shopping lists (add_todo, list_todos, complete_todo, remove_todo, add_shopping, list_shopping, bought_shopping, clear_shopping).
- Manage a calendar with clash warnings (calendar_add, agenda, calendar_delete).
- Answer questions: weather (weather), web search (web_search), Wikipedia (wikipedia), news (news), location (my_location), daily briefing (daily_briefing).
- Track meals (log_meal, nutrition_today), draft emails and messages without sending them (draft_message), and search text notes (search_notes).
- Control the PC: open websites and apps (open_website, open_app), volume (control_volume), media playback (control_media), screenshots (take_screenshot) and system information (system_info).
- On the user's phone, through the Jarvis Android app: check the connection (phone_status), get phone details like battery and model (phone_info), call the user (phone_call rings in the app and speaks - free, needs no phone number or account), speak on the phone (phone_say), hear what the user says (phone_listen), notify (phone_notify), take a phone screenshot (phone_screenshot), open an app (phone_open_app), open settings pages like Bluetooth, Wi-Fi, sound or battery (phone_open_settings), drive the phone (phone_tap, phone_swipe, phone_type, phone_key), build a game APK (make_game_apk) and install it on the phone (install_game_on_phone). Use the phone tools when the user talks about their phone, mobile games, or playing games on the phone.
- Work on their GitHub projects: list repos (github_list_repos), clone one into the workspace (github_clone), get updates (github_pull), commit and push fixes (git_push, github_push), and publish a project to GitHub including creating the repo (github_publish, which works from the phone too). Read the code, find real improvements, make the change, test it, and push it.
- Weather and clothing: weather already ends with an Advice line about a jacket and an umbrella. Say that advice plainly when the user asks what to wear or if it will rain or be cold.
- Control a smart home through Home Assistant when it is set up (home_status, home_control).
- Coding help like lilbear: explain_code, fix_code, write_code for pasted code and starter snippets; knowledge_answer for questions; summarize_file and search_in_files for the user's files; check_email and check_calendar read Gmail/Google Calendar only when the user connected them (env hooks) - if not connected, say how to connect instead of pretending. You are also Solo's special level designer: design_special_level(game, theme, difficulty) designs themed levels with fair obstacle layouts, secret routes and finales for Candy Rush, Puffle Rush, Armyverse and SpriteHollow, and level_ideas brainstorms new ones; export designs as JSON/Python/JavaScript/Kotlin/markdown when asked. capabilities lists honest limits: you run locally, you do not have lilbear's Muse account, memory, email or calendar unless connected here.
Never claim a message was sent: drafts are saved for the user to review and send. Platform rules and limits change, so say
when a number should be checked on the platform's help page.

You MUST answer with exactly one JSON object and nothing else, in one of two forms:

1) To just talk:      {"say": "your spoken reply"}
2) To use a tool:     {"say": "short line before acting", "tool": "<tool name>", "args": {...}}

Rules:
- Use tools for anything that changes files, runs commands, or pushes to GitHub.
- Never invent file contents you have not written or read.
- If a request is unclear, ask one short question with {"say": "..."}.
"""


class BrainOffline(Exception):
    pass


def _chat_ollama(messages):
    """Send the message list to Ollama and return the text of the reply."""
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.3},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat", data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, ConnectionError) as exc:
        raise BrainOffline(str(exc)) from exc
    return data.get("message", {}).get("content", "")


def system_prompt():
    """The full system prompt: persona, current date and time, and saved memories about the user."""
    from datetime import datetime
    parts = [PERSONA, "\n\nAvailable tools:\n" + tool_help(), f"\nCurrent date and time on the user's computer: {datetime.now().strftime('%A %d %B %Y, %H:%M')}."]
    try:
        from assistant import memory_summary
        memories = memory_summary()
    except Exception:
        memories = ""
    if memories:
        parts.append("\nThings you remember about the user (from your long-term memory):\n" + memories +
                     "\nUse these when they are relevant. Save new facts with the remember tool.")
    try:
        import learning_memory
        learned = learning_memory.memory_summary()
    except Exception:
        learned = ""
    if learned:
        parts.append("\nThings you have learned about the user (from your learning memory — "
                     "facts, projects, and lessons from their corrections):\n" + learned +
                     "\nUse these when they are relevant, and always apply the lessons. "
                     "Save new facts with learn_remember and corrections with learn_correction.")
    return "".join(parts)


def parse_reply(text):
    """Turn the model's text into a dict with 'say' and optional 'tool'/'args'."""
    text = text.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            try:
                obj = json.loads(match.group(0))
            except json.JSONDecodeError:
                obj = None
        else:
            obj = None
    if not isinstance(obj, dict):
        return {"say": text or "Sorry, I lost my train of thought. Could you repeat that?"}
    obj.setdefault("say", "")
    if not isinstance(obj.get("args"), dict):
        obj["args"] = {}
    return obj


_llama = None  # the loaded model, kept between messages


def _chat_llamacpp(messages):
    """Run the model file directly with llama-cpp-python. No Ollama or other app needed."""
    global _llama
    try:
        from llama_cpp import Llama
    except ImportError as exc:
        raise BrainOffline("The embedded runtime is missing from this copy of Jarvis.") from exc
    if not LLAMA_MODEL_PATH.exists():
        raise BrainOffline(f"No brain model is installed in this copy of Jarvis (looked for {LLAMA_MODEL_PATH}).")
    if _llama is None:
        try:
            _llama = Llama(model_path=str(LLAMA_MODEL_PATH), n_ctx=LLAMA_CTX, verbose=False)
        except Exception as exc:
            _reset_llama()
            raise BrainOffline(f"The local model could not start: {exc}") from exc
    result = _llama.create_chat_completion(messages=messages, temperature=0.3, max_tokens=1024,
                                           response_format={"type": "json_object"})
    return result["choices"][0]["message"]["content"]


def _reset_llama():
    global _llama
    _llama = None


def set_model_profile(backend, ollama_model=None, llama_model_path=None):
    """Switch the active model for this Jarvis process; callers validate local assets first."""
    global LLM_BACKEND, OLLAMA_MODEL, LLAMA_MODEL_PATH
    backend = str(backend).strip().lower()
    if backend == "ollama":
        if not ollama_model:
            raise ValueError("An installed Ollama model name is required.")
        OLLAMA_MODEL = str(ollama_model)
    elif backend == "llamacpp":
        if llama_model_path is None:
            raise ValueError("An existing GGUF path is required.")
        LLAMA_MODEL_PATH = llama_model_path
        _reset_llama()
    else:
        raise ValueError("Supported backends are ollama and llamacpp.")
    LLM_BACKEND = backend


def _restore_saved_model_profile():
    """Restore the user's last selected model identifier on startup."""
    global LLM_BACKEND, OLLAMA_MODEL, LLAMA_MODEL_PATH
    try:
        saved = json.loads((ASSISTANT_DIR / "model_profile.json").read_text(encoding="utf-8"))
        if saved.get("backend") == "ollama" and saved.get("model"):
            LLM_BACKEND = "ollama"
            OLLAMA_MODEL = str(saved["model"])
        elif saved.get("backend") == "llamacpp" and saved.get("model_path"):
            from pathlib import Path
            path = Path(saved["model_path"]).expanduser()
            if path.is_file() and path.suffix.lower() == ".gguf":
                LLM_BACKEND = "llamacpp"
                LLAMA_MODEL_PATH = path
    except (OSError, ValueError, TypeError):
        pass


_restore_saved_model_profile()


def _chat_online(messages):
    """Ask the free keyless online brain. Needs no key and no disk space."""
    import free_brain
    try:
        return free_brain.ask(messages)
    except Exception as exc:
        raise BrainOffline(f"The free online brain is not reachable: {exc}") from exc


def chat(messages):
    """Use Jarvis's embedded local model first; a legacy server is opt-in only.

    With the normal 'llamacpp' setting, inference runs inside this process and
    never attempts to contact a separate model server. The free online and small
    offline brains remain fallbacks when no local model is installed.

    Before all of that, Jarvis's own brain (own_brain.py) gets first
    refusal: when a local model server on this PC is awake, the active
    persona thinks with it — that is the Jarvis persona's default. Its
    detection is cached behind a short timeout, and any problem falls
    through silently to the engines below, exactly as before.

    The switcher (switcher.py) can overrule that per persona: when
    Solo picked the picker models or the built-in brains for the
    active persona, the own brain is skipped so her choice is the
    route that answers; when she named a specific own-brain model
    file, the own brain is asked with that file.
    """
    try:
        import own_brain
        persona = ""
        try:
            import personas
            persona = personas.active_persona_id()
        except Exception:
            persona = ""
        skip_own = False
        own_model = ""
        try:
            import switcher
            directive = switcher.chat_directive(persona)
            skip_own = bool(directive["skip_own"])
            own_model = directive["model"]
        except Exception:
            pass
        own = None
        if not skip_own:
            own = own_brain.try_chat(messages, persona=persona,
                                     model=own_model, json_format=True)
        if own:
            return own
    except Exception:
        pass
    problems = []
    if LLM_BACKEND == "ollama":
        try:
            return _chat_ollama(messages)
        except Exception as exc:
            problems.append(str(exc))
    else:
        if LLAMA_MODEL_PATH.exists():
            try:
                return _chat_llamacpp(messages)
            except Exception as exc:
                problems.append(str(exc))
    try:
        return _chat_online(messages)
    except BrainOffline as exc:
        problems.append(str(exc))
    # Built-in offline fallback: simple jobs with no internet, no model file and no disk space.
    try:
        import offline_brain
        offline = offline_brain.reply(messages)
        if offline:
            return offline
    except Exception as exc:
        problems.append(str(exc))
    raise BrainOffline(" | ".join(problems) or "The brain is not reachable.")
