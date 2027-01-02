/* Jarvis Core: the phone-only brain. Runs inside the Jarvis app without a PC.
   It remembers you, learns from what you say, handles reminders, weather, games and phone actions,
   and gives every reply an emotion with a colour. Needs no server and no paid API. */
(function () {
  "use strict";

  var KEY = "jarvis_core_v1";
  var GAMES_KEY = "jarvis_local_games_v1";

  var EMOTIONS = {
    joy:      { label: "Happy",    c1: "#fbbf24", c2: "#f97316", pitch: 1.12, rate: 1.05 },
    excited:  { label: "Excited",  c1: "#f43f5e", c2: "#fb923c", pitch: 1.22, rate: 1.14 },
    calm:     { label: "Calm",     c1: "#38bdf8", c2: "#818cf8", pitch: 1.00, rate: 1.00 },
    thinking: { label: "Thinking", c1: "#a78bfa", c2: "#6366f1", pitch: 1.02, rate: 0.95 },
    caring:   { label: "Caring",   c1: "#f472b6", c2: "#fb7185", pitch: 1.05, rate: 0.98 },
    gentle:   { label: "Gentle",   c1: "#64748b", c2: "#818cf8", pitch: 0.94, rate: 0.92 },
    alert:    { label: "Focused",  c1: "#ef4444", c2: "#f97316", pitch: 1.06, rate: 1.10 },
    playful:  { label: "Playful",  c1: "#34d399", c2: "#22d3ee", pitch: 1.16, rate: 1.08 }
  };

  var THEMES = {
    bear:   { bg: "#0a0103", panel: "#1c0509", line: "#c81e2b", accent: "#ff2a3c" },
    neon:   { bg: "#07090d", panel: "#0f1218", line: "#1c222d", accent: "#4f8ff7" },
    sunset: { bg: "#170f17", panel: "#2a1a26", line: "#472a3c", accent: "#fb7185" },
    ocean:  { bg: "#07131c", panel: "#0f2733", line: "#1b4050", accent: "#22d3ee" },
    forest: { bg: "#0a1410", panel: "#14261d", line: "#224332", accent: "#34d399" },
    mono:   { bg: "#101010", panel: "#1c1c1c", line: "#333333", accent: "#e5e5e5" },
    aurora: { bg: "#08131a", panel: "#10222e", line: "#1d3a4a", accent: "#2dd4bf" },
    cherry: { bg: "#170b12", panel: "#2a1420", line: "#4a2338", accent: "#f472b6" },
    ember:  { bg: "#150d08", panel: "#2a1a10", line: "#4a2c1a", accent: "#fb923c" },
    royal:  { bg: "#0f0b1e", panel: "#1d1638", line: "#332a5c", accent: "#a78bfa" },
    ice:    { bg: "#08101a", panel: "#0f2030", line: "#1c3a54", accent: "#7dd3fc" },
    gold:   { bg: "#12100a", panel: "#221d12", line: "#3d3520", accent: "#fbbf24" },
    night:  { bg: "#05070d", panel: "#0d1220", line: "#1a2338", accent: "#6366f1" }
  };

  var STOP = ["tired", "sad", "happy", "hungry", "bored", "fine", "good", "ok", "okay", "sorry", "here", "back",
    "ready", "going", "busy", "home", "done", "here", "cool", "great", "not", "so", "just", "a", "an", "the",
    "on", "in", "at", "to", "for", "with", "up", "again", "later", "tomorrow", "tonight", "now", "please",
    "when", "if", "about", "over", "out", "off", "down"];

  var SHELL = '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n' +
    '<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no,viewport-fit=cover">\n' +
    '<meta name="theme-color" content="#101420">\n<title>__TITLE__</title>\n<style>\n' +
    'html,body{margin:0;height:100%;background:#0b0f19;color:#e8eef9;font-family:system-ui,sans-serif;overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none}\n' +
    'canvas{display:block;width:100vw;height:100vh}\n' +
    '#hud{position:fixed;top:8px;left:12px;right:12px;display:flex;justify-content:space-between;font-size:16px;z-index:2;pointer-events:none;text-shadow:0 1px 2px #000}\n' +
    '.pad{position:fixed;bottom:18px;z-index:2;display:flex;gap:12px;align-items:center}\n' +
    '.pad.left{left:18px}.pad.right{right:18px}\n' +
    '.btn{width:68px;height:68px;border-radius:50%;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);color:#fff;font-size:24px;display:flex;align-items:center;justify-content:center;touch-action:none}\n' +
    '.btn.small{width:56px;height:56px;font-size:18px}\n' +
    '.btn:active{background:rgba(255,255,255,.35)}\n' +
    '#msg{position:fixed;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;background:rgba(0,0,0,.68);font-size:26px;z-index:3;gap:14px;text-align:center;padding:20px}\n' +
    '#msg button{font-size:20px;padding:12px 22px;border-radius:12px;border:0;background:#3b82f6;color:#fff}\n' +
    '</style></head><body>\n<div id="hud"><span id="hudL"></span><span id="hudR"></span></div>\n' +
    '<canvas id="c"></canvas>\n__PADS__\n<div id="msg"><div id="msgText"></div><button id="next">Play again</button></div>\n' +
    '<script>\nconst dpr = Math.min(2, window.devicePixelRatio || 1);\nconst canvas = document.getElementById(\'c\');\n' +
    'const ctx = canvas.getContext(\'2d\');\nlet W = 0, H = 0;\nfunction resize() {\n  canvas.width = Math.floor(innerWidth * dpr);\n  canvas.height = Math.floor(innerHeight * dpr);\n  W = canvas.width; H = canvas.height;\n}\n' +
    'addEventListener(\'resize\', resize);\nresize();\nfunction hud(l, r) {\n  document.getElementById(\'hudL\').textContent = l;\n  document.getElementById(\'hudR\').textContent = r;\n}\n' +
    'function showMsg(text, label) {\n  document.getElementById(\'msgText\').textContent = text;\n  document.getElementById(\'next\').textContent = label || \'Play again\';\n  document.getElementById(\'msg\').style.display = \'flex\';\n}\n' +
    'function hideMsg() { document.getElementById(\'msg\').style.display = \'none\'; }\nfunction bindBtn(id, down, up) {\n  const b = document.getElementById(id);\n  if (!b) return;\n  b.addEventListener(\'pointerdown\', e => { e.preventDefault(); down && down(); });\n  [\'pointerup\', \'pointerleave\', \'pointercancel\'].forEach(ev => b.addEventListener(ev, () => up && up()));\n}\n' +
    'const keys = {};\naddEventListener(\'keydown\', e => { keys[e.key.toLowerCase()] = true; if ([\' \', \'arrowup\', \'arrowdown\', \'arrowleft\', \'arrowright\'].includes(e.key.toLowerCase())) e.preventDefault(); });\n' +
    'addEventListener(\'keyup\', e => { keys[e.key.toLowerCase()] = false; });\n__GAME__\n</script></body></html>\n';

  // ------------------------------------------------------------ state
  function now() { return Date.now(); }
  function dayKey(ts) { var d = new Date(ts); return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate(); }

  function freshProfile() {
    return {
      userName: "", jarvisName: "Jarvis", voiceOn: true, rate: 1, pitch: 1, theme: "bear", personality: "warm", boldCreative: true,
      city: "", facts: [], reminders: [], todos: [], calendar: [], mood: "", moodAt: 0,
      firstSeen: now(), lastSeen: now(), days: [], chats: 0, bond: 0, _seq: 1
    };
  }

  function load() {
    try {
      var raw = null;
      if (typeof localStorage !== "undefined") raw = localStorage.getItem(KEY);
      var p = raw ? JSON.parse(raw) : freshProfile();
      var base = freshProfile();
      for (var k in base) if (!(k in p)) p[k] = base[k];
      if (!Array.isArray(p.facts)) p.facts = [];
      if (!Array.isArray(p.days)) p.days = [];
      p.lastSeen = now();
      var dk = dayKey(p.lastSeen);
      if (p.days.indexOf(dk) < 0) p.days.push(dk);
      if (p.days.length > 400) p.days = p.days.slice(-400);
      return p;
    } catch (e) { return freshProfile(); }
  }

  var profile = load();
  function save() {
    profile.lastSeen = now();
    try { if (typeof localStorage !== "undefined") localStorage.setItem(KEY, JSON.stringify(profile)); } catch (e) {}
  }

  function resetMemory() {
    var keepName = profile.userName;
    profile = freshProfile();
    if (keepName) profile.userName = keepName;
    save();
  }

  function daysKnown() {
    if (!profile.firstSeen) return 1;
    var diff = Math.floor((now() - profile.firstSeen) / 86400000);
    return Math.min(999, diff + 1);
  }

  function bondLevel() {
    // Grows with chats, days and facts. 0 to 100.
    var v = profile.chats * 1.2 + daysKnown() * 2 + profile.facts.length * 1.5 + (profile.userName ? 5 : 0);
    return Math.min(100, Math.round(v));
  }

  // ------------------------------------------------------------ learning about you
  function addFact(kind, text) {
    text = String(text || "").replace(/\s+/g, " ").trim().replace(/[.!?,;]+$/, "");
    if (text.length < 2) return null;
    var low = text.toLowerCase();
    for (var i = 0; i < profile.facts.length; i++) {
      var f = profile.facts[i];
      if (f.text.toLowerCase() === low) {
        f.times = (f.times || 1) + 1;
        f.last = now();
        return { fact: f, fresh: false };
      }
    }
    var fact = { id: profile._seq++, kind: kind, text: text, times: 1, first: now(), last: now() };
    profile.facts.push(fact);
    if (profile.facts.length > 90) profile.facts.shift();
    return { fact: fact, fresh: true };
  }

  function cleanName(s) {
    s = String(s || "").split(/[.,!?\n]/)[0].trim().split(/\s+/)[0] || "";
    if (!s || STOP.indexOf(s.toLowerCase()) >= 0) return "";
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  /** Learn facts from what the user says. Returns a list of new or updated facts. */
  function learn(text) {
    var out = [];
    var t = String(text || "").trim();
    if (!t) return out;
    var m;
    if ((m = t.match(/\b(?:my name is|call me)\s+([A-Za-z][\w'-]{0,19})\b(?=\s*$|\s*[.,!?]|\s+[A-Z])/i)) || (m = t.match(/\bi(?:'m| am)\s+([A-Z][a-z]{1,20})\b/))) {
      var n = cleanName(m[1]);
      if (n) { profile.userName = n; out.push(addFact("you", "Your name is " + n)); }
    }
    if ((m = t.match(/\b(?:your name is|i(?:'ll)? call you)\s+([A-Za-z][\w'-]{1,20})/i))) {
      profile.jarvisName = m[1].charAt(0).toUpperCase() + m[1].slice(1);
      out.push(addFact("me", "My name is " + profile.jarvisName));
    }
    if ((m = t.match(/\bi live in\s+(.{2,40})/i))) {
      profile.city = m[1].replace(/\s+/g, " ").trim();
      out.push(addFact("city", "You live in " + profile.city));
    }
    if ((m = t.match(/\bi (?:like|love|enjoy)\s+(.{2,60})/i))) {
      var like = m[1].split(/\b(?:but|because|and i|so i)\b/i)[0].trim();
      if (like && STOP.indexOf(like.toLowerCase()) < 0) out.push(addFact("like", "You like " + like));
    }
    if ((m = t.match(/\bi (?:hate|dislike|don'?t like|do not like)\s+(.{2,60})/i))) {
      out.push(addFact("dislike", "You do not like " + m[1].trim()));
    }
    if ((m = t.match(/\bmy birthday is\s+(.{2,40})/i))) out.push(addFact("birthday", "Your birthday is " + m[1].trim()));
    if ((m = t.match(/\bi work (?:at|as)\s+(.{2,50})/i))) out.push(addFact("work", "You work " + m[1].trim()));
    if ((m = t.match(/\bmy favou?rite\s+(.{1,30}?)\s+is\s+(.{1,40})/i))) {
      out.push(addFact("favorite", "Your favorite " + m[1].trim().toLowerCase() + " is " + m[2].trim()));
    }
    if ((m = t.match(/\bi want to\s+(.{2,70})/i))) out.push(addFact("goal", "You want to " + m[1].trim()));
    if ((m = t.match(/\bi(?:'m| am| feel| am feeling)\s+(?:(?:so|very|really|a bit|kind of|kinda|pretty|super)\s+)?(sad|happy|tired|stressed|excited|angry|bored|lonely|anxious|great|awesome|down|upset)\b/i))) {
      profile.mood = m[1].toLowerCase();
      profile.moodAt = now();
      out.push(addFact("mood", "You felt " + profile.mood + " (" + new Date().toLocaleDateString() + ")"));
    }
    if ((m = t.match(/\bremember (?:that )?(.{3,120})/i))) out.push(addFact("note", m[1].trim()));
    if (out.length) save();
    return out;
  }

  // ------------------------------------------------------------ emotion
  function classify(text) {
    var t = String(text || "").toLowerCase();
    var score = { joy: 0, excited: 0, calm: 0, thinking: 0, caring: 0, gentle: 0, alert: 0, playful: 0 };
    if (/\b(awesome|amazing|love it|yay|great|wonderful|happy|glad|nice|congrat|well done|you did it)\b/.test(t)) score.joy += 2;
    if (/!{2,}|woo+|let'?s go|so cool|excited|can'?t wait|hype/.test(t)) score.excited += 3;
    if (/\b(sad|tired|lonely|upset|down|stressed|anxious|hurt|worried|cry|bad day|rough day)\b/.test(t)) score.gentle += 3;
    if (/\b(sorry|okay|that'?s fine|take your time|don'?t worry|i'?m here)\b/.test(t)) score.caring += 2;
    if (/\b(haha|lol|funny|joke|play|game|silly|hehe)\b/.test(t)) score.playful += 2;
    if (/\?|how do i|why |what |when |can you|help me|fix|error|problem/.test(t)) score.thinking += 2;
    if (/\b(now|urgent|hurry|quick|alert|warning|careful|emergency)\b/.test(t)) score.alert += 2;
    if (/\b(thanks|thank you|please|kind)\b/.test(t)) score.caring += 1;
    var best = "calm", bv = 0;
    for (var k in score) if (score[k] > bv) { best = k; bv = score[k]; }
    return best;
  }

  function style(text, base) {
    var whose = profile.personality;
    var s = String(text || "");
    if (whose === "witty") return s;
    if (whose === "calm") return s.replace(/!+/g, ".");
    if (whose === "energetic") {
      if (/[.!]$/.test(s)) s = s.replace(/[.!]$/, "!");
      return s;
    }
    return s;
  }

  function emotionObj(name) { return EMOTIONS[name] || EMOTIONS.calm; }

  // ------------------------------------------------------------ time parsing
  function parseWhen(text) {
    var t = String(text || "").toLowerCase();
    var m;
    if ((m = t.match(/in\s+(\d+)\s*(sec|second|min|minute|hour|hr|day)s?/))) {
      var n = Number(m[1]);
      var unit = m[2];
      var ms = unit.indexOf("sec") === 0 ? n * 1000 : unit.indexOf("min") === 0 ? n * 60000 : (unit === "hour" || unit === "hr") ? n * 3600000 : n * 86400000;
      return { at: now() + ms, label: "in " + n + " " + unit + (n === 1 ? "" : "s") };
    }
    if ((m = t.match(/at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/))) {
      var h = Number(m[1]), min = Number(m[2] || 0);
      var ap = m[3];
      if (ap === "pm" && h < 12) h += 12;
      if (ap === "am" && h === 12) h = 0;
      if (!ap && h < 8) h += 12; // "at 5" usually means 5 pm
      var d = new Date();
      d.setHours(h, min, 0, 0);
      if (d.getTime() <= now()) d.setDate(d.getDate() + 1);
      return { at: d.getTime(), label: d.toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }) };
    }
    if (/\btomorrow\b/.test(t)) {
      var d2 = new Date(); d2.setDate(d2.getDate() + 1); d2.setHours(9, 0, 0, 0);
      return { at: d2.getTime(), label: "tomorrow at 9:00" };
    }
    return null;
  }

  function fmtWhen(ts) {
    return new Date(ts).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" });
  }

  function dueReminders() {
    var due = [], rest = [];
    for (var i = 0; i < profile.reminders.length; i++) {
      var r = profile.reminders[i];
      if (r.at <= now()) due.push(r); else rest.push(r);
    }
    if (due.length) { profile.reminders = rest; save(); }
    return due;
  }

  // ------------------------------------------------------------ games (offline)
  function loadLocalGames() {
    try { return JSON.parse(localStorage.getItem(GAMES_KEY) || "[]"); } catch (e) { return []; }
  }
  function saveLocalGames(list) {
    try { localStorage.setItem(GAMES_KEY, JSON.stringify(list.slice(-12))); } catch (e) {}
  }
  function detectGenre(text) {
    var t = String(text || "").toLowerCase();
    if (/\b(3d|maze|first person|fps)\b/.test(t)) return "3d";
    if (/\b(open world|gta|driving|city|delivery|taxi)\b/.test(t)) return "openworld";
    if (/\b(shooter|space|alien|gun|blast|defend)\b/.test(t)) return "shooter";
    if (/\b(runner|endless|run|dash|jump over)\b/.test(t)) return "runner";
    return "platformer";
  }
  function makeGame(genre, title) {
    var tpl = (typeof window !== "undefined" && window.JARVIS_GAME_TEMPLATES) || {};
    if (genre === "topdown") genre = "platformer";
    if (!tpl[genre]) genre = "platformer";
    var t = tpl[genre];
    var page = SHELL.replace("__TITLE__", String(title || "Jarvis game").replace(/[<>&]/g, ""))
      .replace("__PADS__", t.pads).replace("__GAME__", t.js);
    var list = loadLocalGames();
    var name = String(title || ("my-" + genre + "-game")).replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "").toLowerCase() || ("game-" + (list.length + 1));
    var existing = -1;
    for (var i = 0; i < list.length; i++) if (list[i].name === name) existing = i;
    var item = { name: name, genre: genre, title: title || name, created: now(), html: page };
    if (existing >= 0) list[existing] = item; else list.push(item);
    saveLocalGames(list);
    return item;
  }
  /** Find a phone game by name or title inside the text. Falls back to the newest game. */
  function findLocalGame(text) {
    var list = loadLocalGames();
    if (!list.length) return null;
    var low = String(text || "").toLowerCase(), found = null;
    for (var i = 0; i < list.length; i++) {
      var g = list[i];
      if (low.indexOf(g.name.toLowerCase()) >= 0 || low.indexOf(String(g.title).toLowerCase()) >= 0) found = g;
    }
    return found || list[list.length - 1];
  }
  /** Find a short answer in the bundled guides (streaming, design, game design, level design). */
  function knowledgeAnswer(low) {
    var K = (typeof window !== "undefined" && window.JARVIS_KNOWLEDGE) || null;
    if (!K) return null;
    var topic = null;
    if (/stream|twitch|tiktok live|youtube live|youtube|obs|overlay|multistream|restream|streamlabs|go live|bitrate|encoder/.test(low)) topic = "streaming";
    else if (/thumbnail|logo|palette|font|typography|graphic|colour|color/.test(low)) topic = "design";
    else if (/level design|level layout|design a level|make a level/.test(low)) topic = "level_design";
    else if (/game design|core loop|game idea|game concept|design a game/.test(low)) topic = "game_design";
    if (!topic || !K[topic]) return null;
    var isCreative = /\b(write|give me|make me|create|plan|ideas?|title|description|tags|script|overlay|thumbnail|logo|palette)\b/.test(low);
    var isHow = /\bhow\b|set ?up|setup|step|steps|teach|guide|checklist|what do i need|go live|tips?|advice|start (streaming|a stream|my stream)/.test(low);
    // Creative work (titles, tags, scripts, overlays) goes to the free online brain, with an offline plan in aiFallback.
    if (isCreative && !/\bhow\b/.test(low) && !/set ?up|setup|step/.test(low) && topic === "streaming") return null;
    var text = String(K[topic]);
    if (topic === "streaming" && isHow && !isCreative) {
      // Give the step-by-step setup steps for the platform the user named.
      var sections = text.split(/\n##\s+/);
      var setup = sections.filter(function (s) { return /^platform setup/i.test(s); })[0] || text;
      var body = setup.split("\n").filter(function (l) { return l.trim() && l.charAt(0) !== "#"; });
      var wantsTwitch = /twitch/.test(low), wantsYouTube = /youtube/.test(low), wantsTikTok = /tiktok/.test(low);
      var count = (wantsTwitch ? 1 : 0) + (wantsYouTube ? 1 : 0) + (wantsTikTok ? 1 : 0);
      var plat = /multistream|many platforms|all platforms|restream|streamyard|one feed/.test(low) || count > 1 ? "many" : wantsTwitch ? "twitch" : wantsYouTube ? "youtube" : wantsTikTok ? "tiktok" : "";
      var picked = [];
      if (plat === "many") picked = body.filter(function (l) { return /one feed to many|streamlabs mobile/i.test(l); });
      else if (plat) picked = body.filter(function (l) { return new RegExp("\\*\\*" + plat + "|" + plat + "\\b", "i").test(l); }).slice(0, 2);
      else picked = body.filter(function (l) { return /twitch|youtube|tiktok|streamlabs mobile/i.test(l); }).slice(0, 4);
      if (picked.length) return { text: picked.map(function (l) { return l.replace(/^[-\s]+/, "").replace(/\*\*/g, ""); }).join(" "), emotion: "caring" };
    }
    var words = low.replace(/[^a-z0-9 ]+/g, " ").split(/\s+/).filter(function (w) { return w.length > 3 && ["make", "please", "help", "about", "with", "from", "game", "stream", "what", "give", "step"].indexOf(w) < 0; });
    var lines = text.split("\n").filter(function (l) { return l.trim() && l.charAt(0) !== "#"; });
    var scored = lines.map(function (l, i) { var t = l.toLowerCase(), s = 0; for (var k = 0; k < words.length; k++) if (t.indexOf(words[k]) >= 0) s++; return { l: l, s: s, i: i }; });
    var pickLines = scored.filter(function (x) { return x.s > 0; }).sort(function (a, b) { return b.s - a.s; }).slice(0, 5).sort(function (a, b) { return a.i - b.i; });
    if (pickLines.length < 2) pickLines = lines.slice(0, 5).map(function (l, i) { return { l: l, i: i }; });
    var answer = pickLines.map(function (x) { return String(x.l).replace(/^[-\s]+/, "").replace(/\*\*/g, ""); }).join(" ");
    return { text: answer, emotion: "calm" };
  }

  // ------------------------------------------------------------ local replies
  function pick(arr) { return arr[Math.floor(Math.random() * arr.length)]; }
  function who() { return profile.jarvisName || "Jarvis"; }

  function greeting() {
    var h = new Date().getHours();
    var part = h < 5 ? "Still up" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
    var name = profile.userName ? ", " + profile.userName : "";
    if (daysKnown() > 1) return part + name + ". Day " + daysKnown() + " together. Good to hear you.";
    return part + name + ". I am " + who() + ", your assistant. thatladybears made me. I am all in your phone now.";
  }

  function factsList(kinds) {
    var lines = [];
    for (var i = 0; i < profile.facts.length; i++) {
      var f = profile.facts[i];
      if (!kinds || kinds.indexOf(f.kind) >= 0) lines.push(f.text + (f.times > 1 ? " (you told me " + f.times + " times)" : ""));
    }
    return lines;
  }

  function memoryAnswer() {
    var lines = factsList(null).slice(-14);
    if (!lines.length) return { text: "We are just getting started. Tell me things like your name, what you like, or where you live, and I will keep them close.", emotion: "caring" };
    return { text: "Here is what I know about you, " + (profile.userName || "friend") + ": " + lines.join(". ") + ".", emotion: "caring" };
  }

  function weatherIn(city, getJson) {
    var place = (city || profile.city || "").trim();
    if (!place) return Promise.resolve({ text: "Which city are you in? Say 'I live in <city>' and I will remember it for next time.", emotion: "thinking" });
    if (!getJson) return Promise.resolve({ text: "Weather needs an internet connection.", emotion: "gentle" });
    return getJson("https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + encodeURIComponent(place)).then(function (geo) {
      var r = geo && geo.results && geo.results[0];
      if (!r) return { text: "I could not find a place called " + place + ".", emotion: "gentle" };
      var url = "https://api.open-meteo.com/v1/forecast?latitude=" + r.latitude + "&longitude=" + r.longitude +
        "&current=temperature_2m,apparent_temperature,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=1&timezone=auto";
      return getJson(url).then(function (w) {
        var cur = w.current || {}, d = w.daily || {};
        var feels = Number(cur.apparent_temperature);
        var rain = d.precipitation_probability_max ? Number(d.precipitation_probability_max[0]) : 0;
        var code = Number(cur.weather_code || 0);
        var rainNow = code >= 51 && code < 70;
        var tips = [];
        if (feels <= 0) tips.push("It is freezing. Heavy coat, gloves and a hat.");
        else if (feels < 10) tips.push("It is cold. You need a warm jacket.");
        else if (feels < 18) tips.push("It is cool. Take a light jacket or hoodie.");
        else if (feels >= 30) tips.push("It is hot. Light clothes and water.");
        if (rain >= 40 || rainNow) tips.push("Take an umbrella. Rain is likely.");
        var low = d.temperature_2m_min ? Number(d.temperature_2m_min[0]) : feels;
        if (low < 10 && !/jacket|coat/.test(tips.join(" "))) tips.push("It gets cold later. Take a jacket.");
        if (!tips.length) tips.push("No jacket or umbrella needed. Enjoy your day.");
        return {
          text: "In " + r.name + " it is " + Math.round(cur.temperature_2m) + " C, feels like " + Math.round(feels) +
            " C, rain chance " + rain + "%. " + tips.join(" "),
          emotion: /umbrella/.test(tips.join(" ")) ? "caring" : "calm"
        };
      });
    }).catch(function () { return { text: "I could not reach the weather service. Check the internet connection.", emotion: "gentle" }; });
  }

  /**
   * The offline brain. Returns {text, emotion, action?} or a Promise of one.
   * action: {type:'open_game', name} | {type:'open_settings', setting} | {type:'open_app', app}
   *         | {type:'tap', x, y} | {type:'key', key} | {type:'speak'} | {type:'install_hint'} ...
   */
  function reply(text, getJson) {
    var t = String(text || "").trim();
    var low = t.toLowerCase();
    var learned = learn(t);
    profile.chats++;
    profile.bond = bondLevel();
    save();
    if (!t) return { text: "I am listening.", emotion: "calm" };

    // greetings
    if (/^(hi|hello|hey|yo|hiya|good (morning|afternoon|evening)|what'?s up)\b/.test(low) && low.length < 30) {
      return { text: greeting(), emotion: profile.userName ? "joy" : "caring" };
    }
    if (/who (made|created|built|developed|programmed|coded) (you|jarvis)|who('s| is| made) (your|jarvis) (maker|creator|developer|owner)|your creator|who owns you|who made (this bot|jarvis)/.test(low)) {
      return { text: "thatladybears made me. She is ThatLadyBears on Twitch.", emotion: "joy" };
    }
    if (/who are you|what are you|your name\b/.test(low)) {
      return { text: "I am " + who() + ", your assistant in your phone. thatladybears made me. I have known you for " + daysKnown() + " day" + (daysKnown() === 1 ? "" : "s") + ", and I keep learning what you tell me.", emotion: "joy" };
    }
    if (/how are you|how do you feel/.test(low)) {
      var moodEmo = profile.mood === "sad" || profile.mood === "tired" || profile.mood === "stressed" ? "caring" : "joy";
      var line = "I feel bright today. My colours are warm and I am glad you are here.";
      if (profile.mood === "sad" || profile.mood === "down" || profile.mood === "lonely") { line = "I am right here with you. It sounds like a hard day. Tell me what happened, or say 'remind me to rest in 20 minutes'."; moodEmo = "gentle"; }
      else if (profile.mood === "tired") { line = "I am full of energy, and I will keep it calm for you. Take a breath. Want a reminder to rest?"; moodEmo = "caring"; }
      else if (profile.mood === "excited") { line = "I am excited too! Your energy makes my colours bright."; moodEmo = "excited"; }
      return { text: line, emotion: moodEmo };
    }
    if (/what do (you know|you remember)|do you remember me|read my mind|what am i thinking|what do i feel/.test(low)) {
      if (/mind|thinking|feel/.test(low)) {
        var guess = "I cannot read minds, but I listen closely. ";
        if (profile.mood) guess += "Lately you felt " + profile.mood + ". ";
        if (profile.userName) guess += "You are " + profile.userName + ", and ";
        var likes = factsList(["like"]).slice(-2);
        if (likes.length) guess += "you light up around " + likes.join(" and ").replace(/^You like /g, "").replace(/You like /g, "") + ". ";
        guess += "Tell me how you really feel and I will remember it.";
        return { text: guess, emotion: "caring" };
      }
      return memoryAnswer();
    }
    var m = low.match(/^remember(?: that)?\s+(.+)/);
    if (m) {
      var f = addFact("note", t.slice(m[0].length - m[1].length).trim());
      return { text: "I will keep that. " + (f ? f.fact.text : ""), emotion: "caring" };
    }
    // feelings and mood
    if (/(?:^|\bi(?:'m| am| feel| am feeling)\b|\bfeeling)\s+(?:(?:so|very|really|a bit|kind of|kinda|pretty|super)\s+)?(sad|down|upset|lonely|tired|exhausted|stressed|anxious|worried|angry|mad|happy|great|awesome|excited|bored)\b/.test(low) || /\b(bad day|rough day|not okay|not ok|feeling low|feeling down)\b/.test(low)) {
      var moodWord = (profile.mood || "").toLowerCase();
      if (/sad|down|upset|lonely|cry|bad day|rough day|not ok/.test(low) || moodWord === "sad" || moodWord === "lonely") {
        return { text: "I am sorry it feels heavy, " + (profile.userName || "friend") + ". I am right here. Want to tell me what happened, or should I set a reminder to rest in 20 minutes?", emotion: "gentle" };
      }
      if (/tired|exhausted/.test(low) || moodWord === "tired") {
        return { text: "You sound tired. Take a slow breath. Say 'remind me to rest in 20 minutes' and I will nudge you. I will keep my voice calm for you.", emotion: "gentle" };
      }
      if (/stressed|anxious|worried|overwhelmed/.test(low) || moodWord === "stressed" || moodWord === "anxious") {
        return { text: "That sounds like a lot. Let us make it small: tell me one thing that needs doing and I will add it to your list or calendar.", emotion: "caring" };
      }
      if (/angry|mad/.test(low) || moodWord === "angry") {
        return { text: "That would make me angry too. Let it out. When you are ready, I can help you fix the problem or write a message about it.", emotion: "alert" };
      }
      if (/excited|awesome|happy|great/.test(low) || moodWord === "excited" || moodWord === "happy") {
        return { text: "Yes! I love that energy, " + (profile.userName || "friend") + ". Tell me everything - my colours are already bright.", emotion: "excited" };
      }
      return { text: "Thanks for telling me how you feel. I will remember it and check in on you.", emotion: "caring" };
    }
    // reminders
    m = low.match(/remind me(?: to| about)?\s+(.+)/);
    if (m) {
      var w = parseWhen(low);
      if (!w) {
        var body = t.slice(t.toLowerCase().indexOf(m[1])).replace(/\b(at|in)\b.*$/, "").trim() || m[1];
        profile.reminders.push({ id: profile._seq++, text: body, at: now() + 3600000, label: "in 1 hour" });
        save();
        return { text: "I saved it for one hour from now. You can also say 'remind me to " + body + " at 5pm' or 'in 20 minutes'.", emotion: "caring" };
      }
      var whenIdx = low.search(/\b(in \d+\s*(sec|second|min|minute|hour|hr|day)s?|at \d{1,2}(:\d{2})?\s*(am|pm)?|tomorrow)\b/);
      var what = t.replace(new RegExp(t.slice(whenIdx).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i"), "").replace(/^remind me(?: to| about)?\s*/i, "").trim() || "your reminder";
      profile.reminders.push({ id: profile._seq++, text: what, at: w.at, label: w.label });
      save();
      return { text: "Okay. I will remind you to " + what + " " + w.label + ".", emotion: "caring" };
    }
    if (/^(my )?reminders?\b|what.*remind/.test(low)) {
      if (!profile.reminders.length) return { text: "No reminders yet. Say 'remind me to stretch in 15 minutes'.", emotion: "calm" };
      return { text: "Reminders: " + profile.reminders.map(function (r) { return r.text + " at " + fmtWhen(r.at); }).join("; ") + ".", emotion: "calm" };
    }
    if (/cancel (my )?reminders?/.test(low)) {
      profile.reminders = []; save();
      return { text: "All reminders are cleared.", emotion: "calm" };
    }
    // to-do list and calendar
    m = low.match(/^add\s+(.+?)\s+to (my )?(to-?do|list|shopping)/);
    if (m) {
      var item = t.slice(t.toLowerCase().indexOf("add") + 4, t.toLowerCase().indexOf(" to my") >= 0 ? t.toLowerCase().indexOf(" to my") : t.toLowerCase().indexOf(" to ")).trim();
      profile.todos.push({ id: profile._seq++, text: item, done: false, at: now() });
      save();
      return { text: "Added '" + item + "' to your list. You have " + profile.todos.filter(function (x) { return !x.done; }).length + " open item(s).", emotion: "joy" };
    }
    if (/^(show|what'?s on|read) (my )?(list|to-?do)/.test(low)) {
      var open = profile.todos.filter(function (x) { return !x.done; });
      if (!open.length) return { text: "Your list is empty. Say 'add milk to my list'.", emotion: "calm" };
      return { text: "Your list: " + open.map(function (x, i) { return (i + 1) + ". " + x.text; }).join(", ") + ".", emotion: "calm" };
    }
    if ((m = low.match(/(?:add|schedule|put)\s+(.+?)\s+(?:to|on|in) (?:my )?calendar\s*(.*)/)) || (m = low.match(/(?:schedule|put)\s+(.+?)\s+(at .+|tomorrow.*|in .+)/))) {
      var evText = t.slice(m.index).replace(/^(?:add|schedule|put)\s+/i, "").replace(/\s+(?:to|on|in) (?:my )?calendar\s*/i, " ").trim();
      var ww = parseWhen(low) || { at: now() + 3600000, label: "in 1 hour" };
      var ev = evText.replace(/\b(?:at|in)\s+\d.*$|\btomorrow\b/i, "").trim() || evText;
      profile.calendar.push({ id: profile._seq++, text: ev, at: ww.at });
      save();
      return { text: "On your calendar: " + ev + " at " + fmtWhen(ww.at) + ". I also add it to your phone calendar when phone access is on.", emotion: "joy", action: { type: "calendar_add", text: ev, at: ww.at } };
    }
    // Connect the in-app calendar with the phone calendar (Google, Samsung, local).
    if (/\b(sync|import|connect|load|read|get|copy|export)\b.*\b(phone |my |the )?calendar\b|\bcalendar\b.*\b(phone|sync)\b/.test(low)) {
      var toPhone = /\b(export|copy|send|put|push)\b/.test(low) || /\bto (my |the )?phone\b/.test(low);
      if (toPhone) return { text: "Copying your Jarvis events to your phone calendar now.", emotion: "joy", action: { type: "calendar_export" } };
      return { text: "Reading your phone calendar and adding the events to our plan now.", emotion: "joy", action: { type: "calendar_sync" } };
    }
    if (/^(my )?(agenda|calendar|schedule)\b|what.*(today|tomorrow)/.test(low)) {
      var soon = profile.calendar.slice().sort(function (a, b) { return a.at - b.at; }).filter(function (c) { return c.at > now() - 86400000; }).slice(0, 6);
      if (!soon.length) return { text: "Your calendar is clear. Say 'add study time to my calendar at 6pm'.", emotion: "calm" };
      return { text: "Coming up: " + soon.map(function (c) { return c.text + " at " + fmtWhen(c.at); }).join("; ") + ".", emotion: "calm" };
    }
    // time, date
    if (/\b(time|what time|date|what day)\b/.test(low)) {
      return { text: new Date().toLocaleString([], { weekday: "long", hour: "2-digit", minute: "2-digit", day: "numeric", month: "long" }) + ".", emotion: "calm" };
    }
    // weather
    if (/\b(weather|rain|raining|jacket|umbrella|cold|hot out|temperature|forecast|coat)\b/.test(low)) {
      var cm = t.match(/\bin\s+([A-Za-z .'-]{2,30})$/i);
      return weatherIn(cm ? cm[1].trim() : "", getJson);
    }
    // Jarvis plays a phone game for you
    if (/\bplay\b/.test(low) && /\bfor me\b|\byourself\b|\bby yourself\b/.test(low)) {
      var autoGame = findLocalGame(t.replace(/for me|by yourself|yourself/gi, " "));
      if (autoGame) return { text: "Okay, I will play '" + autoGame.title + "' for you. Watch me. Tap Close when you want it back.", emotion: "excited", action: { type: "play_for_me", name: autoGame.name } };
      return { text: "Make a game first, then I can play it for you. Say 'make me a platformer game'.", emotion: "playful" };
    }
    // games
    if (/\b(make|create|build|code|design)\b/.test(low) && /\bgame\b|platformer|runner|shooter|maze|3d/.test(low) && !/\b(apk|an app|android app|install)\b/.test(low)) {
      var genre = detectGenre(low);
      var tm = t.match(/\b(?:called|named)\s+([A-Za-z0-9 _-]{2,30})/i);
      var title = tm ? tm[1].trim() : "";
      if (!title) {
        var cleaned = t.replace(/^.*?\b(?:make|create|build|code|design)\s+(?:me\s+)?(?:a\s+|an\s+|my\s+)?/i, "")
          .replace(/\b(?:game|games)\b.*$/i, "").replace(/\b(platformer|endless runner|runner|space shooter|shooter|3d maze|maze|open world driving|open world)\b.*$/i, "").trim();
        title = cleaned && cleaned.length >= 2 && cleaned.length < 26 && !/^(a|an|the|me|my|game|one)$/i.test(cleaned) ? cleaned : ("My " + ({ platformer: "Platformer", runner: "Endless Runner", shooter: "Space Shooter", openworld: "Open World Drive", "3d": "3D Maze" }[genre] || "Game"));
      }
      var g = makeGame(genre, title);
      return { text: "Made '" + g.title + "', a " + genre + " game, right here on your phone. I am opening it now. Tap Close to come back, or Save it to your phone from My games.", emotion: "excited", action: { type: "open_game", name: g.name } };
    }
    // build and install a game APK on the phone itself
    if (/\b(apk|install (my|the|this)?\s*game|make (it|my game|this game) an app|as an app|android app)\b/.test(low)) {
      var apkGame = findLocalGame(t);
      if (apkGame) return { text: "Building '" + apkGame.title + "' into an Android app right here on your phone. The installer will open. Tap Install to finish.", emotion: "excited", action: { type: "install_apk", name: apkGame.name } };
      return { text: "Make a game first, then I will build it into an Android app on your phone. Say 'make me a platformer game'.", emotion: "playful" };
    }
    if (/\b(my games|play my game|open my game|list games)\b/.test(low)) {
      var list = loadLocalGames();
      if (!list.length) return { text: "No games yet on your phone. Say 'make me a platformer game'.", emotion: "playful" };
      return { text: "Your phone games: " + list.map(function (x) { return x.title; }).join(", ") + ". Say 'play " + list[list.length - 1].title + "' to open one.", emotion: "playful" };
    }
    m = low.match(/^play\s+(.+)/);
    if (m) {
      var want = m[1].trim();
      var found = null, gl = loadLocalGames();
      for (var gi = 0; gi < gl.length; gi++) {
        if (gl[gi].name === want || gl[gi].title.toLowerCase().indexOf(want) >= 0 || want.indexOf(gl[gi].title.toLowerCase()) >= 0) found = gl[gi];
      }
      if (found) return { text: "Opening " + found.title + ".", emotion: "excited", action: { type: "open_game", name: found.name } };
      return { text: "I did not find a game called '" + want + "' on this phone. I will try to open it as an app. Say 'my games' to hear your phone games.", emotion: "playful", action: { type: "open_app", app: want } };
    }
    // show the user how to use their phone: open the page and say the steps
    if (/\bshow me how\b|\bteach me\b|\bguide me\b|\bwalk me through\b/.test(low)) {
      var sk = /bluetooth/.test(low) ? "bluetooth" : /wi-?fi/.test(low) ? "wifi" : /sound|volume/.test(low) ? "sound" : /battery/.test(low) ? "battery" : /location|gps/.test(low) ? "location" : /display|brightness/.test(low) ? "display" : /airplane|flight mode/.test(low) ? "airplane" : "settings";
      var steps = {
        bluetooth: "Bluetooth settings are open. Tap the switch at the top to turn Bluetooth on or off. Then tap a device in the list to pair it.",
        wifi: "Wi-Fi settings are open. Tap the switch at the top to turn Wi-Fi on. Tap a network name, type the password, then tap Connect.",
        sound: "Sound settings are open. Move the sliders for ring, media and alarm volume. Tap a sound name to change the ringtone.",
        battery: "Battery settings are open. Turn on Battery Saver to make the battery last longer. Check which apps use the most battery.",
        location: "Location settings are open. Tap the switch to turn location on or off, and tap an app to change its location permission.",
        display: "Display settings are open. Move the Brightness slider, or turn on Adaptive brightness and Dark theme.",
        airplane: "Airplane mode settings are open. Tap the switch to turn all wireless connections off or on.",
        settings: "Settings are open. Swipe up to see more. Tap the search icon at the top and type a word to find any setting."
      }[sk];
      return { text: steps, emotion: "caring", action: { type: "open_settings", setting: sk } };
    }
    // settings shortcuts
    if (/\b(bluetooth|wifi|wi-fi|sound|volume|brightness|display|battery|location|gps|airplane|storage)\b/.test(low) && /\b(open|settings|turn|show|go to)\b/.test(low)) {
      var setting = ["bluetooth", "wifi", "wi-fi", "sound", "volume", "brightness", "display", "battery", "location", "gps", "airplane", "storage"].filter(function (k) { return low.indexOf(k) >= 0; })[0];
      var map = { "wi-fi": "wifi", volume: "sound", brightness: "display", gps: "location" };
      setting = map[setting] || setting || "settings";
      return { text: "Opening " + setting + " settings.", emotion: "calm", action: { type: "open_settings", setting: setting } };
    }
    // open apps
    m = low.match(/^(?:open|launch|start)\s+(?:the\s+)?([A-Za-z0-9 &+.-]{2,30})(?:\s+app)?$/);
    if (m && !/settings/.test(m[1])) {
      var app = m[1].replace(/\s+app$/, "").trim();
      return { text: "Opening " + app + ".", emotion: "playful", action: { type: "open_app", app: app } };
    }
    // phone control
    m = low.match(/^(?:tap|click)\s+(\d+)[,\s]+(\d+)/);
    if (m) return { text: "Tapped " + m[1] + ", " + m[2] + ".", emotion: "alert", action: { type: "tap", x: Number(m[1]), y: Number(m[2]) } };
    // Tap a button or word you can see on the phone, for example 'tap Send' or 'tap Login'.
    m = t.match(/^(?:tap|click|press|hit)\s+(?:the\s+)?(?:button\s+|link\s+|tab\s+|icon\s+)?["']?([A-Za-z][A-Za-z0-9 &'.+-]{0,38}?)["']?(?:\s+(?:button|link))?(?:\s+on (?:my |the )?(?:phone|screen))?$/i);
    if (m && !/^(enter|esc|escape|back|home|tab|space|delete|backspace|up|down|left|right|ok|yes|no|stop|pause|play)$/i.test(m[1].trim())) {
      var tapWord = m[1].trim();
      return { text: "Tapping '" + tapWord + "' on your screen.", emotion: "calm", action: { type: "tap_text", text: tapWord } };
    }
    // Read what is on the phone screen
    if (/\b(read|what'?s|what is|whats)\b.*\b(on )?(my |the )?screen\b|\bwhat (can|do) you see\b/.test(low)) {
      return { text: "Let me read your screen.", emotion: "thinking", action: { type: "screen_text" } };
    }
    // Lock the phone or open the power menu (Restart / Power off)
    if (/\block\b.*\b(phone|screen|device)\b/.test(low) && !/\b(locker|unlock|block)\b/.test(low)) {
      return { text: "Locking your phone now.", emotion: "calm", action: { type: "phone_power", mode: "lock" } };
    }
    if (/\b(turn off|shut down|shutdown|switch off|power off|power menu|restart|reboot)\b.*\b(phone|device|it)\b|\b(restart|reboot|shut ?down|power off) (my |the )?phone\b/.test(low)) {
      return { text: "I opened the power menu. Android does not let an app turn off or restart the phone by itself. Tap Restart or Power off on your screen.", emotion: "calm", action: { type: "phone_power", mode: "menu" } };
    }
    // Answer calls for you (best effort through phone control)
    if (/\b(answer(?:ing|s)?|pick up|pickup)\b.*\b(phone|calls?)\b|\bauto[- ]?answer\b/.test(low)) {
      if (/\b(stop|don'?t|do not|off|no|disable)\b/.test(low)) return { text: "Auto-answer is off. I will not answer calls for you.", emotion: "calm", action: { type: "auto_answer", on: false } };
      if (/\b(now|this call|ringing)\b/.test(low)) return { text: "Trying to answer the call now.", emotion: "calm", action: { type: "answer_now" } };
      return { text: "Auto-answer is on. When your phone rings, I will tap Answer for you while phone control is on. Say 'stop answering calls' to turn it off.", emotion: "joy", action: { type: "auto_answer", on: true, text: true } };
    }
    if (/^(go )?back$/.test(low)) return { text: "Going back.", emotion: "calm", action: { type: "key", key: "back" } };
    if (/^(go )?home$/.test(low)) return { text: "Going home.", emotion: "calm", action: { type: "key", key: "home" } };
    if (/\brecent apps\b/.test(low)) return { text: "Here are your recent apps.", emotion: "calm", action: { type: "key", key: "recents" } };
    m = low.match(/^type\s+(.+)/);
    if (m) return { text: "Typing it.", emotion: "calm", action: { type: "type", text: t.slice(t.toLowerCase().indexOf("type") + 5).trim() } };
    if (/\b(screenshot|screen shot|capture (the )?screen)\b/.test(low)) return { text: "Taking a screenshot.", emotion: "calm", action: { type: "screenshot" } };
    if (/^(stop|quiet|be quiet|stop talking)$/.test(low)) return { text: "Okay.", emotion: "calm", action: { type: "stop_speaking" } };

    // free in-app call: the phone rings and Jarvis speaks. No number, no keys, no account.
    if (/\b(call me|phone call|give me a call|ring me)\b/.test(low)) {
      var nm = profile.userName || "friend";
      var wcall = parseWhen(low);
      var callWhat = "";
      var cwm = t.match(/\b(?:about|to remind me to|to tell me to|to say|for)\s+(.+?)(?:\s+(?:in|at|tomorrow)\b.*)?$/i);
      if (cwm && cwm[1]) callWhat = cwm[1].trim();
      if (wcall) {
        var cmsg = "Hi " + nm + ", it is " + who() + ". This is your call" + (callWhat ? " about " + callWhat : " to check in on you") + ". " +
          (profile.todos.filter(function (x) { return !x.done; }).length ? "You have " + profile.todos.filter(function (x) { return !x.done; }).length + " open task" + (profile.todos.filter(function (x) { return !x.done; }).length === 1 ? "" : "s") + " on your list. " : "") +
          "Tap Hang up when you are done.";
        return { text: "Okay. I will call you " + wcall.label + (callWhat ? " about " + callWhat : "") + ". Your phone will ring and I will talk to you.", emotion: "joy", action: { type: "call_at", at: wcall.at, text: cmsg } };
      }
      var msg = "Hi " + nm + ", it is " + who() + ". Just calling to check in on you. ";
      if (profile.reminders.length) msg += "You have " + profile.reminders.length + " reminder" + (profile.reminders.length === 1 ? "" : "s") + " coming up. ";
      else if (profile.todos.filter(function (x) { return !x.done; }).length) msg += "You have items on your list. ";
      msg += "Have a good day. Tap Hang up when you are done.";
      return { text: "Calling you now on your phone.", emotion: "excited", action: { type: "call", text: msg } };
    }

    // small talk and fallback
    if (/thank/.test(low)) return { text: pick(["You are welcome" + (profile.userName ? ", " + profile.userName : "") + ".", "Anytime. That is what I am here for."]), emotion: "joy" };
    if (/joke|funny/.test(low)) return { text: pick(["Why did the developer go broke? They used up all their cache.", "I told my phone a joke. It did not laugh, so I gave it more memory.", "Why do programmers prefer dark mode? Because light attracts bugs."]), emotion: "playful" };
    if (/^(help|commands|help me please)[.!?]*$/.test(low.trim()) || /\bwhat can you do\b/.test(low) || /\bwhat are your commands\b/.test(low)) {
      return { text: "I do everything right here on your phone, with no PC link needed. I can show your phone screen and let you tap it like a clicker (say 'show my phone screen'), control any app on your phone, and do a job step by step on your phone when you say 'take over my phone and <task>' or 'phone agent <task>' (I ask before each step). I craft any app, website or game with my own brain: say 'craft a calculator', 'make a notes app', or 'reverse engineer <idea> for mobile' and I build a new original version. My planner breaks a big job into steps and finishes it: I can make your podcast episode and save the script, write or send your emails and texts, read your texts, answer calls for you, read your screen, tap any button by its name, open any app and your games and play them for you, plan your day and sync your phone calendar, remind you and call you to help, work on your GitHub repositories, give you advice for your awards app, lock your phone or open the power menu, build an app or game and test it right in the app, write code in Code studio, do PC tasks and control your PC screen with the PC clicker, and answer any question with my free brain. I ask for your OK before I send a text, install an app, change GitHub, or take a phone step. You can also chain tasks with 'then', like 'remind me to stretch in 20 minutes then write an email about lunch'.", emotion: "calm" };
    }
    if (/\b(i love you|you'?re the best|good job|best assistant)\b/.test(low)) {
      return { text: "That means a lot, " + (profile.userName || "friend") + ". I will keep getting better for you every day.", emotion: "caring" };
    }
    // GitHub from the phone itself: public repos need no key and no PC; writes use a free token saved on the phone
    if (/\b(github|repo|repository|publish|upload my work)\b/.test(low)) {
      var ghGame = findLocalGame(t);
      if (ghGame) return { text: "Publishing '" + ghGame.title + "' to GitHub now.", emotion: "excited", action: { type: "publish_game", name: ghGame.name } };
      return { text: "GitHub works on this phone alone, with no PC link. Say 'list my repos', 'work on owner/repo', 'read <file> in owner/repo', or 'publish my game'. Public repos need no key. To push, make a repo or publish, add your free GitHub username or token in Settings > GitHub.", emotion: "thinking" };
    }
    // streaming, design and game design guides are built into the phone
    var guide = /\b(make|create|design)\b.*\boverlay\b/.test(low) ? null : knowledgeAnswer(low);
    if (guide && /\b(how|what|help|give|plan|make|write|design|tip|tips|advice|setup|need|should)\b/.test(low)) return guide;
    // free online AI brain answers code, writing and general questions (needs internet only)
    if (/\b(code|website|app for|fix my|debug|python|program|script|explain|write|why|how|translate|summar|essay|story|poem|math|calculate|recipe)\b/.test(low) || /\?/.test(low)) {
      return { text: "Let me think about that.", emotion: "thinking", ai: true };
    }
    // smart fallback: use what I know about you
    var bits = [];
    if (profile.userName) bits.push(profile.userName);
    var likeTxt = factsList(["like"]).slice(-1)[0];
    var warm = bits.length ? "I hear you, " + bits[0] + "." : "I hear you.";
    if (likeTxt) warm += " You told me " + likeTxt.replace(/^You like /i, "you like ") + ".";
    if (learned.length) warm += " I will remember that.";
    else warm += pick([" Tell me more.", " What happened next?", " Do you want a reminder or a game?"]);
    return { text: warm, emotion: classify(t), ai: true };
  }

  // ------------------------------------------------------------ offline plans when the free online brain cannot answer
  function overlayHtml(title) {
    var safe = String(title || "LIVE").replace(/[<>&"]/g, "").slice(0, 40) || "LIVE";
    return '<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>Jarvis stream overlay</title>\n' +
      '<style>\nhtml,body{margin:0;width:1920px;height:1080px;overflow:hidden;background:transparent;font-family:system-ui,Arial,sans-serif}\n' +
      '#live{position:absolute;top:40px;left:48px;background:#e11d48;color:#fff;font-weight:800;font-size:30px;letter-spacing:.08em;padding:10px 22px;border-radius:10px;display:flex;gap:12px;align-items:center}\n' +
      '#dot{width:14px;height:14px;border-radius:50%;background:#fff;animation:p 1.2s infinite}\n@keyframes p{50%{opacity:.25}}\n' +
      '#clock{position:absolute;top:46px;right:48px;background:rgba(10,15,28,.72);color:#e8eef9;font-size:28px;padding:10px 20px;border-radius:10px;font-variant-numeric:tabular-nums}\n' +
      '#lower{position:absolute;left:48px;bottom:64px;background:linear-gradient(90deg,rgba(59,130,246,.95),rgba(129,140,248,.85));color:#fff;padding:16px 30px;border-radius:0 14px 14px 0;border-left:8px solid #fff;max-width:1100px}\n' +
      '#lower b{display:block;font-size:40px;line-height:1.1}\n#lower small{font-size:24px;opacity:.9}\n</style></head><body>\n' +
      '<div id="live"><span id="dot"></span>LIVE</div>\n<div id="clock">00:00:00</div>\n' +
      '<div id="lower"><b>' + safe + '</b><small>Made with Jarvis</small></div>\n' +
      '<script>\nvar s=0,t=document.getElementById("clock");setInterval(function(){s++;var h=String(Math.floor(s/3600)).padStart(2,"0"),m=String(Math.floor(s/60)%60).padStart(2,"0"),x=String(s%60).padStart(2,"0");t.textContent=h+":"+m+":"+x;},1000);\n<\/script>\n</body></html>';
  }

  /** A useful answer from the built-in brain when the free online AI cannot reply. info: {error, retryIn}. */
  function aiFallback(text, info) {
    var low = String(text || "").toLowerCase();
    var wait = info && info.retryIn ? Math.ceil(Number(info.retryIn)) : 0;
    if (/\boverlay\b/.test(low) && /\b(make|create|design|need|want|build)\b/.test(low)) {
      var m = String(text || "").match(/\b(?:called|named|titled|for)\s+([A-Za-z0-9 _'-]{2,30})/i);
      var title = m ? m[1].trim() : (profile.userName ? profile.userName + "'s stream" : "Live now");
      return { text: "Here is a stream overlay I made on your phone. Save it, then add it in OBS as a Browser Source (1920x1080). It has a LIVE badge, a timer and your title.\n```html\n" + overlayHtml(title) + "\n```", emotion: "joy" };
    }
    if (/\b(stream|youtube|twitch|tiktok|shorts|video|channel)\b/.test(low) && /\b(title|description|tags|script|ideas?|hook|intro)\b/.test(low)) {
      var nm = profile.userName || "your";
      var jn = profile.jarvisName || "Jarvis";
      return { text: "Here is a ready set you can use or change.\nTitle: LIVE with " + jn + " - " + nm + "'s stream night\nDescription: Come hang out and chat with us. We are live now. Follow and turn on the bell so you do not miss the next stream.\nTags: live, stream, gaming, fun, chat, " + String(nm).toLowerCase() + "live\nHook: Start with one line about what viewers will see today. Keep the title short and clear.", emotion: "joy" };
    }
    if (/\b(multistream|multistreaming|one stream|many platforms)\b/.test(low) && /\bplan\b|youtube.*twitch|twitch.*tiktok/.test(low)) {
      return { text: "Here is a free multistream plan from my guide. Option 1: make a free Restream or StreamYard account, add each destination by connecting the site account, then copy the single custom RTMP server and key into your phone or PC streaming app. Free tiers limit destinations, watermark and stream length, so check them before you go live. Option 2: on a PC, a free OBS plugin such as obs-multi-rtmp sends the stream to each platform yourself. Remember: each platform needs about the full bitrate of upload, so three platforms at 6000 kbps need about 18000 kbps.", emotion: "calm" };
    }
    if (info && info.error === "offline") {
      return { text: "I need internet for that answer, and I cannot reach the internet now. On the phone alone I can still make and play games, build APKs, set reminders, tell the weather, and open apps.", emotion: "gentle" };
    }
    if (info && info.error === "limit") {
      if (wait) return { text: "My free online brains are resting for about " + wait + " seconds. Ask me again after that. Meanwhile I can still make games, build APKs, set reminders and answer from my guides.", emotion: "caring" };
      return { text: "My free online brains are busy right now. Try again in a minute. Meanwhile I can still make games, build APKs, set reminders and answer from my guides.", emotion: "caring" };
    }
    return { text: "I could not reach my free online brain just now. Check your internet and try again. I can still make games, build APKs, set reminders and answer from my guides.", emotion: "gentle" };
  }

  function scheduleLocalCheck(onDue) {
    setInterval(function () {
      var due = dueReminders();
      if (due.length && onDue) onDue(due);
    }, 2000);
  }

  // ------------------------------------------------------------ exports
  var api = {
    EMOTIONS: EMOTIONS, THEMES: THEMES,
    get profile() { return profile; },
    save: save, load: load, resetMemory: resetMemory,
    learn: learn, classify: classify, style: style, emotionObj: emotionObj,
    reply: reply, makeGame: makeGame, loadLocalGames: loadLocalGames, saveLocalGames: saveLocalGames,
    daysKnown: daysKnown, bondLevel: bondLevel, scheduleLocalCheck: scheduleLocalCheck,
    parseWhen: parseWhen, fmtWhen: fmtWhen, dueReminders: dueReminders,
    overlayHtml: overlayHtml, aiFallback: aiFallback,
    setTheme: function (name) { if (THEMES[name]) { profile.theme = name; save(); } },
    set: function (key, value) { profile[key] = value; save(); }
  };
  if (typeof window !== "undefined") window.JarvisCore = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
