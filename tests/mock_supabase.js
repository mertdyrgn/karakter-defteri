// Test için sahte Supabase istemcisi. Gerçek veritabanındaki RLS kurallarını taklit eder.
// Her test kullanıcısı window.__UID ile ayrılır; tüm "sunucu" verisi localStorage['SB'] içinde paylaşılır.
(() => {
  const UID = window.__UID || 'u1';
  const gi = Storage.prototype.getItem, si = Storage.prototype.setItem, ri = Storage.prototype.removeItem;
  // Uygulamanın kendi yerel kaydı kullanıcıya göre ayrılır (aynı tarayıcıda birden çok kişi)
  const mapKey = k => (k === 'artcomp' ? k + '_' + UID : k);
  Storage.prototype.getItem = function (k) { return gi.call(this, mapKey(k)); };
  Storage.prototype.setItem = function (k, v) { return si.call(this, mapKey(k), v); };
  Storage.prototype.removeItem = function (k) { return ri.call(this, mapKey(k)); };
  const io = indexedDB.open.bind(indexedDB);
  indexedDB.open = (n, v) => io(n + '_' + UID, v);

  const L = () => JSON.parse(gi.call(localStorage, 'SB') || '{"users":{},"characters":[],"party_members":[],"party_notes":[]}');
  const S = d => si.call(localStorage, 'SB', JSON.stringify(d));
  const SESS = 'SBSESS_' + UID;
  let me = JSON.parse(gi.call(localStorage, SESS) || 'null');
  const setMe = u => { me = u; if (u) si.call(localStorage, SESS, JSON.stringify(u)); else ri.call(localStorage, SESS); };
  const cbs = [], chans = [];
  const notify = () => chans.forEach(f => f());
  addEventListener('storage', e => { if (e.key === 'SB') notify(); });
  const myCode = d => { const r = d.party_members.find(x => x.user_id === me.id); return r && r.code; };
  const visible = (d, table) => {
    if (table === 'characters') return d.characters.filter(r => r.user_id === me.id);
    if (table === 'party_members') { const c = myCode(d); return d.party_members.filter(r => r.user_id === me.id || (c && r.code === c)); }
    if (table === 'party_notes') { const c = myCode(d); return d.party_notes.filter(r => c && r.code === c); }
    return [];
  };
  const denied = () => ({ data: null, error: { code: '42501', message: 'new row violates row-level security policy' } });
  function q(table) {
    const f = []; let op = 'select', row = null, single = false;
    const api = {
      select() { return api; }, order() { return api; }, limit() { return api; },
      eq(k, v) { f.push([k, v]); return api; }, maybeSingle() { single = true; return api; },
      insert(r) { op = 'insert'; row = r; return api; }, update(r) { op = 'update'; row = r; return api; },
      upsert(r) { op = 'upsert'; row = r; return api; }, delete() { op = 'delete'; return api; },
      then(res) {
        if (!me) return res({ data: null, error: { message: 'JWT missing' } });
        const d = L();
        const rows = visible(d, table).filter(r => f.every(([k, v]) => r[k] === v));
        const keyOf = r => table === 'characters' ? r.user_id + '/' + r.id : table === 'party_members' ? r.user_id : r.id;
        if (op === 'upsert') {
          if (row.user_id !== me.id) return res(denied());
          d[table] = d[table].filter(r => keyOf(r) !== keyOf(row)).concat([row]); S(d); notify(); return res({ data: null, error: null });
        }
        if (op === 'insert') {
          if (table === 'party_notes' && (row.code !== myCode(d) || row.author !== me.id)) return res(denied());
          d[table].unshift(Object.assign({ id: 'n' + Math.random().toString(36).slice(2, 9), done: false, created_at: new Date().toISOString() }, row));
          S(d); notify(); return res({ data: null, error: null });
        }
        if (op === 'update') {
          const ids = new Set(rows.map(keyOf));
          if (table === 'party_members' && rows.some(r => r.user_id !== me.id)) return res(denied());
          d[table] = d[table].map(r => ids.has(keyOf(r)) ? Object.assign({}, r, row) : r); S(d); notify(); return res({ data: null, error: null });
        }
        if (op === 'delete') {
          let del = rows;
          if (table === 'characters') del = rows.filter(r => r.user_id === me.id);
          const ids = new Set(del.map(keyOf));
          d[table] = d[table].filter(r => !ids.has(keyOf(r))); S(d); notify(); return res({ data: null, error: null });
        }
        return res({ data: single ? (rows[0] || null) : rows, error: null });
      }
    };
    return api;
  }
  window.supabase = {
    createClient: () => ({
      from: q,
      channel() { const c = { on(a, b, fn) { c.fn = fn; return c; }, subscribe() { chans.push(() => c.fn && c.fn()); return c; } }; return c; },
      removeChannel() {},
      auth: {
        onAuthStateChange(cb) { cbs.push(cb); setTimeout(() => cb('INITIAL_SESSION', me ? { user: me } : null), 5); },
        getSession: async () => ({ data: { session: me ? { user: me } : null } }),
        signUp: async ({ email, password }) => {
          const d = L(); if (d.users[email]) return { data: {}, error: { message: 'User already registered' } };
          d.users[email] = { id: 'id_' + email.split('@')[0], pw: password }; S(d);
          setMe({ id: d.users[email].id, email }); cbs.forEach(c => c('SIGNED_IN', { user: me }));
          return { data: { session: { user: me } }, error: null };
        },
        signInWithPassword: async ({ email, password }) => {
          const u = L().users[email]; if (!u || u.pw !== password) return { error: { message: 'Invalid login credentials' } };
          setMe({ id: u.id, email }); cbs.forEach(c => c('SIGNED_IN', { user: me })); return { error: null };
        },
        signOut: async () => { setMe(null); cbs.forEach(c => c('SIGNED_OUT', null)); return { error: null }; }
      }
    })
  };
})();
