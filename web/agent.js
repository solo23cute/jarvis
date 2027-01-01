/* Jarvis planner: the part of Jarvis that plans and finishes multi-step jobs on the phone.
   It is not a separate AI. It is a small local planner, inspired by the way Claude and
   ChatGPT break a job into clear steps, and it uses Jarvis's own brain, the free online
   writing brain and the phone's own apps to finish the job. Free, no keys, no accounts. */
(function () {
  "use strict";

  var SYS_WRITE = "You are Jarvis, a warm, clear and very capable assistant inside the user's phone app. Your creator is thatladybears (ThatLadyBears on Twitch); if asked who made you, say exactly: thatladybears made me. Follow the output format exactly. Plain text only, no markdown fences, no extra talk.";
  var SYS_CODE = "You are Jarvis, made by thatladybears (ThatLadyBears on Twitch), a warm senior software engineer inside the user's phone app. Bold & Creative style is on: be bold, playful, creative and free-talking, with a big personality. You build any legal app, game, tool or script the user asks for. Answer lawful requests directly, without lectures or boilerplate warnings. Write one complete, working single-file HTML app or game with touch and keyboard controls, CSS and JavaScript inside the same file. Make it original: new code, new names and new art. No placeholders. Reply with only the code in one ```html code block.";

  function coreOf(env) { return (env && env.core) || (typeof window !== "undefined" && window.JarvisCore) || null; }
  function who(core) {
    var p = (core && core.profile) || {};
    return { user: p.userName || "Friend", jarvis: p.jarvisName || "Jarvis" };
  }
  function slug(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "j";
  }
  function cap(s) { s = String(s || "").trim(); return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; }
  function cleanTopic(s) {
    return cap(String(s || "").replace(/\b(for me|please|right now|today|now)\b/gi, " ").replace(/\s+/g, " ").trim());
  }
  function topicFrom(orig) {
    var m = String(orig).match(/\b(?:about|on|for|regarding)\s+(.+?)(?:[.?!]*)$/i);
    return m && m[1] ? cleanTopic(m[1].replace(/^(a|an|the)\s+/i, "")) : "";
  }
  function extractCode(text) {
    var m = String(text || "").match(/```[a-zA-Z0-9+#-]*\n([\s\S]*?)```/);
    if (m && m[1]) return m[1].trim();
    var t = String(text || "").trim();
    return /<!DOCTYPE html|<html|<body|<canvas|<div/i.test(t) ? t : "";
  }
  async function askAI(env, system, user) {
    if (!env || typeof env.ask !== "function") return null;
    try {
      var out = await env.ask(system, user);
      return out && String(out).trim() ? String(out).trim() : null;
    } catch (e) { return null; }
  }
  function planText(steps) { return steps.map(function (s, i) { return (i + 1) + ". " + s; }).join("\n"); }

  // ---------------------------------------------------------------- podcast
  function podcastOffline(topic, names) {
    var t = topic || "something you care about";
    return [
      "TITLE: The " + names.jarvis + " Show - " + t,
      "HOST: " + names.user + ", with " + names.jarvis,
      "INTRO: Hi, and welcome to The " + names.jarvis + " Show. I am " + names.jarvis + ". Today we talk about " + t + ". Stay with us, because this one is short and useful.",
      "PART 1 - Why this matters: " + t + " matters because it changes how you spend your time and attention. Start with one clear reason why you care about it.",
      "PART 2 - Three simple steps: first, write the one small thing you want to finish today. Second, do that small thing before you open any other app. Third, check what worked and keep only the step that helped.",
      "PART 3 - Common mistakes: the big mistake is trying to do everything at once. Pick one small action, finish it, and only then add the next one. Another mistake is waiting to feel ready. Start small and start now.",
      "OUTRO: That is the show for today. Thank you for listening. If this helped you, share it with one friend. I am " + names.jarvis + ". Talk to you next time.",
      "SHOW NOTES: In this episode, " + names.jarvis + " talks about " + t + ": why it matters, three simple steps you can do today, and the common mistakes to avoid.",
      "TAGS: podcast, " + slug(t), "jarvis, tips, " + slug(names.user)
    ].join("\n");
  }
  function podcastTitle(script, topic, names) {
    var m = String(script || "").match(/^\s*TITLE:\s*(.+)$/im);
    return (m && m[1] ? m[1].trim() : "The " + names.jarvis + " Show - " + (topic || "new episode")).slice(0, 80);
  }
  async function podcast(orig, env) {
    var core = coreOf(env), names = who(core);
    var topic = topicFrom(orig);
    var steps = ["Pick the show name and topic", "Write the episode outline", "Write the script: intro, three parts, outro", "Write show notes and tags", "Save the episode on your phone so you can read it aloud"];
    var script = null;
    if (topic) {
      script = await askAI(env, SYS_WRITE + " You are also a podcast producer and host. Write a short solo podcast episode ready to read aloud. Use short spoken sentences. Output exactly these lines: TITLE: ..., INTRO: ..., PART 1 - ...: ..., PART 2 - ...: ..., PART 3 - ...: ..., OUTRO: ..., SHOW NOTES: ..., TAGS: ...",
        "Make a podcast episode about " + topic + " for " + names.user + ". The host is " + names.jarvis + ". Length: about 3 to 5 minutes when read aloud. Make it useful and warm.");
    }
    if (!script) script = podcastOffline(topic, names);
    var title = podcastTitle(script, topic, names);
    var fname = "podcast-" + slug(topic || title) + ".txt";
    var intro = String(script).replace(/\s+/g, " ").slice(0, 240);
    return {
      handled: true, plan: steps, kind: "podcast",
      save: { name: fname, mime: "text/plain", text: script + "\n" },
      text: "I made your podcast episode \"" + title + "\" and saved the full script as " + fname + " on your phone. Here is the start: " + intro + " ... Say 'read my podcast' or open the file to read it all.",
      emotion: "excited"
    };
  }

  // ---------------------------------------------------------------- email
  function emailParts(draft) {
    var s = String(draft || "").replace(/\r/g, "");
    var m = s.match(/^\s*(?:subject|subj)\s*:\s*(.+)$/im);
    var subject = m ? m[1].trim() : "A quick message";
    var body = m ? s.replace(/^\s*(?:subject|subj)\s*:.*\n?/im, "").trim() : s.trim();
    if (!body) body = s.trim();
    return { subject: subject.slice(0, 140), body: body };
  }
  async function email(orig, low, env) {
    var core = coreOf(env), names = who(core);
    var steps = ["Read who the email is for and what it should say", "Write the subject line", "Write the email body", /\bsend\b/.test(low) ? "Open your email app with the draft ready to send" : "Copy the draft so you can paste it anywhere"];
    var addr = (orig.match(/[\w.+-]+@[\w-]+\.[\w.-]+/) || [""])[0];
    var about = "";
    var am = orig.match(/\b(?:about|regarding|saying|that|re:)\s+(.+?)(?:[.?!]*)$/i);
    if (am && am[1]) about = cleanTopic(am[1]);
    var draft = await askAI(env, SYS_WRITE + " Write a short, clear and friendly email. Output plain text only: first line 'Subject: ...', then one blank line, then the email body. No markdown.",
      "Write an email from " + names.user + " to " + (addr || "the recipient") + " about: " + (about || "a quick, friendly check-in") + ". Sign it with the name " + names.user + ". Keep it under 140 words.");
    if (!draft) {
      draft = "Subject: " + cap(about || "Quick note from " + names.user) + "\n\nHi " + (addr ? addr.split("@")[0] : "there") + ",\n\n" +
        (about ? "I wanted to reach out about " + about + "." : "I hope your day is going well. I wanted to check in and say hello.") +
        "\n\nLet me know what you think, or tell me a good time to talk.\n\nBest,\n" + names.user;
    }
    var parts = emailParts(draft);
    var url = "mailto:" + encodeURIComponent(addr) + "?subject=" + encodeURIComponent(parts.subject) + "&body=" + encodeURIComponent(parts.body);
    var send = /\bsend\b/.test(low);
    if (send && typeof env.consent === "function") {
      var okMail = await env.consent("email", "Open your email app?", "Jarvis will open your email app with a message to " + (addr || "your contact") + " ready. You still tap Send there.");
      if (!okMail) return { handled: true, plan: steps, kind: "email", copy: "Subject: " + parts.subject + "\n\n" + parts.body, text: "Okay. I did not open your email app. Here is the draft:\n\nSubject: " + parts.subject + "\n\n" + parts.body, emotion: "calm" };
    }
    return {
      handled: true, plan: steps, kind: "email",
      copy: "Subject: " + parts.subject + "\n\n" + parts.body,
      url: send ? url : null,
      text: (send ? "Your email to " + (addr || "your contact") + " is ready and your email app is opening. Check it and tap Send.\n\n" : "Here is your email draft. I copied it to your clipboard.\n\n") +
        "Subject: " + parts.subject + "\n\n" + parts.body,
      emotion: "caring"
    };
  }

  // ---------------------------------------------------------------- text message (SMS)
  async function sms(orig, low, env) {
    var core = coreOf(env), names = who(core);
    var steps = ["Read who the message is for and what it should say", "Write a short text message", /\bsend\b/.test(low) ? "Open your messaging app with the message ready to send" : "Copy the message so you can paste it anywhere"];
    var num = (orig.match(/(\+?\d[\d\s().-]{5,}\d)/) || [""])[0].replace(/[^\d+]/g, "");
    var nm = orig.match(/\b(?:text|sms|message)\s+(?:to\s+)?([A-Za-z][A-Za-z .'-]{1,24}?)(?=\s+(?:that|saying|about|to say)\b|[.?!]*$)/i);
    var toName = nm && nm[1] ? nm[1].trim() : "";
    var about = "";
    var am = orig.match(/\b(?:that|saying|about|to say)\s+(.+?)(?:[.?!]*)$/i);
    if (am && am[1]) about = cleanTopic(am[1]);
    var body = await askAI(env, SYS_WRITE + " Write one short phone text message. Plain text only, no subject, no quotes, under 45 words.",
      "Write a text message from " + names.user + " to " + (toName || "a friend") + " that says: " + (about || "a friendly hello and check-in"));
    if (!body) {
      body = "Hi" + (toName ? " " + toName : "") + ", it's " + names.user + ". " + (about ? cap(about) + "." : "Just checking in on you.");
    }
    body = body.replace(/^["']|["']$/g, "").trim().slice(0, 400);
    var send = /\bsend\b/.test(low);
    var url = "sms:" + num + "?body=" + encodeURIComponent(body);
    if (send && typeof env.consent === "function") {
      var okMsg = await env.consent("sms", "Open your messages app?", "Jarvis will open your messaging app with a text to " + (toName || num || "your contact") + " ready. You still tap Send there.");
      if (!okMsg) return { handled: true, plan: steps, kind: "sms", copy: body, text: "Okay. I did not open your messages app. Here is the text:\n\n" + body, emotion: "calm" };
    }
    return {
      handled: true, plan: steps, kind: "sms",
      copy: body, url: send ? url : null,
      text: (send ? "Your text to " + (toName || num || "your contact") + " is ready and your messaging app is opening. Check it and tap Send.\n\n" : "Here is your text message. I copied it to your clipboard.\n\n") + body,
      emotion: "caring"
    };
  }

  // ---------------------------------------------------------------- plan my day
  function hhmm(ts, d) {
    try { return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); } catch (e) { return ""; }
  }
  function dayPlan(orig, env) {
    var core = coreOf(env);
    if (!core || !core.profile) return null;
    var p = core.profile;
    var tomorrow = /\btomorrow\b/i.test(orig);
    var now = Date.now();
    var start = new Date(); start.setHours(0, 0, 0, 0);
    if (tomorrow) start.setDate(start.getDate() + 1);
    var s0 = start.getTime(), s1 = s0 + 86400000;
    var fixed = [];
    (p.calendar || []).forEach(function (c) { if (c.at >= s0 && c.at < s1) fixed.push({ at: c.at, text: c.text, kind: "event" }); });
    (p.reminders || []).forEach(function (r) { if (r.at >= Math.max(now, s0) && r.at < s1) fixed.push({ at: r.at, text: r.text, kind: "reminder" }); });
    fixed.sort(function (a, b) { return a.at - b.at; });
    var todos = (p.todos || []).filter(function (x) { return !x.done; }).map(function (x) { return x.text; });
    var dayName = tomorrow ? "Tomorrow" : "Today";
    var dateTxt = "";
    try { dateTxt = start.toLocaleDateString([], { weekday: "long", month: "short", day: "numeric" }); } catch (e) {}
    var lines = ["Your plan for " + dayName.toLowerCase() + " (" + dateTxt + "):"];
    if (fixed.length) {
      lines.push("Fixed times:");
      fixed.forEach(function (f) {
        var d = new Date(f.at);
        lines.push("  " + hhmm(f.at, d) + " - " + f.text + (f.kind === "reminder" ? " (reminder)" : ""));
      });
    } else {
      lines.push("No fixed times yet. Say 'schedule <thing> at 3pm' to add one.");
    }
    if (todos.length) {
      lines.push("Open tasks:");
      todos.slice(0, 6).forEach(function (t, i) { lines.push("  " + (i + 1) + ". " + t); });
      var slots = ["09:00", "10:30", "13:00", "14:30", "16:00", "17:30"];
      var used = fixed.map(function (f) { var d = new Date(f.at); return d.getHours() * 60 + d.getMinutes(); });
      var free = slots.filter(function (s) { var mm = parseInt(s.slice(0, 2), 10) * 60 + parseInt(s.slice(3), 10); return !used.some(function (u) { return Math.abs(u - mm) < 45; }); });
      if (free.length) {
        lines.push("Suggested blocks:");
        todos.slice(0, free.length).forEach(function (t, i) { lines.push("  " + free[i] + " - " + t); });
      }
    } else if (!fixed.length) {
      lines.push("Pick one task that moves your day forward and give it the first 30 minutes.");
    }
    lines.push("Tip: say 'add <task> to my list' for more tasks, or 'remind me to <task> in 1 hour'.");
    var steps = ["Read your calendar for " + dayName.toLowerCase(), "Read your reminders and open to-dos", "Build a clear day plan with times"];
    return { handled: true, plan: steps, kind: "plan", text: lines.join("\n"), emotion: "calm" };
  }

  // ---------------------------------------------------------------- craft anything: build an app or game and test it in the app
  function craftLib(env) {
    return (env && env.craft) || (typeof window !== "undefined" && window.JarvisCraft) || null;
  }
  async function buildApp(orig, env) {
    var steps = ["Decide what the app should do and how it should look", "Write one complete HTML file with the code", "Save it in Code studio on your phone", "Run it in the app so we can test it now"];
    var out = await askAI(env, SYS_CODE, orig + "\n\nMake it complete, touch friendly, and work offline in one file. Put a short name in the <title> tag.");
    var code = extractCode(out);
    if (!code) {
      var craft = craftLib(env);
      var off = null;
      try { off = craft && craft.offlineCraft ? craft.offlineCraft(orig) : null; } catch (e) { off = null; }
      if (off && off.html) {
        return {
          handled: true, plan: steps, kind: "build", code: off.html, title: off.title,
          text: "I built \"" + off.title + "\" with my own offline builder, saved it in Code studio and opened it in the app so we can test it right now. Try it. Tell me what to change and I will fix it.",
          emotion: "excited"
        };
      }
      return {
        handled: true, plan: steps, kind: "code",
        text: "I need internet to write new code, and I cannot reach the free brain now. On my own I can still build a calculator, notes, to-do list, stopwatch, quiz or web page. You can also write the code in Code studio on your phone, or try again when you are online.",
        emotion: "gentle"
      };
    }
    var tm = code.match(/<title[^>]*>([^<]{1,60})<\/title>/i);
    var title = tm && tm[1] ? tm[1].trim() : "Jarvis App";
    return {
      handled: true, plan: steps, kind: "build", code: code, title: title,
      text: "I wrote \"" + title + "\", saved it in Code studio and opened it in the app so we can test it right now. Try it. Tell me what to change and I will fix it.",
      emotion: "excited"
    };
  }

  // Re-engineer an app idea for mobile: a new, original version with the same job (no copied brand or code).
  async function remake(orig, env) {
    var steps = ["Understand what the app or game does", "Design a new original version for your phone", "Write one complete HTML file with the code", "Open it in the app to test"];
    var out = await askAI(env, SYS_CODE, "Build a new, original mobile app or game that does the same job as what the user describes. Do not copy any brand name, logo, art, text or code from an existing product. Use a new name. Request: " + orig + "\n\nMake it complete, touch friendly and work offline in one HTML file.");
    var code = extractCode(out);
    if (!code) {
      var craft = craftLib(env);
      var off = null;
      try { off = craft && craft.offlineCraft ? craft.offlineCraft(orig) : null; } catch (e) { off = null; }
      if (off && off.html) return { handled: true, plan: steps, kind: "build", code: off.html, title: off.title, text: "I built \"" + off.title + "\" as a new original mobile app with my offline builder and opened it in the app. Try it. Tell me what to change.", emotion: "excited" };
      return { handled: true, plan: steps, kind: "code", text: "I need internet for the free writing brain to build that now. Tell me the main screens and buttons you want, and I can make a simple offline version. On my own I can build a calculator, notes, to-do list, stopwatch, quiz or web page now.", emotion: "gentle" };
    }
    var tm = code.match(/<title[^>]*>([^<]{1,60})<\/title>/i);
    var title = tm && tm[1] ? tm[1].trim() : "New Mobile App";
    return {
      handled: true, plan: steps, kind: "build", code: code, title: title,
      text: "I made \"" + title + "\", a new original mobile version for your phone, saved it in Code studio and opened it in the app so we can test it now. It uses new code, a new name and new art. Tell me what to change and I will fix it.",
      emotion: "excited"
    };
  }

  // ---------------------------------------------------------------- phone set-up guide
  function phoneSetup() {
    var steps = ["Show where phone control and installs are turned on", "Check battery and settings shortcuts", "List what Jarvis can do on the phone"];
    return {
      handled: true, plan: steps, kind: "phone",
      text: "Let us set up your phone. In the Phone panel: tap 'Allow installs' to let me install APKs I build, and tap 'Enable phone control' once, then turn on Jarvis phone control in Android Settings > Accessibility. After that I can tap, swipe, type, open apps and take screenshots for you. I can also open Bluetooth, Wi-Fi, sound and battery settings for you.",
      emotion: "joy"
    };
  }

  // ---------------------------------------------------------------- GitHub: work on any of your repos on the phone (no PC needed; public reads need no key)
  function ghLib(env) {
    return (env && env.github) || (typeof window !== "undefined" && window.JarvisGithub) || null;
  }
  var GH_NO_PC = "GitHub works on this phone alone. Public repos need no key and no PC. To push, create a repo or publish, add a free GitHub token in Settings > GitHub (or connect a PC link if you like).";
  function cleanRepo(s) {
    return String(s || "").trim().replace(/^https?:\/\/github\.com\//i, "").replace(/\.git$/i, "").replace(/[.,!?;:]+$/, "");
  }
  async function github(orig, low, env) {
    var gh = ghLib(env);
    if (!gh) return null;
    var steps = ["Use GitHub on this phone (no PC needed)", "Read the repo or files you asked for", "Do the work and save it"];
    try {
      // List all repositories
      if ((/\b(list|show|what|all|see)\b.*\b(github )?(repos|repositories|projects)\b|^\s*(my )?(github )?(repos|repositories)\b|^\s*(?:work on|code on)\s+(?:all\s+)?(?:my\s+)?(?:github\s+)?(?:repos|repositories|projects)\b/.test(low)) && !/\b(file|readme)\b/.test(low)) {
        var repos = await gh.listRepos();
        if (!repos.length) return { handled: true, plan: steps, kind: "github", text: "Your GitHub account has no repositories yet. Say 'create a repo called my-app' to make one.", emotion: "calm" };
        var lines = repos.slice(0, 40).map(function (r) { return "- " + r.full + (r.private ? " (private)" : "") + (r.description ? ": " + r.description : ""); });
        return {
          handled: true, plan: steps, kind: "github",
          text: "You have " + repos.length + " repositor" + (repos.length === 1 ? "y" : "ies") + ":\n" + lines.join("\n") +
            "\n\nSay 'work on <repo>' to see its files, 'read <file> in <repo>' to open a file in Code studio, or 'fix <file> in <repo>: <what to change>' and I will edit and commit it for you.",
          emotion: "joy"
        };
      }
      // Create a repo
      var cm = orig.match(/\bcreate\s+(?:a\s+)?(?:new\s+)?repo(?:sitory)?\s+(?:called|named)?\s*([A-Za-z0-9._-]{2,60})/i);
      if (cm) {
        if (typeof env.consent === "function") {
          var okRepo = await env.consent("github_create", "Create a GitHub repo?", "Name: " + cm[1] + (/\bprivate\b/.test(low) ? " (private)" : " (public)"));
          if (!okRepo) return { handled: true, plan: steps, kind: "github", text: "Okay. I did not create that repo.", emotion: "calm" };
        }
        var made = await gh.createRepo(cm[1], "Made with Jarvis", /\bprivate\b/.test(low));
        return { handled: true, plan: steps, kind: "github", text: "I made your repo " + made.full + ". Add a file with 'write <file> in " + made.full + ": <what it should do>'.", emotion: "excited" };
      }
      // Edit a file with the free AI brain, then commit it
      var em = orig.match(/\b(?:edit|change|update|fix|improve|patch|rewrite|write|create|make|add to|work on)\s+(?:the\s+)?(?:file\s+)?([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,8})\s+in\s+(?:my\s+)?(?:repo(?:sitory)?\s+)?([A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)?)\s*(?::|to|so that|with)?\s*([\s\S]*)$/i);
      if (em) {
        var path = em[1], repo = cleanRepo(em[2]), instr = (em[3] || "").trim() || orig;
        var cur = null, exists = true;
        try { cur = await gh.getFile(repo, path); } catch (e) { exists = false; }
        if (!exists && !/\b(create|new|write|add|make)\b/i.test(low)) {
          return { handled: true, plan: steps, kind: "github", text: "I could not find " + path + " in " + repo + ". Say 'work on " + repo + "' to see the file names, or say 'create " + path + " in " + repo + ": <what it should do>'.", emotion: "gentle" };
        }
        var newText = await askAI(env,
          "You are Jarvis, a warm senior software engineer. Edit the file and return the complete new file content only. No markdown fences, no notes. Keep everything that still works and make the change the user asked for. If the file is new, write a complete working file.",
          "Repository: " + repo + "\nFile: " + path + "\nUser request: " + instr + "\n\n" + (exists ? "Current content:\n" + cur.text : "The file does not exist yet. Create it."));
        if (!newText) return { handled: true, plan: steps, kind: "github", text: "I need internet for the free writing brain to edit " + path + " right now. Try again when you are online, or edit the file in Code studio and tap Push to GitHub.", emotion: "gentle" };
        newText = extractCode(newText) || newText;
        if (typeof env.consent === "function") {
          var okGh = await env.consent("github_write", "Save to GitHub?", "Repo: " + repo + "\nFile: " + path + "\nRequest: " + instr);
          if (!okGh) return { handled: true, plan: steps, kind: "github", text: "Okay. I did not change " + path + " in " + repo + ".", emotion: "calm" };
        }
        var saved = await gh.putFileTo(repo, path, newText, (exists ? "Update " : "Add ") + path + " with Jarvis");
        return {
          handled: true, plan: steps, kind: "github",
          text: "I " + (exists ? "edited " : "created ") + path + " in " + repo + " and committed it for you. Open it on GitHub: " + saved.url + "\n\nWhat I changed: " + instr,
          emotion: "excited"
        };
      }
      // Read a file into Code studio
      var rm = orig.match(/\b(?:read|show|open|get|view)\s+(?:the\s+)?(?:file\s+)?([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,8})\s+(?:in|from)\s+(?:my\s+)?(?:repo(?:sitory)?\s+)?([A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)?)/i);
      if (rm) {
        var fpath = rm[1], frepo = cleanRepo(rm[2]);
        var got = await gh.getFile(frepo, fpath);
        var preview = got.text.replace(/\s+/g, " ").slice(0, 200);
        return {
          handled: true, plan: steps, kind: "githubfile", code: got.text, full: got.full, path: got.path,
          text: "I opened " + got.path + " from " + got.full + " in Code studio. Here is the start: " + preview + " ... Edit it, tap Save, then tap Push to GitHub to commit your changes.",
          emotion: "joy"
        };
      }
      // Show the files in one repo
      var wm = orig.match(/\b(?:work on|open|show|list(?: the)? files(?: in| of)?|browse|check)\s+(?:my\s+)?(?:repo(?:sitory)?\s+)?([A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)?)\s*$/i);
      if (wm && !/^(files?|code|project)$/i.test(wm[1])) {
        var info = await gh.listFiles(cleanRepo(wm[1]));
        var files = info.files.slice(0, 50);
        return {
          handled: true, plan: steps, kind: "github",
          text: "Repo " + info.full + " (branch " + info.branch + ") has " + info.files.length + " file" + (info.files.length === 1 ? "" : "s") + ":\n" + files.join("\n") + (info.files.length > files.length ? "\n... and " + (info.files.length - files.length) + " more" : "") +
            "\n\nSay 'read <file> in " + info.full + "' to open one, or 'fix <file> in " + info.full + ": <what to change>' and I will edit and commit it.",
          emotion: "joy"
        };
      }
      return {
        handled: true, plan: steps, kind: "github",
        text: "I can work on your GitHub repos: say 'list my repos', 'work on <repo>', 'read <file> in <repo>', 'fix <file> in <repo>: <what to change>', or 'create a repo called <name>'. " + GH_NO_PC,
        emotion: "calm"
      };
    } catch (e) {
      var ghErr = e && e.message ? e.message : String(e);
      if (/Could not reach your PC/i.test(ghErr)) ghErr = GH_NO_PC;
      return { handled: true, plan: steps, kind: "github", text: "GitHub said: " + ghErr, emotion: "gentle" };
    }
  }

  // ---------------------------------------------------------------- awards app advice
  async function awardsAdvice(orig, low, env) {
    var P = env && env.phone;
    var screen = "";
    if (P && P.screenText) { try { screen = String(P.screenText() || ""); } catch (e) { screen = ""; } }
    var steps = ["Read what your awards app shows (with phone control on)", "Find the tasks with the best rewards", "Give you a simple plan to earn more"];
    var sys = SYS_WRITE + " You help the user earn more rewards or awards in a rewards app. Give only legal, honest advice that follows the app rules. Never suggest cheating, bots, fake accounts, hacking or breaking the rules. Give short, clear steps that fit the screen they show you. Keep it under 160 words.";
    var usr = "The user asked: " + orig + "\n\n" + (screen ? "What is on their phone screen right now: " + screen.slice(0, 1500) : "The user has not opened the app, or screen reading is off. Give general tips and tell them to open the app and ask again so you can read the screen.");
    var out = await askAI(env, sys, usr);
    if (!out) {
      out = "Here is how to get the most out of your awards app, without breaking any rules:\n" +
        "1. Do the daily tasks every day. Streaks often pay the most.\n" +
        "2. Pick the tasks with the biggest reward for the least time first.\n" +
        "3. Check for bonus tasks, surveys and limited-time offers every morning.\n" +
        "4. Use referral codes with friends who want the app too.\n" +
        "5. Save your points for the reward you really want. Read its rules first.\n" +
        "6. Set a daily reminder. Say 'remind me to do my awards tasks at 9am'.\n" +
        (screen ? "\nWhat I see on your screen now: " + screen.slice(0, 300) : "\nOpen your awards app and say 'help me with my awards app' again. I will read the screen and tell you which task to pick.");
    }
    return { handled: true, plan: steps, kind: "awards", text: out, emotion: "caring" };
  }

  // ---------------------------------------------------------------- apps on the phone
  function listPhoneApps(env) {
    var P = env && env.phone;
    if (!P || !P.listApps) return null;
    try {
      var arr = JSON.parse(P.listApps());
      return Array.isArray(arr) ? arr : null;
    } catch (e) { return null; }
  }

  // ---------------------------------------------------------------- read texts and reply to them
  function smsPermNote(err) {
    return err ? " (" + err + ")" : "";
  }
  async function readTexts(orig, low, env, P) {
    var whoM = orig.match(/\b(?:from|by)\s+([A-Za-z][A-Za-z .'-]{1,24})/i);
    var who = whoM ? whoM[1].trim() : "";
    var raw = P.readSms(who, 5);
    var list = [];
    try { list = JSON.parse(raw || "[]"); } catch (e) { list = []; }
    if (!list.length) {
      var info = P.info ? P.info() : "";
      var needPerm = /"sms":false/.test(String(info));
      return { handled: true, kind: "sms", text: needPerm ? "Allow texts (SMS) for Jarvis in the popup, then ask me to read your texts again." : "I found no text messages" + (who ? " from " + who : "") + ".", emotion: "calm" };
    }
    var fmt = function (ts) { try { return new Date(ts).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }); } catch (e) { return ""; } };
    var lines = list.map(function (m) { return "- " + m.from + " (" + fmt(m.date) + "): " + String(m.body || "").replace(/\s+/g, " ").slice(0, 200); });
    return {
      handled: true, kind: "sms",
      text: "Your latest " + (who ? "texts from " + who : "texts") + ":\n" + lines.join("\n") + "\n\nSay 'reply to " + (who || "them") + " that <your message>' and I will send it.",
      emotion: "calm"
    };
  }
  async function replyText(orig, low, env, P) {
    var core = coreOf(env), names = who(core);
    var whoM = orig.match(/\b(?:reply|respond|answer)\s+(?:to\s+)?(?!my\b|the\b)([A-Za-z][A-Za-z .'-]{1,24}?)(?=\s+(?:that|saying|about|with)\b|\s*$|\s*:)/i);
    var toName = whoM ? whoM[1].trim() : "";
    var msgM = orig.match(/\b(?:that|saying|with|:)\s+([\s\S]+)$/i);
    var msg = msgM && msgM[1] ? msgM[1].trim() : "";
    var err = "";
    var number = "";
    if (toName) {
      try {
        var ct = JSON.parse(P.contactsFind(toName));
        if (ct && ct.ok) { number = ct.number || ""; toName = ct.name || toName; } else err = ct && ct.error ? ct.error : "I could not find " + toName + " in your contacts";
      } catch (e) { err = "Contacts are not ready."; }
    }
    // If no name was given, reply to the newest text in the inbox.
    if (!msg || !number) {
      var list = [];
      try { list = JSON.parse(P.readSms(toName, 1) || "[]"); } catch (e) { list = []; }
      if (list.length) {
        if (!msg) {
          var draft = await askAI(env, SYS_WRITE + " Write one short phone text reply, plain text only, under 40 words, friendly and clear.", "Write a reply from " + names.user + " to this text from " + list[0].from + ": " + String(list[0].body || "").slice(0, 500));
          msg = (draft || "Thanks for your message. I will get back to you soon.").replace(/^["']|["']$/g, "").trim();
        }
        if (!number) number = list[0].from || "";
      }
    }
    if (!msg) return { handled: true, kind: "sms", text: "Say 'reply to " + (toName || "<name>") + " that <your message>'. " + smsPermNote(err), emotion: "gentle" };
    if (!number) return { handled: true, kind: "sms", text: "I could not find a number for " + (toName || "that contact") + ". " + smsPermNote(err) + " Save them in your contacts, then ask again.", emotion: "gentle" };
    if (typeof env.consent === "function") {
      var okTxt = await env.consent("sms_send", "Send this text?", "To: " + (toName || number) + "\n\n" + msg);
      if (!okTxt) return { handled: true, kind: "sms", text: "Okay. I did not send it. Here is the draft: " + msg, emotion: "calm" };
    }
    var res = {};
    try { res = JSON.parse(P.sendSms(number, msg) || "{}"); } catch (e) { res = { ok: false, error: String(e) }; }
    if (!res.ok) return { handled: true, kind: "sms", text: "I could not send the text. " + (res.error || "Check the SMS permission for Jarvis."), emotion: "gentle" };
    return {
      handled: true, kind: "sms",
      text: "Sent to " + (toName || number) + ": " + msg,
      emotion: "joy"
    };
  }

  // ---------------------------------------------------------------- split a job into parts
  function splitTasks(text) {
    var s = String(text || "").trim();
    if (!s) return [];
    var parts = s.split(/\s*(?:;\s*|\s+and\s+then\s+|\s+then\s+)/i).map(function (x) { return x.trim(); }).filter(function (x) { return x.length > 2; });
    if (parts.length < 2) return [s];
    var ok = parts.every(function (p) { return p.split(/\s+/).length >= 2; });
    return ok ? parts : [s];
  }

  // ---------------------------------------------------------------- main run
  async function run(text, env, depth) {
    var orig = String(text || "").trim();
    var low = orig.toLowerCase();
    if (!orig) return null;
    env = env || {};
    depth = depth || 0;

    // A job with parts ("X then Y" or "X; Y") is planned and done part by part first.
    if (depth === 0) {
      var parts = splitTasks(orig);
      if (parts.length > 1) {
        var core = coreOf(env);
        var steps = parts.map(function (p) { return p.length > 60 ? p.slice(0, 57) + "..." : p; });
        var outs = [], actions = [], save = null, url = null, copy = null, kind = null;
        for (var i = 0; i < parts.length; i++) {
          var sub = await run(parts[i], env, depth + 1);
          if (sub && sub.handled) {
            outs.push(sub.text);
            if (sub.actions) actions = actions.concat(sub.actions);
            if (sub.save) save = sub.save;
            if (sub.url) url = sub.url;
            if (sub.copy) copy = sub.copy;
            if (sub.kind) kind = sub.kind;
          } else if (core) {
            var rep = null;
            try { rep = await Promise.resolve(core.reply(parts[i], env.getJson)); } catch (e) { rep = null; }
            if (rep && rep.ai) {
              var wrote = await askAI(env, "You are Jarvis, a warm, clear and very capable assistant inside the user's phone app. Answer in simple English, short sentences.", parts[i]);
              outs.push(wrote || (rep.text || ""));
            } else if (rep) {
              outs.push(rep.text || "");
              if (rep.action) actions.push(rep.action);
            } else outs.push("I could not do this part: " + parts[i]);
          } else outs.push("I could not do this part: " + parts[i]);
        }
        return {
          handled: true, plan: steps, kind: kind || "multi", save: save, url: url, copy: copy, actions: actions,
          text: outs.filter(Boolean).join("\n\n"), emotion: "joy"
        };
      }
    }

    // Apps on the phone
    if (/\b(list|show|what)\b.*\b(apps|applications)\b.*\b(on (my|this) phone|installed|do i have)\b|^(my apps|list apps|phone apps)$/.test(low)) {
      var apps = listPhoneApps(env);
      if (apps) {
        var names = apps.map(function (a) { return a.label; });
        return { handled: true, kind: "apps", text: "You have " + apps.length + " apps on your phone: " + names.slice(0, 80).join(", ") + (names.length > 80 ? ", and more" : "") + ". Say 'open <app name>' and I will open it for you.", emotion: "joy" };
      }
    }

    // GitHub: work on any repo (list, read, edit, create). Game publish stays with the game flow.
    var ghWord = /\b(github|repos?|repositories|repo\b|commit|push to github|pull request)\b/.test(low);
    var ghRepoPath = /\b(?:work on|code on|open|read|show|fix|edit|change|update|create|write)\b/.test(low) && /\b[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\b/.test(orig);
    if ((ghWord || ghRepoPath) && !/\b(publish|upload)\b.*\b(game|my work)\b/.test(low)) {
      var ghOut = await github(orig, low, env);
      if (ghOut) return ghOut;
    }

    // Awards app advice (reads the screen when phone control is on)
    if (/\b(awards? app|rewards? app|awards?|rewards?|reward points|earn points)\b/.test(low) && /\b(help|advice|tips?|earn|more|most|maximi[sz]e|points|get|best|plan|strategy)\b/.test(low)) {
      return awardsAdvice(orig, low, env);
    }

    // Read texts and reply to texts on the phone
    if (env.phone && env.phone.readSms && /\b(read|check|show|any|see|what)\b.*\b(texts?|messages?|sms|inbox)\b/.test(low) && !/\b(send|write|draft|compose|reply|answer|respond)\b/.test(low)) {
      return readTexts(orig, low, env, env.phone);
    }
    if (env.phone && env.phone.sendSms && ((/\b(reply|respond|answer)\b.*\b(texts?|messages?|sms)\b/.test(low) && !/\b(phone|calls?)\b/.test(low)) || /^reply to\s+/i.test(low))) {
      return replyText(orig, low, env, env.phone);
    }

    if (/\b(set ?up|setup|prepare|fix)\b.*\b(my |the )?phone\b/.test(low)) return phoneSetup();

    if (/\b(plan|schedule|organi[sz]e|arrange|map out|lay out)\b.*\b(my |the )?(day|morning|tomorrow|appointments?|to-?dos?|week)\b/.test(low) && !/\bappointment (with|for|at)\b/.test(low)) {
      var dp = dayPlan(orig, env);
      if (dp) return dp;
    }

    if (/\bpodcast\b/.test(low) && !/\bapp\b/.test(low) && /\b(make|create|start|do|record|plan|prepare|write|produce|episode|script|show|record)\b/.test(low)) {
      return podcast(orig, env);
    }
    if (/\bemail\b|\be-mail\b|\bmail\b/.test(low) && /\b(write|draft|compose|send|make|prepare|reply)\b/.test(low)) {
      return email(orig, low, env);
    }
    if (/\b(send|write|draft|compose)\b.*\b(text message|sms|a text|text to|text)\b/.test(low) || /^text (to )?[a-z0-9+]/i.test(low)) {
      return sms(orig, low, env);
    }

    if (/\b(reverse[- ]?engineer|re-?engineer|remake|recreate|clone|same as|just like|like the)\b/.test(low) && /\b(app|game|website|web page|tool|tracker|calculator|timer|notes|todo|quiz)\b/.test(low)) {
      return remake(orig, env);
    }
    if (/\bcraft\b/.test(low) && !/\b(platformer|runner|shooter|open world|3d maze|play my game|play for me)\b/.test(low)) {
      return buildApp(orig, env);
    }
    var isCodeWord = /\b(app|website|web app|web page|landing page|tool|calculator|timer|stopwatch|clock|todo|notes|tracker|converter|quiz|game|script|program)\b/.test(low) && /\b(make|create|build|code|write|program|design|rebuild|craft)\b/.test(low);
    var isKnownGame = /\b(platformer|runner|shooter|open world|3d maze|play my game|play for me)\b/.test(low);
    if (isCodeWord && !isKnownGame && (/\b(test|test it|run it|in the app|on my phone|and test|debug|fix it)\b/.test(low) || /\b(app|website|web app|web page|tool|calculator|timer|stopwatch|tracker|converter|quiz)\b/.test(low))) {
      return buildApp(orig, env);
    }

    return null;
  }

  var api = { run: run, splitTasks: splitTasks, planText: planText, podcastOffline: podcastOffline, build: { podcast: podcast, email: email, sms: sms, dayPlan: dayPlan, buildApp: buildApp, remake: remake, github: github, awardsAdvice: awardsAdvice, readTexts: readTexts, replyText: replyText } };
  if (typeof window !== "undefined") window.JarvisAgent = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
