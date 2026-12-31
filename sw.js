// オフラインで遊べるようにファイルをキャッシュ。更新したら VERSION と index.html の #ver を上げる
const VERSION = "mk-v10-prototype-hd";
const FILES = ["./", "index.html", "manifest.webmanifest", "js/sprites.js", "js/audio.js", "js/level.js", "js/game.js",
  "icons/icon-192.png", "icons/icon-512.png", "assets/overrides.json",
  "assets/bat.png",
  "assets/bat_hang.png",
  "assets/bone.png",
  "assets/boss_skull.png",
  "assets/boss_wing.png",
  "assets/candle.png",
  "assets/fireball.png",
  "assets/gem.png",
  "assets/ghost.png",
  "assets/heart.png",
  "assets/orb.png",
  "assets/player_attack.png",
  "assets/player_attack_air.png",
  "assets/player_idle.png",
  "assets/player_jump.png",
  "assets/player_walk.png",
  "assets/skeleton.png",
  "assets/spark.png",
  "assets/t_back.png",
  "assets/t_brick.png",
  "assets/t_brick_top.png",
  "assets/t_ledge.png",
  "assets/t_pillar.png",
  "assets/t_spikes.png",
  "assets/t_window.png"];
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
