// Service worker de PoblaPro EC: permite instalarla como app y guarda una copia
// de los archivos propios (código y bases del INEC) para que abra más rápido.
// Primero intenta la red (así siempre recibe la versión nueva); si no hay, usa la copia.
const CACHE = "poblapro-v1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith((async () => {
    try {
      const res = await fetch(req);
      if (res.ok) (await caches.open(CACHE)).put(req, res.clone());
      return res;
    } catch (err) {
      const copia = await caches.match(req);
      if (copia) return copia;
      throw err;
    }
  })());
});
