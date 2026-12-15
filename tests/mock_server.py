"""Test için merkezi sahte Supabase sunucusu.

Tüm test sayfaları bu tek Python nesnesine bağlanır (Playwright expose_function ile), böylece
gerçek sunucudaki gibi her işlem tek seferde ve tutarlı yapılır. Satır düzeyi güvenlik (RLS)
kuralları supabase/schema.sql ile aynı mantıkla burada uygulanır.
"""
import copy, random, string, datetime

TABLES = ['characters', 'party_members', 'party_notes', 'parties', 'dm_combat', 'combat_public']


class MockSupabase:
    def __init__(self):
        self.users = {}
        self.t = {k: [] for k in TABLES}
        self.version = 0

    # --- yardımcılar
    def my_code(self, me):
        r = next((r for r in self.t['party_members'] if r['user_id'] == me), None)
        return r and r['code']

    def is_dm(self, me, code):
        return any(p['code'] == code and p['dm'] == me for p in self.t['parties'])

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
        if table == 'dm_combat':
            return [r for r in rows if self.is_dm(me, r['code'])]
        if table == 'combat_public':
            return [r for r in rows if r['code'] == c or self.is_dm(me, r['code'])]
        return []

    @staticmethod
    def key(table, r):
        if table == 'characters':
            return (r['user_id'], r['id'])
        if table == 'party_members':
            return r['user_id']
        if table in ('parties', 'dm_combat', 'combat_public'):
            return r['code']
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
        me = p.get('me')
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
            if table in ('dm_combat', 'combat_public'):
                if not self.is_dm(me, row['code']):
                    return denied
            elif row.get('user_id') != me:
                return denied
            row = copy.deepcopy(row)
            if table == 'party_members' and row.get('role') == 'gm' and not any(
                    x['code'] == row['code'] and x['dm'] == row['user_id'] for x in self.t['parties']):
                row['role'] = 'player'
            k = self.key(table, row)
            self.t[table] = [r for r in self.t[table] if self.key(table, r) != k] + [row]
            self.changed()
            return {'data': None, 'error': None}

        if op == 'insert':
            row = copy.deepcopy(row)
            if table == 'parties':
                if row.get('dm') != me or any(x['code'] == row['code'] for x in self.t['parties']) or (
                        self.in_use(row['code']) and row['code'] != self.my_code(me)):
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
            self.changed()
            return {'data': None, 'error': None}

        if op == 'update':
            if table == 'party_members' and any(r['user_id'] != me for r in rows):
                return denied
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
            if table in ('dm_combat', 'combat_public'):
                dele = [r for r in rows if self.is_dm(me, r['code'])]
            keys = {self.key(table, r) for r in dele}
            self.t[table] = [r for r in self.t[table] if self.key(table, r) not in keys]
            self.changed()
            return {'data': None, 'error': None}

        return {'data': None, 'error': {'message': 'unknown op ' + str(op)}}
