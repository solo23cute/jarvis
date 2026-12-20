/* Jarvis GitHub from the phone: publish a game to GitHub with a free GitHub token.
   Works inside the Jarvis app (phone bridge) and in a normal browser. No PC needed. */
(function () {
  "use strict";

  function b64(text) {
    var bytes = new TextEncoder().encode(String(text || ""));
    var bin = "", chunk = 0x8000, i;
    for (i = 0; i < bytes.length; i += chunk) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    return btoa(bin);
  }

  function request(method, url, token, body) {
    var headers = {
      "Authorization": "Bearer " + token,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28"
    };
    if (body) headers["Content-Type"] = "application/json";
    var text = body ? JSON.stringify(body) : "";
    var P = window.JarvisPhone || null;
    if (P && P.httpRequest) {
      try {
        var r = JSON.parse(P.httpRequest(method, url, JSON.stringify(headers), text));
        var data = null;
        try { data = JSON.parse(r.body || "null"); } catch (e) {}
        return Promise.resolve({ status: r.status || 0, data: data, body: r.body || "" });
      } catch (e) { return Promise.resolve({ status: 0, data: null, body: "" }); }
    }
    return fetch(url, { method: method, headers: headers, body: body ? text : undefined }).then(function (res) {
      return res.text().then(function (t) {
        var data = null;
        try { data = JSON.parse(t); } catch (e) {}
        return { status: res.status, data: data, body: t };
      });
    }).catch(function () { return { status: 0, data: null, body: "" }; });
  }

  function apiMessage(r) {
    if (r && r.data && r.data.message) return r.data.message;
    return "GitHub answered with code " + (r ? r.status : 0) + ".";
  }

  function putFile(login, repo, path, text, token, message) {
    var base = "https://api.github.com/repos/" + login + "/" + repo + "/contents/" + path;
    return request("GET", base, token).then(function (cur) {
      var body = { message: message, content: b64(text) };
      if (cur.status === 200 && cur.data && cur.data.sha) body.sha = cur.data.sha;
      return request("PUT", base, token, body);
    }).then(function (r) {
      if (r.status !== 200 && r.status !== 201) throw new Error("Could not upload " + path + ". " + apiMessage(r));
      return r;
    });
  }

  /** Publish a game (name, title, html) to a new or existing GitHub repo. Returns the repo web address. */
  function publish(game, token) {
    token = String(token || "").trim();
    if (!token) return Promise.reject(new Error("Add your free GitHub token in Settings first."));
    var login = "", repo = "", desc = game.title + ", a phone game made with Jarvis";
    return request("GET", "https://api.github.com/user", token).then(function (me) {
      if (me.status !== 200 || !me.data || !me.data.login) {
        throw new Error("GitHub did not accept the token. Check it in Settings. " + apiMessage(me));
      }
      login = me.data.login;
      repo = ("jarvis-" + game.name).replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 90) || "jarvis-game";
      return request("GET", "https://api.github.com/repos/" + login + "/" + repo, token);
    }).then(function (r) {
      if (r.status === 404) {
        return request("POST", "https://api.github.com/user/repos", token, {
          name: repo, description: desc, private: false, auto_init: true
        }).then(function (made) {
          if (made.status !== 201 && made.status !== 422) throw new Error("Could not create the repo. " + apiMessage(made));
        });
      }
      if (r.status !== 200) throw new Error("Could not check the repo. " + apiMessage(r));
    }).then(function () {
      return putFile(login, repo, "index.html", game.html, token, "Add " + game.title);
    }).then(function () {
      var readme = "# " + game.title + "\n\n" + desc + ".\n\nMade on a phone with [Jarvis](https://github.com/solo23cute/jarvis).\n\n" +
        "## Play\n\nOpen `index.html` in any browser, or use it on a phone with touch controls.\n";
      return putFile(login, repo, "README.md", readme, token, "Add README");
    }).then(function () {
      return "https://github.com/" + login + "/" + repo;
    });
  }

  var api = { publish: publish };
  if (typeof window !== "undefined") window.JarvisGithub = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
