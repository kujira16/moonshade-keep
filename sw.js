// オフラインで遊べるようにファイルをキャッシュ。更新したら VERSION と index.html の #ver を上げる
const VERSION = "mk-v9-no-zoom";
const FILES = ["./", "index.html", "manifest.webmanifest", "js/sprites.js", "js/audio.js", "js/level.js", "js/game.js",
  "icons/icon-192.png", "icons/icon-512.png", "assets/overrides.json"];
// GitHub Pages は10分間キャッシュを許すので、必ずサーバーに新しい版があるか確かめる
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: "reload" })))));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    const old = (await caches.keys()).filter((k) => k.startsWith("mk-") && k !== VERSION);
    await Promise.all(old.map((k) => caches.delete(k)));
    await self.clients.claim();
    // 前の版から更新したときは、開いているページを新しい版で開き直す。
    // 開き直しはこの activate の完了を待つので、ここでは完了を待たない
    if (old.length) for (const c of await self.clients.matchAll({ type: "window" })) c.navigate(c.url).catch(() => {});
  })());
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  // ネット優先・失敗したらキャッシュ
  e.respondWith(fetch(e.request, { cache: "no-cache" }).then((r) => {
    if (r.ok) { const copy = r.clone(); caches.open(VERSION).then((c) => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request)));
});
