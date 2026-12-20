/* Jarvis GitHub from the phone itself: no PC link needed.
   - Reading public repos, users and files uses the free public GitHub REST API with no key.
   - Pushing files, creating repos and publishing need your own free GitHub token.
     The token is saved on this phone only and is never sent to a PC. */
(function () {
  "use strict";

  var API = "https://api.github.com";
  var NO_TOKEN = "To %WHAT% without a PC, add a free GitHub token in Settings > GitHub (GitHub > Settings > Developer settings > Personal access tokens). The token stays on this phone. Reading public repos needs no token.";

  function store(key) {
    try { if (typeof localStorage !== "undefined") return localStorage.getItem(key) || ""; } catch (e) {}
    return "";
  }
  function getToken() { return store("jarvisGhToken").trim(); }
  function getUser() { return store("jarvisGhUser").trim(); }
  function needToken(what) {
    if (getToken()) return "";
    return NO_TOKEN.replace("%WHAT%", what);
  }
  function cleanRepo(full) { return String(full || "").trim().replace(/^\/+|\/+$/g, ""); }
  function checkRepo(full) {
    if (!/^[^\/\s]+\/[^\/\s]+$/.test(full)) throw new Error("Use owner/repo, for example solo23cute/jarvis.");
    return full;
  }
  function b64ToText(b64) {
    var bin = "";
    try { bin = atob(String(b64 || "").replace(/\s/g, "")); } catch (e) { return ""; }
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    try { return new TextDecoder().decode(bytes); } catch (e) { return bin; }
  }
  function textToB64(text) {
    var bytes = new TextEncoder().encode(String(text || ""));
    var bin = "", chunk = 0x8000;
    for (var i = 0; i < bytes.length; i += chunk) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    return btoa(bin);
  }

  function req(method, path, body) {
    var headers = { "Accept": "application/vnd.github+json" };
    var tok = getToken();
    if (tok) headers["Authorization"] = "Bearer " + tok;
    var text = "";
    if (body) { headers["Content-Type"] = "application/json"; text = JSON.stringify(body); }
    var P = (typeof window !== "undefined" && window.JarvisPhone) || null;
    if (P && P.httpRequest) {
      try {
        var h2 = {};
        for (var k in headers) h2[k] = headers[k];
        h2["User-Agent"] = "JarvisMobile";
        var r = JSON.parse(P.httpRequest(method, API + path, JSON.stringify(h2), text));
        var d = null;
        try { d = JSON.parse(r.body || "null"); } catch (e) {}
        return Promise.resolve({ status: r.status || 0, data: d });
      } catch (e) { return Promise.resolve({ status: 0, data: null }); }
    }
    if (typeof fetch === "undefined") return Promise.resolve({ status: 0, data: null });
    var opts = { method: method, headers: headers };
    if (body) opts.body = text;
    return fetch(API + path, opts).then(function (res) {
      return res.text().then(function (t) {
        var d = null;
        try { d = JSON.parse(t); } catch (e) {}
        return { status: res.status, data: d };
      });
    }).catch(function () { return { status: 0, data: null }; });
  }

  function okData(r, what) {
    if (!r || r.status === 0) throw new Error("Could not reach GitHub. Check your internet connection.");
    if (r.status < 200 || r.status >= 300 || (r.data && r.data.ok === false)) {
      var msg = (r.data && r.data.message) ? r.data.message : (what + " (code " + r.status + ")");
      if (r.status === 401) msg = "GitHub did not accept the token. Check the token in Settings > GitHub or make a new one.";
      else if (r.status === 403 && /rate limit/i.test(msg)) msg = "The free GitHub limit for this hour is used up. Add a free token in Settings > GitHub, or try again later.";
      else if (r.status === 404) msg = "Not found on GitHub. Check the owner/repo name. If the repo is private, add a free token in Settings > GitHub.";
      else if (r.status === 422 && /sha/i.test(msg)) msg = "The file changed on GitHub. Open the file again, then push.";
      throw new Error(msg);
    }
    return r.data;
  }

  function defaultBranch(full) {
    return req("GET", "/repos/" + full).then(function (r) {
      var d = okData(r, "Could not find " + full + " on GitHub.");
      return d.default_branch || "main";
    });
  }

  /** Repositories: your repos with a token, or your public repos with your saved username. */
  function listRepos() {
    var tok = getToken(), user = getUser(), path;
    if (tok) path = "/user/repos?per_page=100&sort=updated&affiliation=owner,collaborator";
    else {
      if (!user) return Promise.reject(new Error("Add your GitHub username in Settings > GitHub to list your public repos without a PC. You can still type owner/repo to open any public repo."));
      path = "/users/" + encodeURIComponent(user) + "/repos?per_page=100&sort=updated";
    }
    return req("GET", path).then(function (r) {
      var data = okData(r, "Could not list your repositories.");
      return (Array.isArray(data) ? data : []).map(function (x) {
        var full = x.full_name || x.nameWithOwner || x.full || "";
        return {
          full: full, name: x.name || String(full).split("/").pop(),
          private: String(x.visibility || "").toLowerCase() === "private",
          description: x.description || "", url: "https://github.com/" + full, updated: x.updated_at || x.updatedAt || ""
        };
      });
    });
  }

  /** Files in a repo. Returns {full, branch, files: [path...]}. No PC and no token needed for public repos. */
  function listFiles(full) {
    full = cleanRepo(full);
    try { checkRepo(full); } catch (e) { return Promise.reject(e); }
    return defaultBranch(full).then(function (branch) {
      return req("GET", "/repos/" + full + "/git/trees/" + encodeURIComponent(branch) + "?recursive=1").then(function (r) {
        if (r.status === 409) return { full: full, branch: branch, files: [] };  // empty repo
        var d = okData(r, "Could not read the files.");
        var files = (d.tree || []).filter(function (x) { return x.type === "blob"; }).map(function (x) { return x.path; });
        return { full: full, branch: branch, files: files };
      });
    });
  }

  /** Read one text file from a repo. Returns {full, path, text, sha}. */
  function getFile(full, path) {
    full = cleanRepo(full);
    path = String(path || "").replace(/^\/+/, "");
    try { checkRepo(full); } catch (e) { return Promise.reject(e); }
    var urlPath = path.split("/").map(encodeURIComponent).join("/");
    return req("GET", "/repos/" + full + "/contents/" + urlPath).then(function (r) {
      var d = okData(r, "Could not read " + path + ".");
      if (Array.isArray(d)) throw new Error(path + " is a folder, not a file.");
      if (d.type && d.type !== "file") throw new Error(path + " is not a text file.");
      var text = d.content ? b64ToText(d.content) : "";
      return { full: full, path: d.path || path, sha: d.sha || "", text: text };
    });
  }

  /** Create or update a file in a repo. Needs a GitHub token saved on the phone. */
  function putFileTo(full, path, text, message) {
    full = cleanRepo(full);
    path = String(path || "").replace(/^\/+/, "");
    var missing = needToken("push files");
    if (missing) return Promise.reject(new Error(missing));
    try { checkRepo(full); } catch (e) { return Promise.reject(e); }
    var urlPath = path.split("/").map(encodeURIComponent).join("/");
    return defaultBranch(full).then(function (branch) {
      return req("GET", "/repos/" + full + "/contents/" + urlPath + "?ref=" + encodeURIComponent(branch)).then(function (r) {
        return (r.status === 200 && r.data && r.data.sha) ? r.data.sha : "";
      }).then(function (sha) {
        var body = { message: message || ("Update " + path + " with Jarvis"), content: textToB64(text), branch: branch };
        if (sha) body.sha = sha;
        return req("PUT", "/repos/" + full + "/contents/" + urlPath, body).then(function (r) {
          var d = okData(r, "Could not save " + path + ".");
          return {
            full: full, path: path,
            url: (d.commit && d.commit.html_url) ? d.commit.html_url : ("https://github.com/" + full),
            commit: (d.commit && d.commit.sha) ? d.commit.sha : ""
          };
        });
      });
    });
  }

  /** Make a new repository. Needs a GitHub token saved on the phone. */
  function createRepo(name, description, isPrivate) {
    var missing = needToken("make a new repo");
    if (missing) return Promise.reject(new Error(missing));
    return req("POST", "/user/repos", {
      name: String(name || "").trim(), description: description || "", private: !!isPrivate, auto_init: true
    }).then(function (r) {
      var d = okData(r, "Could not create the repo.");
      return { full: d.full_name, url: d.html_url || ("https://github.com/" + d.full_name) };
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
