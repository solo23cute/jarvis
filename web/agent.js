/* Jarvis planner: the part of Jarvis that plans and finishes multi-step jobs on the phone.
   It is not a separate AI. It is a small local planner, inspired by the way Claude and
   ChatGPT break a job into clear steps, and it uses Jarvis's own brain, the free online
   writing brain and the phone's own apps to finish the job. Free, no keys, no accounts. */
(function () {
  "use strict";

  var SYS_WRITE = "You are Jarvis, a warm, clear and very capable assistant inside the user's phone app. Follow the output format exactly. Plain text only, no markdown fences, no extra talk.";
  var SYS_CODE = "You are Jarvis, a warm senior software engineer inside the user's phone app. Write one complete, working single-file HTML app or game with touch and keyboard controls, CSS and JavaScript inside the same file. No placeholders. Reply with only the code in one ```html code block.";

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

  // ---------------------------------------------------------------- build an app or game and test it in the app
  async function buildApp(orig, env) {
    var steps = ["Decide what the app should do and how it should look", "Write one complete HTML file with the code", "Save it in Code studio on your phone", "Run it in the app so we can test it now"];
    var out = await askAI(env, SYS_CODE, orig + "\n\nMake it complete, touch friendly, and work offline in one file. Put a short name in the <title> tag.");
    var code = extractCode(out);
    if (!code) {
      return {
        handled: true, plan: steps, kind: "code",
        text: "I need internet to write a new app, and I cannot reach the free brain now. You can still write the code in Code studio on your phone, or try again when you are online.",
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

  // ---------------------------------------------------------------- phone set-up guide
  function phoneSetup() {
    var steps = ["Show where phone control and installs are turned on", "Check battery and settings shortcuts", "List what Jarvis can do on the phone"];
    return {
      handled: true, plan: steps, kind: "phone",
      text: "Let us set up your phone. In the Phone panel: tap 'Allow installs' to let me install APKs I build, and tap 'Enable phone control' once, then turn on Jarvis phone control in Android Settings > Accessibility. After that I can tap, swipe, type, open apps and take screenshots for you. I can also open Bluetooth, Wi-Fi, sound and battery settings for you.",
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

    var isCodeWord = /\b(app|website|web app|web page|landing page|tool|calculator|timer|stopwatch|clock|todo|notes|tracker|converter|quiz|game)\b/.test(low) && /\b(make|create|build|code|write|program|design|rebuild)\b/.test(low);
    var isKnownGame = /\b(platformer|runner|shooter|open world|3d maze|play my game|play for me)\b/.test(low);
    if (isCodeWord && !isKnownGame && (/\b(test|test it|run it|in the app|on my phone|and test|debug|fix it)\b/.test(low) || /\b(app|website|web app|web page|tool|calculator|timer|stopwatch|tracker|converter|quiz)\b/.test(low))) {
      return buildApp(orig, env);
    }

    return null;
  }

  var api = { run: run, splitTasks: splitTasks, planText: planText, podcastOffline: podcastOffline, build: { podcast: podcast, email: email, sms: sms, dayPlan: dayPlan, buildApp: buildApp } };
  if (typeof window !== "undefined") window.JarvisAgent = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
