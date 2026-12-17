// sw.js push/notificationclick işleyicilerini sahte bir service worker ortamında dener (node tests/sw_push_test.js)
const fs = require('fs'), path = require('path'), vm = require('vm');
const H = {}, shown = [], focused = [];
const self = {
  addEventListener: (k, f) => { H[k] = f; },
  registration: { scope: 'https://x.test/kd/', showNotification: (t, o) => { shown.push([t, o]); return Promise.resolve(); } },
  clients: { claim: () => Promise.resolve(), matchAll: () => Promise.resolve([{ url: 'https://x.test/kd/', focus() { focused.push(1); return Promise.resolve(); }, postMessage() {} }]), openWindow: () => Promise.resolve() },
  skipWaiting: () => Promise.resolve(),
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'sw.js'), 'utf8'), { self, caches: {}, fetch: () => {}, location: { origin: 'https://x.test' }, URL, console });
(async () => {
  const w = [];
  H.push({ data: { json: () => ({ t: 'DM zar istiyor', b: 'Perception', tag: 'roll', u: './#party' }), text: () => '' }, waitUntil: p => w.push(p) });
  await Promise.all(w);
  const ok1 = shown.length === 1 && shown[0][0] === 'DM zar istiyor' && shown[0][1].body === 'Perception' && shown[0][1].data.u === './#party';
  const w2 = [];
  H.notificationclick({ notification: { close() {}, data: { u: './#party' } }, waitUntil: p => w2.push(p) });
  await Promise.all(w2);
  const ok2 = focused.length === 1;
  const w3 = [];
  H.push({ data: null, waitUntil: p => w3.push(p) });
  await Promise.all(w3);
  const ok3 = shown.length === 2 && shown[1][0] === 'Karakter Defteri';
  console.log(JSON.stringify({ ok1, ok2, ok3 }));
})();
