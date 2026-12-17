/* Data AI Studio's service worker: lets the studio install as an app and open without a connection.
   Pages, styles and scripts: network first, so a new version arrives as soon as it is published; the saved copy is used
   only when offline. The Python engine and other vendor files: saved on first use and served from the saved copy after,
   since their paths carry their version. Only this site's own files are handled; the AI service and the paper index are not. */
const CACHE = "data-ai-studio-v1", SHELL = ["./", "index.html", "manifest.webmanifest", "img/icon.svg", "img/logo.svg", "img/logo-dark.svg", "img/logo.svg?v=7", "img/sahil-lab-logo.webp", "img/tab-icon.svg?v=7", "img/app-180.png?v=7"];
// The first page load is not controlled yet. Save its versioned scripts and
// styles now, without pulling down Python, model weights or other large assets.
self.addEventListener("install", e => {
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const page = await fetch("./", {cache:"reload"});
    if (!page.ok) throw Error("Studio unavailable");
    const html = await page.clone().text();
    const assets = Array.from(html.matchAll(/(?:src|href)="(assets\/[\w.-]+\.(?:css|js)\?v=[\da-f]+)"/g), m => m[1]);
    if (!assets.length) throw Error("Studio shell missing");
    await cache.addAll([...new Set(assets)]);
    await cache.put("./", page.clone());
    await cache.put("index.html", page);
    await Promise.all(SHELL.slice(2).map(u=>cache.add(u).catch(()=>null)));
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("data-ai-studio-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || u.origin !== location.origin || !u.pathname.startsWith(new URL("./", location).pathname) || r.headers.has("range")) return;
  if (/\/(vendor|fonts)\//.test(u.pathname)) {
    e.respondWith(caches.match(r).then(hit => hit || fetch(r).then(res => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(r, copy)); } return res; })));
    return;
  }
  e.respondWith(fetch(r).then(res => { if (res.ok && res.type === "basic") { const copy = res.clone(); caches.open(CACHE).then(c => c.put(r, copy)); } return res; })
    .catch(() => caches.match(r, { ignoreSearch: r.mode === "navigate" }).then(hit => hit || (r.mode === "navigate" ? caches.match("./") : Response.error()))));
});
