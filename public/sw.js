/* SteadyOn service worker — cache shell for offline resilience */
const CACHE = "steadyon-v7";
const ASSETS = [
  "/",
  "/styles.css",
  "/manifest.json",
  "/assets/icon.svg",
  "/js/main.js",
  "/js/store.js",
  "/js/api.js",
  "/js/config.js",
  "/js/autocomplete.js",
  "/js/footer.js",
  "/js/welcome.js",
  "/js/router.js",
  "/js/dom.js",
  "/js/voice.js",
  "/js/charts.js",
  "/js/intent.js",
  "/js/guardian.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))),
    ),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.pathname.startsWith("/api/")) return;
  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request).catch(() => caches.match("/"))),
  );
});
