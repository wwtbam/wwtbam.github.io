// Offline-first shell, fresh questions.
// The app shell is cached on install, so the game opens instantly and works
// with no signal. Every request still goes to the network first when it can,
// with a short timeout; the cached copy is used when the network is slow or gone.
const CACHE = "wwtbam-v3";
const SHELL = ["./", "index.html", "app.js", "questions.js", "icon.svg", "app-icon.svg", "manifest.webmanifest"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
    if (self.registration.navigationPreload) await self.registration.navigationPreload.enable();
    await self.clients.claim();
  })());
});

function timeout(ms) { return new Promise((_, no) => setTimeout(() => no(new Error("slow")), ms)); }

self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET") return;
  // fonts and CDN libraries: cache first, they never change under the same URL
  if (url.origin !== location.origin) {
    if (/fonts\.(googleapis|gstatic)\.com|cdn\.jsdelivr\.net/.test(url.host))
      e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
        if (res.ok || res.type === "opaque") { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
        return res;
      })));
    return;
  }
  e.respondWith((async () => {
    const net = (async () => {
      const res = (req.mode === "navigate" && await e.preloadResponse) || await fetch(req);
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    })();
    e.waitUntil(net.catch(() => {}));
    try { return await Promise.race([net, timeout(3500)]); }
    catch (err) {
      const hit = await caches.match(req, {ignoreSearch: req.mode === "navigate"});
      return hit || net.catch(() => caches.match("./"));
    }
  })());
});
