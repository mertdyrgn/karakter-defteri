// Karakter Defteri — çevrimdışı açılış için önbellek.
// Sayfa önce ağdan alınır (güncellemeler hemen gelir), ağ yoksa önbellekten açılır.
// Supabase (hesap/parti) istekleri önbelleğe alınmaz.
const V = 'kd-v2';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/apple-touch-icon.png', './icons/favicon-32.png'];
const CDN = ['cdn.jsdelivr.net', 'fonts.googleapis.com', 'fonts.gstatic.com'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin === location.origin) {
    if (r.mode === 'navigate' || u.pathname.endsWith('.html') || u.pathname.endsWith('/')) {
      e.respondWith(fetch(r).then(res => { const cp = res.clone(); caches.open(V).then(c => c.put('./index.html', cp)); return res; })
        .catch(() => caches.match('./index.html')));
      return;
    }
    if (u.pathname.endsWith('.json')) {
      e.respondWith(caches.open(V).then(c => c.match(r).then(m => { const net = fetch(r).then(res => { if (res.ok) c.put(r, res.clone()); return res; }).catch(() => m); return m || net; })));
      return;
    }
    e.respondWith(caches.match(r).then(m => m || fetch(r).then(res => { if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(r, cp)); } return res; })));
    return;
  }
  if (CDN.includes(u.hostname)) {
    e.respondWith(caches.open(V).then(c => c.match(r).then(m => {
      const net = fetch(r).then(res => { if (res.ok || res.type === 'opaque') c.put(r, res.clone()); return res; }).catch(() => m);
      return m || net;
    })));
  }
});

// Bildirimler (Web Push): sunucu { t: başlık, b: metin, tag, u: açılacak adres } gönderir.
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { b: e.data ? e.data.text() : '' }; }
  const title = String(d.t || 'Karakter Defteri').slice(0, 80);
  e.waitUntil(self.registration.showNotification(title, {
    body: String(d.b || '').slice(0, 200),
    tag: d.tag || undefined,
    renotify: !!d.tag,
    icon: './icons/icon-192.png',
    badge: './icons/favicon-32.png',
    data: { u: d.u || './' },
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.u) || './', self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(ls => {
    for (const c of ls) if (c.url.startsWith(self.registration.scope) && 'focus' in c) { c.postMessage({ kd: 'open', u: url }); return c.focus(); }
    return self.clients.openWindow(url);
  }));
});
