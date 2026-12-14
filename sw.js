// Service worker de PoblaPro EC: permite instalarla como app y guarda en el dispositivo
// tanto los archivos propios (código y bases del INEC) como Python y sus librerías,
// para que después de la primera visita no se vuelvan a descargar.
//
// - Archivos propios: primero la red (así siempre llega la versión nueva); sin red, la copia.
// - Python y librerías (cdn.jsdelivr.net, files.pythonhosted.org): sus direcciones llevan la
//   versión y nunca cambian, así que se usa la copia guardada y solo se descarga si falta.
// - Índice de PyPI (pypi.org): primero la red; sin red, la copia.
const APP = "poblapro-app-v2";
const LIBS = "poblapro-libs-v1"; // solo cambiarlo si se quiere forzar a bajar todo de nuevo
const INMUTABLES = ["cdn.jsdelivr.net", "files.pythonhosted.org"];
const INDICES = ["pypi.org"];

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== APP && k !== LIBS) await caches.delete(k);
    await self.clients.claim();
  })());
});

const guardable = (res) => res && res.ok && (res.type === "basic" || res.type === "cors");

async function primeroRed(req, cache) {
  try {
    const res = await fetch(req);
    if (guardable(res)) (await caches.open(cache)).put(req, res.clone());
    return res;
  } catch (err) {
    const copia = await caches.match(req, { cacheName: cache });
    if (copia) return copia;
    throw err;
  }
}

async function primeroCopia(req) {
  const c = await caches.open(LIBS);
  const copia = await c.match(req);
  if (copia) return copia;
  const res = await fetch(req);
  if (guardable(res)) c.put(req, res.clone());
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) e.respondWith(primeroRed(req, APP));
  else if (INMUTABLES.includes(url.hostname)) e.respondWith(primeroCopia(req));
  else if (INDICES.includes(url.hostname)) e.respondWith(primeroRed(req, LIBS));
});
