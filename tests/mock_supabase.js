// Test için sahte Supabase istemcisi. Tüm işlemleri merkezi test sunucusuna (tests/mock_server.py,
// window.__sbq üzerinden) gönderir; kurallar orada uygulanır. Her test kullanıcısı window.__UID ile ayrılır.
(() => {
  const UID = window.__UID || 'u1';
  const gi = Storage.prototype.getItem, si = Storage.prototype.setItem, ri = Storage.prototype.removeItem;
  // Uygulamanın yerel kaydı kullanıcıya göre ayrılır (aynı tarayıcıda birden çok kişi)
  const mapKey = k => (k === 'artcomp' ? k + '_' + UID : k);
  Storage.prototype.getItem = function (k) { return gi.call(this, mapKey(k)); };
  Storage.prototype.setItem = function (k, v) { return si.call(this, mapKey(k), v); };
  Storage.prototype.removeItem = function (k) { return ri.call(this, mapKey(k)); };
  const io = indexedDB.open.bind(indexedDB);
  indexedDB.open = (n, v) => io(n + '_' + UID, v);

  const SESS = 'SBSESS_' + UID;
  let me = JSON.parse(gi.call(localStorage, SESS) || 'null');
  const setMe = u => { me = u; if (u) si.call(localStorage, SESS, JSON.stringify(u)); else ri.call(localStorage, SESS); };
  const call = p => window.__sbq(Object.assign({ me: me && me.id }, p));
  const cbs = [], chans = [];
  // Değişiklik bildirimi: sunucunun sürüm numarası değişince kanalları tetikle (gerçek zamanlıya benzer)
  let ver = -1;
  setInterval(async () => { try { const r = await window.__sbq({ op: 'version' }); if (ver >= 0 && r.v !== ver) chans.slice().forEach(f => f()); ver = r.v; } catch (e) {} }, 150);

  function q(table) {
    const f = []; let op = 'select', row = null, single = false;
    const api = {
      select() { return api; }, order() { return api; }, limit() { return api; },
      eq(k, v) { f.push([k, v]); return api; }, maybeSingle() { single = true; return api; },
      insert(r) { op = 'insert'; row = r; return api; }, update(r) { op = 'update'; row = r; return api; },
      upsert(r) { op = 'upsert'; row = r; return api; }, delete() { op = 'delete'; return api; },
      then(res, rej) { return call({ op, table, f, row, single }).then(r => res({ data: r.data === undefined ? null : r.data, error: r.error || null }), rej); }
    };
    return api;
  }
  window.supabase = {
    createClient: () => ({
      from: q,
      rpc: (fn, args) => call({ op: 'rpc', fn, args, table: '_' }).then(r => ({ data: r.data === undefined ? null : r.data, error: r.error || null })),
      channel() { const c = { fns: [], on(a, b, fn) { c.fns.push(fn); return c; }, subscribe() { chans.push(() => c.fns.forEach(f => f())); return c; } }; return c; },
      removeChannel() {},
      auth: {
        onAuthStateChange(cb) { cbs.push(cb); setTimeout(() => cb('INITIAL_SESSION', me ? { user: me } : null), 5); },
        getSession: async () => ({ data: { session: me ? { user: me } : null } }),
        signUp: async ({ email, password }) => {
          const r = await window.__sbq({ op: 'signup', email, password }); if (r.error) return { data: {}, error: r.error };
          setMe(r.user); cbs.forEach(c => c('SIGNED_IN', { user: me })); return { data: { session: { user: me } }, error: null };
        },
        signInWithPassword: async ({ email, password }) => {
          const r = await window.__sbq({ op: 'signin', email, password }); if (r.error) return { error: r.error };
          setMe(r.user); cbs.forEach(c => c('SIGNED_IN', { user: me })); return { error: null };
        },
        updateUser: async ({ password }) => { const r = await call({ op: 'setpw', password, table: '_' }); return { data: {}, error: r.error || null }; },
        signOut: async () => { setMe(null); cbs.forEach(c => c('SIGNED_OUT', null)); return { error: null }; }
      }
    })
  };
})();
