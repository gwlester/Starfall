// Session token handling shared by the pages (no cookies: many people block them).
// The token is sent as "Authorization: Bearer <token>". It is kept in localStorage when the browser allows it;
// when site storage is blocked too, it travels between our pages in the URL fragment (#auth=...), which browsers
// never send to the server.
"use strict";
const SF = (() => {
  const KEY = "sfToken";
  let mem = null, storageOk = true;
  const store = (() => { try { const k = "__sf"; localStorage.setItem(k, k); localStorage.removeItem(k); return localStorage; } catch { storageOk = false; return null; } })();
  const fromHash = () => { const m = /(?:^#|&)auth=([A-Za-z0-9_-]+)/.exec(location.hash); return m ? m[1] : null; };
  const h = fromHash();
  if (h) {
    mem = h;
    if (store) store.setItem(KEY, h);
    const rest = location.hash.slice(1).split("&").filter(p => p && !p.startsWith("auth=")).join("&");
    history.replaceState(null, "", location.pathname + location.search + (rest ? "#" + rest : ""));      // out of the address bar
  }
  const get = () => mem || (store && store.getItem(KEY)) || null;
  const set = t => { mem = t; if (store) { if (t) store.setItem(KEY, t); else store.removeItem(KEY); } };
  const pref = (k, v) => { if (!store) return v === undefined ? null : undefined; if (v === undefined) return store.getItem(k); if (v === null) store.removeItem(k); else store.setItem(k, v); };
  return {
    token: get, setToken: set, storageOk: () => storageOk, pref,
    headers(dev) {
      const hd = { "Content-Type": "application/json" };
      const t = get(); if (t) hd.Authorization = "Bearer " + t;
      if (dev) hd["X-Dev-User"] = dev;
      return hd;
    },
    // a link to another of our pages that keeps the session when storage is blocked
    link(url) { const t = get(); if (storageOk || !t) return url; return url + (url.includes("#") ? "&" : "#") + "auth=" + t; },
    go(url) { location.href = this.link(url); },
    // Admin announcements (R28-2): a banner at the top of every page until dismissed. Returns /api/notices.
    // `slot` (optional): the element to show them in; by default a strip at the top of the page.
    async banner(dev, slot) {
      let r;
      try {
        const hd = this.headers(dev); hd["X-Background"] = "1";                 // looking does not keep a session alive
        r = await (await fetch("/api/notices", { headers: hd })).json();
      } catch { return null; }
      if (!r || !r.system) return r;
      let box = slot || document.getElementById("sfBanner");
      if (!box) {
        box = document.createElement("div"); box.id = "sfBanner";
        box.style.cssText = "position:relative;z-index:50;font:14px system-ui,sans-serif";
        document.body.prepend(box);
      }
      box.replaceChildren();
      for (const n of r.system) {
        const d = document.createElement("div");
        d.style.cssText = "display:flex;gap:10px;align-items:center;background:#3a2c08;color:#ffe3a0;border-bottom:1px solid #6b5212;padding:6px 12px";
        const t = document.createElement("span"); t.style.flex = "1"; t.textContent = "📣 " + n.text;
        const b = document.createElement("button"); b.textContent = "Dismiss";
        b.style.cssText = "background:#5a4510;color:#ffe3a0;border:1px solid #8a6a1a;border-radius:6px;padding:2px 8px;font:inherit";
        b.onclick = async () => { d.remove(); await fetch("/api/notices/dismiss", { method: "POST", headers: this.headers(dev), body: JSON.stringify({ system_id: n.id }) }); };
        d.append(t, b); box.append(d);
      }
      return r;
    },
  };
})();
