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
  };
})();
