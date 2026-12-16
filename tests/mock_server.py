"""Test için merkezi sahte Supabase sunucusu.

Tüm test sayfaları bu tek Python nesnesine bağlanır (Playwright expose_function ile), böylece
gerçek sunucudaki gibi her işlem tek seferde ve tutarlı yapılır. Satır düzeyi güvenlik (RLS)
kuralları supabase/schema.sql ile aynı mantıkla burada uygulanır.
"""
import copy, random, string, datetime

TABLES = ['characters', 'party_members', 'party_notes', 'parties', 'party_dms', 'dm_combat', 'combat_public', 'dm_events', 'party_meta', 'dm_private', 'party_msgs', 'party_log', 'party_bag', 'party_handouts', 'party_rsvp', 'party_unid']


def gone_dm(self, r):
    self.cleanup_dm(r['code'], r['user_id'])
    for m in self.t['party_members']:
        if m['code'] == r['code'] and m['user_id'] == r['user_id'] and m.get('role') == 'gm':
            m['role'] = 'player'
    if r.get('is_owner'):
        self.t['parties'] = [p for p in self.t['parties'] if not (p['code'] == r['code'] and p['dm'] == r['user_id'])]


class MockSupabase:
    def __init__(self):
        self.recovery = {}
        self.users = {}
        self.t = {k: [] for k in TABLES}
        self.version = 0

    # --- yardımcılar
    def my_code(self, me):
        r = next((r for r in self.t['party_members'] if r['user_id'] == me), None)
        return r and r['code']

    def is_dm(self, me, code):
        return any(d['code'] == code and d['user_id'] == me for d in self.t['party_dms'])

    def is_owner(self, me, code):
        return any(p['code'] == code and p['dm'] == me for p in self.t['parties'])

    def cleanup_dm(self, code, user):
        self.t['dm_private'] = [r for r in self.t['dm_private'] if not (r['code'] == code and r['dm'] == user)]
        for k in ('dm_combat', 'combat_public'):
            self.t[k] = [r for r in self.t[k] if not (r['code'] == code and r['dm'] == user)]

    def member_gone(self, code, user):
        if any(d['code'] == code and d['user_id'] == user and d.get('is_owner') for d in self.t['party_dms']):
            self.t['parties'] = [p for p in self.t['parties'] if not (p['code'] == code and p['dm'] == user)]
        self.t['party_dms'] = [d for d in self.t['party_dms'] if not (d['code'] == code and d['user_id'] == user)]
        self.t['dm_events'] = [e for e in self.t['dm_events'] if not (e['code'] == code and (e['to_user'] == user or e['from_dm'] == user))]
        self.cleanup_dm(code, user)
        if not any(m['code'] == code and m['user_id'] != user for m in self.t['party_members']):
            self.t['party_meta'] = [r for r in self.t['party_meta'] if r['code'] != code]
            self.t['party_log'] = [r for r in self.t['party_log'] if r['code'] != code]
        self.t['party_msgs'] = [r for r in self.t['party_msgs'] if not (r['code'] == code and (r['to_user'] == user or r['from_user'] == user))]

    def in_use(self, code):
        return any(r['code'] == code for r in self.t['party_members']) or any(p['code'] == code for p in self.t['parties'])

    def visible(self, me, table):
        c = self.my_code(me)
        rows = self.t[table]
        if table == 'characters':
            return [r for r in rows if r['user_id'] == me]
        if table == 'party_members':
            return [r for r in rows if r['user_id'] == me or (c and r['code'] == c)]
        if table == 'party_notes':
            return [r for r in rows if c and r['code'] == c]
        if table == 'parties':
            return [r for r in rows if r['dm'] == me or (c and r['code'] == c)]
        if table == 'party_dms':
            return [r for r in rows if r['user_id'] == me or (c and r['code'] == c)]
        if table == 'party_meta':
            return [r for r in rows if c and r['code'] == c]
        if table == 'party_unid':
            return [r for r in rows if r['dm'] == me and self.is_dm(me, r['code'])]
        if table in ('party_log', 'party_bag', 'party_handouts', 'party_rsvp'):
            return [r for r in rows if c and r['code'] == c]
        if table == 'party_msgs':
            return [r for r in rows if r['from_user'] == me or r['to_user'] == me]
        if table == 'dm_private':
            return [r for r in rows if r['dm'] == me and self.is_dm(me, r['code'])]
        if table == 'dm_events':
            return [r for r in rows if r['to_user'] == me or r['from_dm'] == me]
        if table == 'dm_combat':
            return [r for r in rows if r['dm'] == me and self.is_dm(me, r['code'])]
        if table == 'combat_public':
            return [r for r in rows if r['code'] == c or r['dm'] == me]
        return []

    @staticmethod
    def key(table, r):
        if table == 'characters':
            return (r['user_id'], r['id'])
        if table == 'party_members':
            return r['user_id']
        if table in ('parties', 'party_meta'):
            return r['code']
        if table == 'party_rsvp':
            return (r['code'], r['user_id'])
        if table in ('party_bag', 'party_handouts', 'party_unid'):
            return r['id']
        if table == 'party_dms':
            return (r['code'], r['user_id'])
        if table in ('dm_combat', 'combat_public', 'dm_private'):
            return (r['code'], r['dm'])
        return r['id']

    def changed(self):
        self.version += 1

    # --- giriş noktası (JS'ten çağrılır)
    def handle(self, p):
        op = p.get('op')
        if op == 'version':
            return {'v': self.version}
        if op == 'signup':
            e = p['email']
            if e in self.users:
                return {'error': {'message': 'User already registered'}}
            self.users[e] = {'id': 'id_' + e.split('@')[0], 'pw': p['password']}
            return {'user': {'id': self.users[e]['id'], 'email': e}}
        if op == 'signin':
            u = self.users.get(p['email'])
            if not u or u['pw'] != p['password']:
                return {'error': {'message': 'Invalid login credentials'}}
            return {'user': {'id': u['id'], 'email': p['email']}}
        if op == 'rpc' and p['fn'] == 'reset_password_with_code':
            a = p['args']; e = a['p_email'].lower()
            if len(a.get('p_new') or '') < 6:
                return {'data': 'short'}
            u = self.users.get(e)
            if not u or e not in self.recovery:
                return {'data': 'bad'}
            if self.recovery[e] != a['p_code'].upper():
                return {'data': 'bad'}
            u['pw'] = a['p_new']; del self.recovery[e]
            return {'data': 'ok'}
        me = p.get('me')
        if op == 'rpc' and me:
            em = next(k for k, v in self.users.items() if v['id'] == me)
            if p['fn'] == 'set_recovery_code':
                c = p['args']['p_code']
                if len(c) < 12:
                    return {'data': False}
                self.recovery[em] = c.upper(); return {'data': True}
            if p['fn'] == 'identify_item':
                c = self.my_code(me); sid = p['args']['p_secret']
                r = next((x for x in self.t['party_unid'] if x['id'] == sid and x['code'] == c), None)
                if not r:
                    return {'data': None}
                for b in self.t['party_bag']:
                    if b['code'] == c and (b.get('item') or {}).get('unid') == sid:
                        b['item'] = copy.deepcopy(r['item'])
                self.t['party_unid'].remove(r); self.changed(); return {'data': copy.deepcopy(r['item'])}
            if p['fn'] == 'bag_coins':
                c = self.my_code(me); d = p['args']['p_delta']
                m = next((r for r in self.t['party_meta'] if r['code'] == c), None)
                if not m:
                    m = {'code': c, 'name': None, 'coins': {}}; self.t['party_meta'].append(m)
                cur = m.get('coins') or {}; out = {}
                for k in ['pp', 'gp', 'ep', 'sp', 'cp']:
                    v = int(cur.get(k, 0)) + int(d.get(k, 0))
                    if v < 0:
                        return {'data': None}
                    out[k] = v
                m['coins'] = out; self.changed(); return {'data': out}
            if p['fn'] == 'has_recovery_code':
                return {'data': em in self.recovery}
        if op == 'setpw' and me:
            em = next(k for k, v in self.users.items() if v['id'] == me)
            if len(p.get('password') or '') < 6:
                return {'error': {'message': 'Password should be at least 6 characters'}}
            self.users[em]['pw'] = p['password']; return {'data': None}
        if not me:
            return {'data': None, 'error': {'message': 'JWT missing'}}
        table, filt = p['table'], p.get('f') or []
        denied = {'data': None, 'error': {'code': '42501', 'message': 'new row violates row-level security policy'}}
        rows = [r for r in self.visible(me, table) if all(r.get(k) == v for k, v in filt)]
        row = p.get('row')

        if op == 'select':
            data = copy.deepcopy(rows)
            if table == 'party_notes':
                data.sort(key=lambda r: r.get('created_at', ''), reverse=True)
            return {'data': (data[0] if data else None) if p.get('single') else data, 'error': None}

        if op == 'upsert':
            if table == 'party_meta':
                if row.get('code') != self.my_code(me) or ('name' in row and row['name'] is not None and not 1 <= len(str(row['name']).strip()) <= 40):
                    return denied
            elif table in ('dm_combat', 'combat_public', 'dm_private'):
                if row.get('dm') != me or not self.is_dm(me, row['code']):
                    return denied
            elif row.get('user_id') != me:
                return denied
            row = copy.deepcopy(row)
            if table == 'party_members' and row.get('role') == 'gm' and not any(
                    x['code'] == row['code'] and x['user_id'] == row['user_id'] for x in self.t['party_dms']):
                row['role'] = 'player'
            k = self.key(table, row)
            if table == 'party_members':
                old = next((r for r in self.t[table] if self.key(table, r) == k), None)
                if old and old['code'] != row['code']:
                    self.member_gone(old['code'], old['user_id'])
            old = next((r for r in self.t[table] if self.key(table, r) == k), None)
            if old and table == 'party_meta':
                row = {**old, **row}
            self.t[table] = [r for r in self.t[table] if self.key(table, r) != k] + [row]
            self.changed()
            return {'data': None, 'error': None}

        if op == 'insert':
            row = copy.deepcopy(row)
            if table == 'parties':
                if row.get('dm') != me or any(x['code'] == row['code'] for x in self.t['parties']) or (
                        self.in_use(row['code']) and row['code'] != self.my_code(me)):
                    return denied
            elif table == 'dm_events':
                if row.get('from_dm') != me or not self.is_dm(me, row['code']) or not any(m['code'] == row['code'] and m['user_id'] == row.get('to_user') for m in self.t['party_members']):
                    return denied
                row.setdefault('id', 'e' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10)))
                row.setdefault('done', False)
                row.setdefault('created_at', datetime.datetime.utcnow().isoformat() + 'Z')
            elif table == 'party_msgs':
                to = row.get('to_user'); code = row.get('code')
                if row.get('from_user') != me or code != self.my_code(me) or to == me or not any(m['code'] == code and m['user_id'] == to for m in self.t['party_members']) or not (self.is_dm(me, code) or self.is_dm(to, code)):
                    return denied
                row.setdefault('id', 'm' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10)))
                row.setdefault('read', False)
                row['created_at'] = datetime.datetime.utcnow().isoformat() + 'Z'
            elif table == 'party_unid':
                if row.get('dm') != me or not self.is_dm(me, row['code']) or row['code'] != self.my_code(me):
                    return denied
                row['id'] = 'u' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
            elif table == 'party_bag':
                if row.get('code') != self.my_code(me):
                    return denied
                row['id'] = 'b' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10)); row.setdefault('added_by', me)
                row['created_at'] = datetime.datetime.utcnow().isoformat() + 'Z'
            elif table == 'party_handouts':
                if row.get('code') != self.my_code(me) or not self.is_dm(me, row['code']):
                    return denied
                row['id'] = 'h' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10)); row['author'] = me
                row['created_at'] = datetime.datetime.utcnow().isoformat() + 'Z'
            elif table == 'party_rsvp':
                if row.get('code') != self.my_code(me) or row.get('user_id') != me:
                    return denied
            elif table == 'party_log':
                if row.get('author') != me or row.get('code') != self.my_code(me):
                    return denied
                row['id'] = 'l' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
                row['created_at'] = datetime.datetime.utcnow().isoformat() + 'Z'
            elif table == 'party_dms':
                if row.get('user_id') != me or row.get('is_owner') or row.get('code') != self.my_code(me) or self.is_dm(me, row['code']):
                    return denied
            elif table == 'party_notes':
                if row.get('code') != self.my_code(me) or row.get('author') != me:
                    return denied
                row.setdefault('id', 'n' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8)))
                row.setdefault('done', False)
                row.setdefault('created_at', datetime.datetime.utcnow().isoformat() + 'Z')
            else:
                return denied
            self.t[table].append(row)
            if table == 'parties':
                self.t['party_dms'] = [d for d in self.t['party_dms'] if not (d['code'] == row['code'] and d['user_id'] == row['dm'])] + [{'code': row['code'], 'user_id': row['dm'], 'is_owner': True}]
            self.changed()
            return {'data': [copy.deepcopy(row)], 'error': None}

        if op == 'update':
            if table == 'party_members' and any(r['user_id'] != me for r in rows):
                return denied
            if table == 'party_msgs':
                if any(r['to_user'] != me for r in rows):
                    return denied
                row = {k: v for k, v in row.items() if k == 'read'}
            if table == 'dm_events':
                if any(r['to_user'] != me for r in rows):
                    return denied
                row = {k: v for k, v in row.items() if k in ('done', 'result')}
            if table == 'party_notes':
                row = {k: v for k, v in row.items() if k not in ('author', 'code', 'created_at')}
            keys = {self.key(table, r) for r in rows}
            for r in self.t[table]:
                if self.key(table, r) in keys:
                    r.update(copy.deepcopy(row))
            self.changed()
            return {'data': None, 'error': None}

        if op == 'delete':
            dele = rows
            if table == 'characters':
                dele = [r for r in rows if r['user_id'] == me]
            if table == 'parties':
                dele = [r for r in rows if r['dm'] == me]
            if table == 'party_dms':
                dele = [r for r in rows if r['user_id'] == me or self.is_owner(me, r['code'])]
            if table in ('dm_combat', 'combat_public', 'dm_private', 'party_unid'):
                dele = [r for r in rows if r['dm'] == me]
            if table == 'party_log':
                dele = [r for r in rows if r['author'] == me or self.is_dm(me, r['code'])]
            if table == 'party_handouts':
                dele = [r for r in rows if r['author'] == me or self.is_owner(me, r['code'])]
            keys = {self.key(table, r) for r in dele}
            gone = [r for r in self.t[table] if self.key(table, r) in keys]
            self.t[table] = [r for r in self.t[table] if self.key(table, r) not in keys]
            for r in gone:
                if table == 'parties':
                    for d in [d for d in self.t['party_dms'] if d['code'] == r['code'] and d['user_id'] == r['dm']]:
                        self.t['party_dms'].remove(d)
                        gone_dm(self, d)
                if table == 'party_members':
                    self.member_gone(r['code'], r['user_id'])
                if table == 'party_dms':
                    gone_dm(self, r)
            self.changed()
            return {'data': copy.deepcopy(gone), 'error': None}

        return {'data': None, 'error': {'message': 'unknown op ' + str(op)}}
