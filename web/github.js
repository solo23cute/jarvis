/* Jarvis GitHub from the phone: list your repositories, read files, edit code and commit,
   create repos, and publish a game. No key or token is used in the app: every call goes to
   your linked PC, which uses the free git and GitHub CLI tools you already have. */
(function () {
  "use strict";

  var NO_PC = "Connect your PC link in Settings first. GitHub work uses the free git tools on your PC, so no key or token is needed.";

  function call(method, path, body) {
    var raw = "";
    try { if (typeof localStorage !== "undefined") raw = (localStorage.getItem("jarvisPcUrl") || "").trim(); } catch (e) {}
    if (!raw) return Promise.reject(new Error(NO_PC));
    var base = "", token = "";
    try {
      var u = new URL(raw);
      base = u.origin;
      token = localStorage.getItem("jarvisToken") || u.searchParams.get("token") || "";
    } catch (e) { return Promise.reject(new Error(NO_PC)); }
    var headers = { "Content-Type": "application/json", "X-Jarvis-Token": token };
    var text = body ? JSON.stringify(body) : "";
    var P = (typeof window !== "undefined" && window.JarvisPhone) || null;
    if (P && P.httpRequest) {
      try {
        var r = JSON.parse(P.httpRequest(method, base + path, JSON.stringify(headers), text));
        var d = null;
        try { d = JSON.parse(r.body || "null"); } catch (e) {}
        return Promise.resolve({ status: r.status || 0, data: d });
      } catch (e) { return Promise.resolve({ status: 0, data: null }); }
    }
    if (typeof fetch === "undefined") return Promise.resolve({ status: 0, data: null });
    return fetch(base + path, { method: method, headers: headers, body: body ? text : undefined }).then(function (res) {
      return res.text().then(function (t) {
        var d = null;
        try { d = JSON.parse(t); } catch (e) {}
        return { status: res.status, data: d };
      });
    }).catch(function () { return { status: 0, data: null }; });
  }

  function okData(r, what) {
    if (!r || r.status === 0) throw new Error("Could not reach your PC. Check the PC link in Settings and that the PC is on the same Wi-Fi.");
    if (r.status < 200 || r.status >= 300 || !r.data || r.data.ok === false) {
      throw new Error((r.data && r.data.error) || (what + " (code " + r.status + ")"));
    }
    return r.data;
  }

  /** All your repositories (newest first). Returns [{full, name, private, description, url, updated}]. */
  function listRepos() {
    return call("GET", "/api/github/repos", null).then(function (r) {
      var data = okData(r, "Could not list your repositories.");
      return (data.repos || []).map(function (x) {
        var full = x.nameWithOwner || x.full || "";
        return {
          full: full, name: x.name || String(full).split("/").pop(), private: String(x.visibility || "").toLowerCase() === "private",
          description: x.description || "", url: "https://github.com/" + full, updated: x.updatedAt || ""
        };
      });
    });
  }

  /** Files in a repo. Returns {full, branch, files: [path...]}. The PC clones the repo the first time. */
  function listFiles(full) {
    return call("GET", "/api/github/files?repo=" + encodeURIComponent(String(full || "").trim()), null).then(function (r) {
      var d = okData(r, "Could not read the files.");
      return { full: d.full || full, branch: d.branch || "main", files: d.files || [] };
    });
  }

  /** Read one text file from a repo. Returns {full, path, text}. */
  function getFile(full, path) {
    return call("GET", "/api/github/read?repo=" + encodeURIComponent(String(full || "").trim()) + "&path=" + encodeURIComponent(String(path || "").replace(/^\/+/, "")), null).then(function (r) {
      var d = okData(r, "Could not read " + path + ".");
      return { full: d.full || full, path: d.path || path, sha: "", text: d.text || "" };
    });
  }

  /** Create or update a file in a repo (commit and push from the PC). Returns {full, path, url}. */
  function putFileTo(full, path, text, message) {
    return call("POST", "/api/github/write", { repo: String(full || "").trim(), path: String(path || "").replace(/^\/+/, ""), text: String(text || ""), message: message || ("Update " + path + " with Jarvis") }).then(function (r) {
      var d = okData(r, "Could not save " + path + ".");
      return { full: d.full || full, path: d.path || path, url: d.url || ("https://github.com/" + (d.full || full)), commit: "" };
    });
  }

  /** Make a new repository. Returns {full, url}. */
  function createRepo(name, description, isPrivate) {
    return call("POST", "/api/github/create", { name: String(name || "").trim(), private: !!isPrivate }).then(function (r) {
      var d = okData(r, "Could not create the repo.");
      return { full: d.full, url: d.url || ("https://github.com/" + d.full) };
    });
  }

  /** Publish a game (name, title, html) to a GitHub repo. Returns the repo web address. */
  function publish(game) {
    var repoName = ("jarvis-" + (game.name || "game")).replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80) || "jarvis-game";
    var desc = (game.title || "A phone game") + ", made with Jarvis";
    return createRepo(repoName, desc, false).then(function (made) {
      return putFileTo(made.full, "index.html", game.html, "Add " + (game.title || "game")).then(function () {
        var readme = "# " + (game.title || "Jarvis game") + "\n\n" + desc + ".\n\nMade on a phone with [Jarvis](https://github.com/solo23cute/jarvis).\n\n" +
          "## Play\n\nOpen `index.html` in any browser, or use it on a phone with touch controls.\n";
        return putFileTo(made.full, "README.md", readme, "Add README");
      }).then(function () { return made.url; });
    });
  }

  var api = { publish: publish, listRepos: listRepos, listFiles: listFiles, getFile: getFile, putFileTo: putFileTo, createRepo: createRepo };
  if (typeof window !== "undefined") window.JarvisGithub = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
