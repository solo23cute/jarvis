/* Jarvis free online AI: asks several free, keyless AI services and falls back cleanly.
   - It tries a list of free services (no key, no account). If one is busy or rate limited,
     it moves to the next one and remembers when that service is free again.
   - Short waits (a few seconds) are waited out and retried.
   - Answers are cached for 10 minutes, so the same question does not use the limit again.
   - When no service can answer, it says why and how long to wait, so the app can fall back
     to the built-in phone brain. */
(function () {
  "use strict";

  // Free, keyless, OpenAI-compatible text services. "free-ai" is the free model of the first group.
  var PROVIDERS = [
    { id: "freeai-1", url: "https://api.apiaifree.com/v1/chat/completions", model: "free-ai", timeout: 20000 },
    { id: "freeai-2", url: "https://api.freeapikeyllm.com/v1/chat/completions", model: "free-ai", timeout: 20000 },
    { id: "kilo", url: "https://ai-gateway.kilo.ai/api/v1/chat/completions", model: "recursive/flint-v1.1:free", timeout: 45000 },
    { id: "freeai-3", url: "https://api.apillmfree.com/v1/chat/completions", model: "free-ai", timeout: 20000 },
    { id: "freeai-4", url: "https://api.keyapiaifree.com/v1/chat/completions", model: "free-ai", timeout: 20000 },
    { id: "freeai-5", url: "https://api.freeapillm.com/v1/chat/completions", model: "free-ai", timeout: 20000 },
    { id: "pollinations", url: "https://text.pollinations.ai/openai", model: "", timeout: 45000 }
  ];
  var COOLDOWN_KEY = "jarvisAiCooldown";
  var CACHE_KEY = "jarvisAiCache";
  var CACHE_TTL_MS = 10 * 60 * 1000;
  var CACHE_MAX = 24;
  var SHORT_WAIT_S = 4;   // waits up to this many seconds are waited out and retried
  var mem = {};

  function storeGet(key) {
    try { if (typeof localStorage !== "undefined") return localStorage.getItem(key); } catch (e) {}
    return key in mem ? mem[key] : null;
  }
  function storeSet(key, value) {
    try { if (typeof localStorage !== "undefined") { localStorage.setItem(key, value); return; } } catch (e) {}
    mem[key] = value;
  }
  function loadCooldowns() {
    try { var v = JSON.parse(storeGet(COOLDOWN_KEY) || "{}"); return v && typeof v === "object" ? v : {}; } catch (e) { return {}; }
  }
  function saveCooldowns(c) { try { storeSet(COOLDOWN_KEY, JSON.stringify(c)); } catch (e) {} }
  function loadCache() {
    try { var v = JSON.parse(storeGet(CACHE_KEY) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; }
  }
  function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }
  function hashText(s) {
    var h = 5381, i;
    for (i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0;
    return h.toString(36);
  }
  function cacheGet(key) {
    var now = Date.now(), list = loadCache(), i;
    for (i = list.length - 1; i >= 0; i--) {
      if (list[i].k === key) return now - list[i].at < CACHE_TTL_MS ? list[i].t : null;
    }
    return null;
  }
  function cacheSet(key, text) {
    var list = loadCache().filter(function (x) { return x.k !== key; });
    list.push({ k: key, t: text, at: Date.now() });
    if (list.length > CACHE_MAX) list = list.slice(-CACHE_MAX);
    try { storeSet(CACHE_KEY, JSON.stringify(list)); } catch (e) {}
  }

  function parseRetryAfter(value) {
    if (value === null || value === undefined || value === "") return 0;
    var s = String(value).trim();
    if (/^\d+(\.\d+)?$/.test(s)) return Math.ceil(Number(s));
    var d = Date.parse(s);
    if (!isNaN(d)) return Math.max(1, Math.ceil((d - Date.now()) / 1000));
    return 0;
  }
  function bodyRetrySeconds(body) {
    var b = String(body || "");
    var m = b.match(/retry[- ]after[^0-9]{0,14}(\d+)/i) || b.match(/retry (?:in|after)\s+(\d+)\s*s/i) ||
      b.match(/"retry_after"\s*:\s*"?(\d+)/i);
    return m ? Number(m[1]) : 0;
  }
  function isDailyLimit(body) {
    return /per day|a day|daily|resets? at|00:00 utc/i.test(String(body || ""));
  }

  function postOnce(provider, messages) {
    var body = provider.model
      ? { model: provider.model, messages: messages, temperature: 0.4 }
      : { messages: messages };
    var text = JSON.stringify(body);
    var P = (typeof window !== "undefined" && window.JarvisPhone) || null;
    if (P && (P.httpFetch || P.httpRequest)) {
      var raw = null;
      try {
        raw = P.httpFetch
          ? P.httpFetch("POST", provider.url, '{"Content-Type":"application/json"}', text, provider.timeout)
          : P.httpRequest("POST", provider.url, '{"Content-Type":"application/json"}', text);
      } catch (e) { raw = null; }
      var r = null;
      try { r = JSON.parse(raw || "null"); } catch (e) { r = null; }
      if (!r) return Promise.resolve({ status: 0, body: "", retryAfter: 0, remaining: null });
      return Promise.resolve({
        status: Number(r.status) || 0,
        body: r.body || "",
        retryAfter: parseRetryAfter(r.retryAfter),
        remaining: (r.remaining === undefined || r.remaining === null || r.remaining === "") ? null : Number(r.remaining)
      });
    }
    if (typeof fetch === "undefined") return Promise.resolve({ status: 0, body: "", retryAfter: 0, remaining: null });
    var ctl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { try { ctl.abort(); } catch (e) {} }, provider.timeout) : null;
    return fetch(provider.url, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: text, signal: ctl ? ctl.signal : undefined
    }).then(function (res) {
      return res.text().then(function (t) {
        var remaining = res.headers.get("X-RateLimit-Remaining-Requests");
        return {
          status: res.status, body: t,
          retryAfter: parseRetryAfter(res.headers.get("Retry-After")),
          remaining: remaining === null ? null : Number(remaining)
        };
      });
    }).catch(function () {
      return { status: 0, body: "", retryAfter: 0, remaining: null };
    }).then(function (r) { if (timer) clearTimeout(timer); return r; });
  }

  function replyText(r, provider) {
    if (!r || r.status < 200 || r.status >= 300) return "";
    var body = String(r.body || "");
    if (!body) return "";
    try {
      var j = JSON.parse(body);
      var c = j && j.choices && j.choices[0];
      var content = c && ((c.message && c.message.content) || c.text);
      if (typeof content === "string" && content.trim()) return content.trim();
      return "";
    } catch (e) {
      // Pollinations can answer a plain GET-style POST with plain text.
      if (provider && provider.id === "pollinations" && !/^<!doctype|<html/i.test(body)) return body.trim();
      return "";
    }
  }

  var lastProvider = "";

  /**
   * Ask the free online AI. messages is an OpenAI-style list [{role, content}].
   * Resolves to {text, provider} or {error: "offline" | "limit" | "error", retryIn: seconds}.
   */
  function ask(messages) {
    var list = Array.isArray(messages) ? messages : [];
    var lastUser = "";
    for (var i = list.length - 1; i >= 0; i--) { if (list[i] && list[i].role === "user") { lastUser = String(list[i].content || ""); break; } }
    var key = hashText(lastUser);
    var hit = cacheGet(key);
    if (hit) return Promise.resolve({ text: hit, provider: "cache" });
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      return Promise.resolve({ error: "offline", retryIn: 0 });
    }
    var cool = loadCooldowns();
    var now = Date.now();
    var usable = PROVIDERS.filter(function (p) { return !(cool[p.id] && cool[p.id] > now); });
    if (!usable.length) {
      var ends = PROVIDERS.map(function (p) { return cool[p.id] || 0; }).filter(function (t) { return t > now; });
      var soonest = ends.length ? Math.min.apply(null, ends) : now + 60000;
      return Promise.resolve({ error: "limit", retryIn: Math.max(1, Math.ceil((soonest - now) / 1000)) });
    }
    var earliestEnd = 0, lastError = "offline", sawLimit = false, netFails = 0;

    function next(idx) {
      if (idx >= usable.length) {
        var retryIn = earliestEnd ? Math.max(1, Math.ceil((earliestEnd - Date.now()) / 1000)) : 0;
        return Promise.resolve({ error: lastError, retryIn: retryIn });
      }
      var p = usable[idx];
      return postOnce(p, list).then(function (r) {
        var text = replyText(r, p);
        if (text) {
          lastProvider = p.id;
          cacheSet(key, text);
          return { text: text, provider: p.id };
        }
        if (r.status === 0) {
          lastError = "offline";
          netFails++;
          if (netFails >= 2) return { error: "offline", retryIn: 0 };
          return next(idx + 1);
        }
        if (r.status === 429 || r.status === 402 || r.status === 503) {
          sawLimit = true;
          lastError = "limit";
          var wait = r.retryAfter || bodyRetrySeconds(r.body);
          var retry = function (seconds) {
            cool[p.id] = Date.now() + Math.max(1, seconds) * 1000;
            saveCooldowns(cool);
            earliestEnd = earliestEnd ? Math.min(earliestEnd, cool[p.id]) : cool[p.id];
            return next(idx + 1);
          };
          if (wait > 0 && wait <= SHORT_WAIT_S) {
            return sleep(wait * 1000 + 400).then(function () { return postOnce(p, list); }).then(function (r2) {
              var text2 = replyText(r2, p);
              if (text2) { lastProvider = p.id; cacheSet(key, text2); return { text: text2, provider: p.id }; }
              var w2 = r2.retryAfter || bodyRetrySeconds(r2.body) || wait;
              return retry(w2);
            });
          }
          var cd = wait || (isDailyLimit(r.body) ? 3600 : 30);
          return retry(cd);
        }
        // Other errors (bad model, server problem): try the next free service.
        lastError = sawLimit ? "limit" : "error";
        return next(idx + 1);
      });
    }
    return next(0);
  }

  var api = { ask: ask, PROVIDERS: PROVIDERS, _parseRetryAfter: parseRetryAfter };
  if (typeof window !== "undefined") window.JarvisAI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
