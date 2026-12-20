/* Jarvis GitHub from the phone: list your repositories, read files, edit code and commit,
   create repos, and publish a game. Uses a free GitHub token; works in the Jarvis app and in
   a normal browser. No PC needed and nothing paid. */
(function () {
  "use strict";

  function b64(text) {
    var bytes = new TextEncoder().encode(String(text || ""));
    var bin = "", chunk = 0x8000, i;
    for (i = 0; i < bytes.length; i += chunk) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    return btoa(bin);
  }
  function unb64(text) {
    var bin = atob(String(text || "").replace(/\s+/g, ""));
    var bytes = new Uint8Array(bin.length), i;
    for (i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    if (typeof TextDecoder !== "undefined") return new TextDecoder("utf-8").decode(bytes);
    return bin;
  }

  function request(method, url, token, body) {
    var headers = {
      "Authorization": "Bearer " + token,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28"
    };
    if (body) headers["Content-Type"] = "application/json";
    var text = body ? JSON.stringify(body) : "";
    var P = (typeof window !== "undefined" && window.JarvisPhone) || null;
    if (P && P.httpRequest) {
      try {
        var r = JSON.parse(P.httpRequest(method, url, JSON.stringify(headers), text));
        var data = null;
        try { data = JSON.parse(r.body || "null"); } catch (e) {}
        return Promise.resolve({ status: r.status || 0, data: data, body: r.body || "" });
      } catch (e) { return Promise.resolve({ status: 0, data: null, body: "" }); }
    }
    if (typeof fetch === "undefined") return Promise.resolve({ status: 0, data: null, body: "" });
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
  function needToken(token) {
    token = String(token || "").trim();
    if (!token) throw new Error("Add your free GitHub token in Settings first.");
    return token;
  }
  function okOrThrow(r, what) {
    if (r.status < 200 || r.status >= 300) throw new Error(what + " " + apiMessage(r));
    return r;
  }

  /** The GitHub login name for this token. */
  function whoami(token) {
    token = needToken(token);
    return request("GET", "https://api.github.com/user", token).then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.login) throw new Error("GitHub did not accept the token. Check it in Settings. " + apiMessage(r));
      return r.data.login;
    });
  }

  /** All your repositories (newest first). Returns [{full, name, private, description, branch, url, updated}]. */
  function listRepos(token) {
    token = needToken(token);
    return request("GET", "https://api.github.com/user/repos?sort=updated&per_page=100&affiliation=owner,collaborator,organization_member", token).then(function (r) {
      okOrThrow(r, "Could not list your repositories.");
      var list = Array.isArray(r.data) ? r.data : [];
      return list.map(function (x) {
        return {
          full: x.full_name, name: x.name, private: !!x.private, description: x.description || "",
          branch: x.default_branch || "main", url: x.html_url || ("https://github.com/" + x.full_name), updated: x.updated_at || ""
        };
      });
    });
  }

  /** Info for one repo: full name "owner/name" or "name" (your own repo). */
  function getRepo(full, token) {
    token = needToken(token);
    var ref = String(full || "").trim().replace(/^https?:\/\/github\.com\//i, "").replace(/\.git$/i, "").replace(/\/+$/, "");
    function fetch(f) { return request("GET", "https://api.github.com/repos/" + f, token); }
    if (ref.indexOf("/") > 0) {
      return fetch(ref).then(function (r) {
        if (r.status === 200 && r.data) return r.data;
        throw new Error("Could not find repo " + ref + ". " + apiMessage(r));
      });
    }
    return whoami(token).then(function (login) {
      return fetch(login + "/" + ref).then(function (r) {
        if (r.status === 200 && r.data) return r.data;
        throw new Error("Could not find repo " + ref + ". " + apiMessage(r));
      });
    });
  }

  /** Files in a repo. Returns {full, branch, files: [path...]} (up to 400 files). */
  function listFiles(full, token) {
    token = needToken(token);
    return getRepo(full, token).then(function (repo) {
      var branch = repo.default_branch || "main";
      var url = "https://api.github.com/repos/" + repo.full_name + "/git/trees/" + encodeURIComponent(branch) + "?recursive=1";
      return request("GET", url, token).then(function (r) {
        okOrThrow(r, "Could not read the files.");
        var tree = (r.data && r.data.tree) || [];
        var files = [];
        for (var i = 0; i < tree.length && files.length < 400; i++) if (tree[i].type === "blob") files.push(tree[i].path);
        return { full: repo.full_name, branch: branch, files: files };
      });
    });
  }

  /** Read one text file from a repo. Returns {full, path, sha, text}. */
  function getFile(full, path, token) {
    token = needToken(token);
    var clean = String(path || "").replace(/^\/+/, "");
    return getRepo(full, token).then(function (repo) {
      var url = "https://api.github.com/repos/" + repo.full_name + "/contents/" + encodeURI(clean);
      return request("GET", url, token).then(function (r) {
        if (r.status === 404) throw new Error("File " + clean + " is not in " + repo.full_name + ".");
        okOrThrow(r, "Could not read " + clean + ".");
        if (!r.data || typeof r.data.content !== "string") throw new Error(clean + " is not a text file or is too big.");
        return { full: repo.full_name, path: r.data.path || clean, sha: r.data.sha || "", text: unb64(r.data.content) };
      });
    });
  }

  /** Create or update a file in a repo (this makes a commit). Returns {full, path, url, commit}. */
  function putFileTo(full, path, text, message, token, branch) {
    token = needToken(token);
    var clean = String(path || "").replace(/^\/+/, "");
    if (!clean) return Promise.reject(new Error("Give a file name, for example index.html."));
    return getRepo(full, token).then(function (repo) {
      var base = "https://api.github.com/repos/" + repo.full_name + "/contents/" + encodeURI(clean);
      var cur = request("GET", base + "?ref=" + encodeURIComponent(branch || repo.default_branch || "main"), token);
      return cur.then(function (c) {
        var body = { message: message || ("Update " + clean + " with Jarvis"), content: b64(text) };
        if (c.status === 200 && c.data && c.data.sha) body.sha = c.data.sha;
        if (branch) body.branch = branch;
        return request("PUT", base, token, body);
      }).then(function (r) {
        okOrThrow(r, "Could not save " + clean + ".");
        return { full: repo.full_name, path: clean, url: (r.data && r.data.content && r.data.content.html_url) || ("https://github.com/" + repo.full_name), commit: (r.data && r.data.commit && r.data.commit.sha) || "" };
      });
    });
  }

  /** Make a new repository. Returns {full, url}. */
  function createRepo(name, token, description, isPrivate) {
    token = needToken(token);
    var clean = String(name || "").trim().replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 90);
    if (!clean) return Promise.reject(new Error("Give the new repo a name, for example my-app."));
    return request("POST", "https://api.github.com/user/repos", token, {
      name: clean, description: description || "Made with Jarvis", private: !!isPrivate, auto_init: true
    }).then(function (r) {
      if (r.status !== 201 && r.status !== 422) throw new Error("Could not create the repo. " + apiMessage(r));
      return whoami(token).then(function (login) {
        return { full: login + "/" + clean, url: "https://github.com/" + login + "/" + clean };
      });
    });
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
    token = needToken(token);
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

  var api = {
    publish: publish, whoami: whoami, listRepos: listRepos, getRepo: getRepo,
    listFiles: listFiles, getFile: getFile, putFileTo: putFileTo, createRepo: createRepo
  };
  if (typeof window !== "undefined") window.JarvisGithub = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
