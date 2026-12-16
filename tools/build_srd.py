"""SRD 5.1 (CC-BY-4.0) verisinden sitenin kullandığı küçük JSON dosyalarını üretir.
Kaynak: https://github.com/5e-bits/5e-database (src/2014/en). Kullanım:
  git clone --depth 1 https://github.com/5e-bits/5e-database /tmp/srdsrc/5e-database
  python3 tools/build_srd.py /tmp/srdsrc/5e-database/src/2014/en
"""
import json, sys, os, re
src = sys.argv[1]; out = os.path.join(os.path.dirname(__file__), '..', 'srd')
L = lambda f: json.load(open(os.path.join(src, '5e-SRD-%s.json' % f)))
J = lambda x: '\n\n'.join(x) if isinstance(x, list) else (x or '')
def dump(name, data):
    p = os.path.join(out, name); json.dump(data, open(p, 'w'), ensure_ascii=False, separators=(',', ':')); print(name, os.path.getsize(p) // 1024, 'KB')

sp = []
for s in L('Spells'):
    sp.append({'n': s['name'], 'l': s['level'], 'sc': s['school']['name'], 'ct': s['casting_time'], 'r': s['range'],
               'c': ' '.join(s['components']) + (' (' + s['material'] + ')' if s.get('material') else ''), 'd': s['duration'],
               'co': 1 if s.get('concentration') else 0, 'ri': 1 if s.get('ritual') else 0, 'cl': [c['index'] for c in s.get('classes', [])],
               'tx': J(s['desc']), 'hi': J(s.get('higher_level'))})
dump('spells.json', sp)

def dmg(a):
    o = []
    for d in a.get('damage', []) or []:
        if 'damage_dice' in d: o.append([d['damage_dice'], (d.get('damage_type') or {}).get('index', '')])
        elif 'from' in d:  # seçenekli hasar
            for opt in d['from'].get('options', [])[:1]:
                if 'damage_dice' in opt: o.append([opt['damage_dice'], (opt.get('damage_type') or {}).get('index', '')])
    return o
mo = []
for m in L('Monsters'):
    ac = m['armor_class'][0]; sv = []; sk = []
    for p in m.get('proficiencies', []):
        nm = p['proficiency']['name']
        if nm.startswith('Saving Throw: '): sv.append(nm[14:] + ' +' + str(p['value']))
        elif nm.startswith('Skill: '): sk.append(nm[7:] + ' +' + str(p['value']))
    mo.append({'n': m['name'], 'cr': m['challenge_rating'], 'xp': m['xp'], 'sz': m['size'], 'ty': m['type'] + (' (' + m['subtype'] + ')' if m.get('subtype') else ''),
               'al': m.get('alignment', ''), 'ac': ac['value'], 'act': ac.get('type', ''), 'hp': m['hit_points'], 'hd': m.get('hit_points_roll') or m['hit_dice'],
               'sp': ', '.join(k + ' ' + str(v) for k, v in m['speed'].items()),
               'ab': [m['strength'], m['dexterity'], m['constitution'], m['intelligence'], m['wisdom'], m['charisma']],
               'sv': ', '.join(sv), 'sk': ', '.join(sk), 'vul': m.get('damage_vulnerabilities', []), 'res': m.get('damage_resistances', []), 'imm': m.get('damage_immunities', []),
               'ci': [c['name'] for c in m.get('condition_immunities', [])], 'se': ', '.join(k.replace('_', ' ') + ' ' + str(v) for k, v in m.get('senses', {}).items()),
               'la': m.get('languages', ''), 'pb': m.get('proficiency_bonus', 2),
               'tr': [[t['name'], t['desc']] for t in m.get('special_abilities', [])],
               'ac2': [[a['name'], a['desc'], a.get('attack_bonus'), dmg(a)] for a in m.get('actions', [])],
               're': [[a['name'], a['desc']] for a in m.get('reactions', [])],
               'le': [[a['name'], a['desc']] for a in m.get('legendary_actions', [])]})
dump('monsters.json', mo)

ref = {'feats': [[f['name'], J(f['desc'])] for f in L('Feats')],
       'bgs': [[b['name'], (b.get('feature') or {}).get('name', '') + ': ' + J((b.get('feature') or {}).get('desc'))] for b in L('Backgrounds')],
       'traits': [[t['name'], ', '.join(r['name'] for r in t.get('races', [])) + (' / ' if t.get('races') and t.get('subraces') else '') + ', '.join(r['name'] for r in t.get('subraces', [])), J(t['desc'])] for t in L('Traits')],
       'feats_cls': [[f['name'], f['class']['name'] + (' · ' + f['subclass']['name'] if f.get('subclass') else ''), f['level'], J(f['desc'])] for f in L('Features')],
       'conds': [[c['name'], J(c['desc'])] for c in L('Conditions')],
       'rules': [[r['name'], r['desc']] for r in L('Rule-Sections')],
       'gear': [[e['name'], e['equipment_category']['name'], (str(e['cost']['quantity']) + ' ' + e['cost']['unit']) if e.get('cost') else '', e.get('weight', ''), J(e.get('desc'))] for e in L('Equipment')],
       'mi': [[i['name'], (i.get('rarity') or {}).get('name', ''), J(i['desc'])] for i in L('Magic-Items')]}
dump('ref.json', ref)
