// Gemaakt door docs/maak_site.py
const CACHE = "fluisterboot-2ef1996bc8";
const VOORAF = ["bedien.html", "handleiding.html", "manifest.webmanifest", "icoon.svg"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(VOORAF)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys()
  .then(l => Promise.all(l.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  const net = fetch(r, {cache: "no-cache"}).then(a => {
    if (a.ok) { const kopie = a.clone(); caches.open(CACHE).then(c => c.put(r, kopie)); }
    return a;
  });
  const traag = new Promise(ok => setTimeout(ok, 4000)).then(() => caches.match(r));
  e.respondWith(Promise.race([net, traag]).then(a => a || net).catch(() => caches.match(r)));
});
