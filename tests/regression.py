"""Karakter Defteri regresyon testleri.

Çalıştırma:  python3 tests/regression.py
Gerekenler:  playwright (chromium). Ağ gerekmez: Supabase sahte istemciyle (mock_supabase.js) taklit edilir.
Her modülden sonra çalıştırılır; tümü geçmeden yayın yapılmaz.
"""
import json, os, re, sys, tempfile
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mock_server import MockSupabase

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'index.html')
MOCK = open(os.path.join(ROOT, 'tests', 'mock_supabase.js'), encoding='utf-8').read()
HOOK = ("window.__t={get cur(){return cur},get chars(){return chars},get party(){return party},score,acCalc,saveVal,"
        "weaponStats,hpMax,slotTable,pb,mod,MI,initVal,spellAtkBonus};")

def build_test_copy():
    s = open(SRC, encoding='utf-8').read()
    assert 'await loadScript(SB_JS);' in s, 'Supabase yükleme satırı bulunamadı'
    s = s.replace('await loadScript(SB_JS);', '', 1)
    assert 'renderAll();status();' in s
    s = s.replace('renderAll();status();', 'renderAll();status();' + HOOK, 1)
    d = tempfile.mkdtemp()
    p = os.path.join(d, 'index.html')
    open(p, 'w', encoding='utf-8').write(s)
    return 'file://' + p

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))

def main():
    url = build_test_copy()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, accept_downloads=True)
        server = MockSupabase()
        ctx.expose_function('__sbq', server.handle)
        errors = []

        def page(uid, preset=None):
            pg = ctx.new_page()
            pg.add_init_script(f"window.__UID='{uid}';" + MOCK)
            if preset is not None:
                pg.add_init_script("if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');"
                                   "localStorage.setItem('artcomp'," + json.dumps(json.dumps(preset)) + ")}")
            pg.on('pageerror', lambda e: errors.append(f'{uid}: {e}'))
            pg.on('console', lambda m: errors.append(f'{uid} console: {m.text}') if m.type == 'error' and 'net::' not in m.text and 'Failed to load resource' not in m.text else None)
            pg.goto(url)
            pg.wait_for_timeout(500)
            return pg

        def tap(pg, sel):
            # Sabit zar/menü butonlarının altında kalmasın diye önce ortaya kaydır
            pg.eval_on_selector(sel, "e=>e.scrollIntoView({block:'center'})")
            pg.click(sel)

        def ev(pg, js):
            return pg.evaluate(js)

        def no_overflow(pg, label):
            w = ev(pg, 'document.documentElement.scrollWidth')
            check(f'mobil taşma yok: {label}', w <= 392, f'scrollWidth={w}')

        # 1. İlk açılış
        a = page('alice')
        check('ilk açılış karşılama ekranı', 'Hoş geldin' in a.inner_text('#hName'))
        check('örnek karakter yok', ev(a, '__t.chars.length') == 0)
        no_overflow(a, 'karşılama')

        # 2. Karakter oluştur: Human Fighter 5 / Wizard 3
        a.click('[data-a=newc]')
        a.fill('#cName', 'Testçi')
        a.select_option('#cRace', 'human')
        a.select_option('.crow[data-ci="0"] .cC', 'fighter'); a.select_option('.crow[data-ci="0"] .cL', '5')
        a.select_option('.crow[data-ci="1"] .cC', 'wizard'); a.select_option('.crow[data-ci="1"] .cL', '3')
        a.click('[data-m=savechar]'); a.wait_for_timeout(150)
        check('karakter oluşturuldu', ev(a, '__t.cur && __t.cur.name') == 'Testçi')
        check('toplam seviye ve PB', ev(a, '__t.pb(__t.cur)') == 3)
        check('HP (Fighter ilk sv max, sonra ortalama)', ev(a, '__t.hpMax(__t.cur)') == 62, ev(a, '__t.hpMax(__t.cur)'))
        check('skor: STR 15+1 ırk', ev(a, "__t.score(__t.cur,'str')") == 16)
        check('slot tablosu (tek caster Wizard 3)', ev(a, '__t.slotTable(__t.cur)') == [4, 2], ev(a, '__t.slotTable(__t.cur)'))
        check('save: STR yeterli (Fighter)', ev(a, "__t.saveVal(__t.cur,'str')") == 6)
        check('save: INT yeterli değil (ikinci sınıf)', ev(a, "__t.saveVal(__t.cur,'int')") == -1)
        no_overflow(a, 'karakter sayfası')

        # 3. Ekipman ve AC / saldırı
        a.click('nav button[data-v=gear]')
        a.click('[data-add=armor]'); a.select_option('#mSel', 'Chain Mail'); a.click('[data-m=add]')
        a.click('[data-add=armor]'); a.select_option('#mSel', 'Shield'); a.click('[data-m=add]')
        for i in ev(a, "__t.cur.inv.filter(i=>i.kind==='armor'||i.kind==='shield').map(i=>i.id)"):
            a.click(f'[data-eq="{i}"]')
        check('AC: Chain Mail + Shield', ev(a, '__t.acCalc(__t.cur)') == 18, ev(a, '__t.acCalc(__t.cur)'))
        a.click('[data-add=weapon]'); a.select_option('#mSel', 'Longsword'); a.click('[data-m=add]')
        ws = ev(a, "(()=>{const c=__t.cur,s=__t.weaponStats(c,c.inv.find(i=>i.name==='Longsword'));return [s.atk,s.dmg,s.dmb]})()")
        check('Longsword saldırı/hasar', ws == [6, '1d8', 3], ws)
        no_overflow(a, 'eşya')

        # 4. Büyülü eşya + attunement
        a.click('[data-a=mimodal]'); a.fill('#miQ', 'Ring of Protection')
        idx = ev(a, "__t.MI.findIndex(m=>m[0]==='Ring of Protection')")
        a.click(f'[data-mi="{idx}"]'); a.click('[data-m=close]')
        check('attune olmadan bonus yok', ev(a, '__t.acCalc(__t.cur)') == 18)
        rid = ev(a, "__t.cur.inv.find(i=>i.name==='Ring of Protection').id")
        a.click(f'#v-gear [data-att="{rid}"]')
        check('attune olunca AC +1', ev(a, '__t.acCalc(__t.cur)') == 19)
        check('attune olunca save +1', ev(a, "__t.saveVal(__t.cur,'str')") == 7)

        # 5. Büyü slotu ve uzun dinlenme
        a.click('nav button[data-v=spells]')
        a.click('#v-spells .pip')
        check('slot harcandı', ev(a, '__t.cur.slots[0]') == 1)
        a.click('nav button[data-v=sheet]'); a.click('[data-a=long]')
        check('uzun dinlenme slotları yeniler', ev(a, '__t.cur.slots[0]') == 0)

        # 6. Hasar / iyileşme
        a.fill('#hpAmt', '10'); a.click('[data-a=dmg]')
        check('hasar HP düşürür', ev(a, '__t.cur.hp') == 52)
        a.fill('#hpAmt', '5'); a.click('[data-a=heal]')
        check('iyileşme', ev(a, '__t.cur.hp') == 57)

        # 7. Kitaplık JSON içe aktarma ve karaktere ekleme
        a.click('nav button[data-v=lib]')
        a.fill('#libJson', '[{"kind":"item","name":"Test Muskası","att":true,"acB":1,"svB":1,"ch":3}]')
        a.click('[data-a=libimp]')
        check('kitaplığa eklendi', 'Test Muskası' in a.inner_text('#v-lib'))
        a.click('#v-lib details summary'); a.click('[data-lib2inv]')
        check('kitaplıktan envantere', ev(a, "!!__t.cur.inv.find(i=>i.name==='Test Muskası'&&i.reqAtt&&i.chMax===3)"))

        # 8. Yedek indir + başka kullanıcıda geri yükle
        a.click('#saveSt')
        with a.expect_download() as dl:
            a.click('[data-m=dl]')
        path = dl.value.path()
        data = json.load(open(path, encoding='utf-8'))
        check('yedek dosyası karakteri içeriyor', any(c.get('name') == 'Testçi' for c in data.get('chars', [])))
        a.click('[data-m=close]')
        b = page('bob')
        b.click('[data-a=savem]'); b.set_input_files('#upFile', path); b.wait_for_timeout(400)
        check('yedek geri yüklendi', ev(b, "__t.chars.some(c=>c.name==='Testçi')"))
        check('geri yüklenen hesaplar aynı', ev(b, "(()=>{const c=__t.chars.find(c=>c.name==='Testçi');return __t.acCalc(c)})()") == 19)

        # 9. Eski (v1) kayıt göçü
        v1 = {"chars": [{"id": "old1", "name": "Eski Artificer", "race": "shadar-kai", "level": 5, "sub": "artillerist",
                         "base": {"str": 8, "dex": 14, "con": 14, "int": 15, "wis": 12, "cha": 10},
                         "asi": {"str": 0, "dex": 0, "con": 0, "int": 0, "wis": 0, "cha": 0}, "skills": {"arcana": 1},
                         "hpOv": "", "hp": 30, "temp": 0, "hdUsed": 1, "slots": [1, 0, 0, 0, 0], "prep": ["Cure Wounds"],
                         "cants": ["Mending"], "infKnown": [], "infused": [], "inv": [], "conds": [], "ds": 0, "df": 0,
                         "misc": {"ac": 0, "init": 0, "speed": 0}, "firearms": True, "notes": "", "tools": "", "lang": "",
                         "elixirs": []}], "lib": [], "cur": "old1"}
        c = page('carol', v1)
        check('v1 kayıt yüklendi', ev(c, '__t.cur && __t.cur.name') == 'Eski Artificer')
        check('v1 → sınıf listesi', ev(c, '__t.cur.classes[0].c+__t.cur.classes[0].l+__t.cur.classes[0].s') == 'artificer5artillerist')
        check('v1 hazırlanan büyü korundu', ev(c, "(__t.cur.prep.artificer||[]).includes('Cure Wounds')"))

        # 10. Hesap + parti
        g = page('gm')
        g.click('nav button[data-v=party]'); g.click('#v-party [data-a=fbin]')
        g.fill('#auU', 'dm'); g.fill('#auP', 'sifre123'); g.click('[data-m=auup]'); g.wait_for_timeout(400)
        check('yeni hesapta kurtarma kodu gösterildi', g.locator('#rcCode').count() == 1)
        g.click('#modalIn [data-m=close]')
        g.fill('#pTitle', 'Ejder Avcıları'); check('DM kutucuğu varsayılan işaretli', g.is_checked('#pDM')); g.click('[data-a=pcreate]'); g.wait_for_timeout(1500)
        code = g.inner_text('.code').strip()
        check('parti kuruldu', re.fullmatch(r'[A-Z0-9]{6}', code) is not None, code)
        a.click('#saveSt'); a.click('#modalIn [data-a=fbin]')
        a.fill('#auU', 'alice'); a.fill('#auP', 'sifre123'); a.click('[data-m=auup]'); a.wait_for_timeout(500)
        alice_rc = a.inner_text('#rcCode').strip(); a.click('#modalIn [data-m=close]')
        check('hesaba kayıt', 'hesabın' in a.inner_text('#saveSt'))
        a.click('nav button[data-v=party]'); a.fill('#pCode', code); a.click('[data-a=pjoin]'); a.wait_for_timeout(1800)
        a.click('nav button[data-v=sheet]'); a.fill('#hpAmt', '7'); a.click('[data-a=dmg]'); a.wait_for_timeout(1800)
        g.click('nav button[data-v=sheet]'); g.click('nav button[data-v=party]'); g.wait_for_timeout(600)
        pt = g.inner_text('#v-party')
        check('GM oyuncuyu görüyor', 'Testçi' in pt)
        check('parti adı kaydedildi', any(r['code'] == code and r['name'] == 'Ejder Avcıları' for r in server.t['party_meta']))
        check('parti adı GM’de görünür', 'Ejder Avcıları' in pt)
        a.click('nav button[data-v=party]'); a.wait_for_timeout(600)
        check('parti adı oyuncuda görünür', 'Ejder Avcıları' in a.inner_text('#v-party'))
        tap(a, '[data-a=ptitle]'); a.fill('#ptT', 'Kuzey Yolcuları'); a.click('[data-m=ptsave]'); g.wait_for_timeout(1200)
        check('oyuncu adı değiştirdi, GM canlı gördü', 'Kuzey Yolcuları' in g.inner_text('#v-party') and 'Ejder Avcıları' not in g.inner_text('#v-party'))
        r = server.handle({'op': 'upsert', 'me': 'id_alice', 'table': 'party_meta', 'row': {'code': 'ZZZZZZ', 'name': 'x'}})
        check('başka partinin adı değiştirilemez', r.get('error') is not None)
        a.click('nav button[data-v=sheet]')
        check('GM canlı HP görüyor', '50/62' in pt, re.findall(r'HP \d+/\d+', pt))

        # 10b. DM paneli (11a)
        check('kurucu sunucuda DM', any(p['code'] == code and p['dm'] == 'id_dm' for p in server.t['parties']))
        check('DM paneli sekmesi DM’de görünür', g.locator('[data-dmtab=dm]').count() == 1)
        check('DM paneli oyuncuda görünmez', a.locator('[data-dmtab=dm]').count() == 0)
        a.wait_for_timeout(1200)
        check('oyuncunun rolü sunucuda player', next(r['role'] for r in server.t['party_members'] if r['user_id'] == 'id_alice') == 'player')
        # oyuncu kendini GM yazmaya çalışırsa sunucu düşürür
        server.handle({'op': 'upsert', 'me': 'id_alice', 'table': 'party_members', 'row': dict(next(r for r in server.t['party_members'] if r['user_id'] == 'id_alice'), role='gm')})
        check('sahte GM iddiası reddedilir', next(r['role'] for r in server.t['party_members'] if r['user_id'] == 'id_alice') == 'player')
        check('oyuncu DM savaş verisini okuyamaz', server.handle({'op': 'select', 'me': 'id_alice', 'table': 'dm_combat'})['data'] == [])
        g.click('[data-dmtab=dm]'); g.wait_for_timeout(300)
        g.click('[data-dm=addnpc]'); g.fill('#nnName', 'Goblin'); g.fill('#nnCnt', '2'); g.fill('#nnAc', '15'); g.fill('#nnHp', '7'); g.fill('#nnInit', '2'); g.click('[data-m=npcadd]'); g.wait_for_timeout(200)
        check('2 canavar eklendi', 'Goblin 1' in g.inner_text('#dmPanel') and 'Goblin 2' in g.inner_text('#dmPanel'))
        g.click('[data-dm=start]'); g.wait_for_timeout(900)
        dp = g.inner_text('#dmPanel')
        check('savaş başladı (tur 1)', 'Tur 1' in dp)
        check('oyuncu karakteri sıraya eklendi', 'Testçi' in dp)
        gid = ev(g, "[...document.querySelectorAll('[data-dmhp]')][0].dataset.dmhp.split('|')[0]")
        g.fill('#dmhp_' + gid, '4'); tap(g, f'[data-dmhp="{gid}|-1"]'); g.wait_for_timeout(200)
        check('canavara hasar (7→3)', '3/7' in g.inner_text('#dmPanel'))
        a.click('nav button[data-v=sheet]'); a.click('nav button[data-v=party]'); a.wait_for_timeout(1500)
        cc = a.inner_text('#combatCard')
        check('oyuncu savaş kartını görüyor', 'Tur 1' in cc and 'Goblin 1' in cc, cc[:200])
        check('oyuncu canavar HP sayısını görmüyor (durum modu)', '3/7' not in cc and ('Yaralı' in cc or 'Ağır yaralı' in cc), cc[:200])
        g.click('[data-dm=next]'); g.wait_for_timeout(900)
        g.click('[data-dmmode=exact]'); g.wait_for_timeout(1200)
        a.wait_for_timeout(600)
        check('DM tam HP modunu açınca oyuncu sayıyı görür', '3/7' in a.inner_text('#combatCard'))
        check('üst panelde savaş etiketi', 'Savaş' in a.inner_text('#hstats'))
        for _ in range(3): g.click('[data-dm=next]'); g.wait_for_timeout(150)
        check('tur sayacı ilerler', 'Tur 2' in g.inner_text('#dmPanel'))
        g.click('[data-dm=end]'); g.click('[data-m=cend][data-k=clear]'); g.wait_for_timeout(1200)
        a.wait_for_timeout(600)
        check('savaş bitince oyuncu kartı kapanır', a.inner_text('#combatCard').strip() == '')

        # 10b-2. DM → oyuncu etkileri
        hp0 = ev(a, "__t.chars.find(c=>c.name==='Testçi').hp")
        cid = ev(a, "__t.chars.find(c=>c.name==='Testçi').id")
        g.fill('#dmpc_' + cid, '7'); tap(g, f'[data-dmpc="id_alice|{cid}|dmg"]'); a.wait_for_timeout(1500)
        check('DM hasarı oyuncuya uygulandı', ev(a, "__t.chars.find(c=>c.name==='Testçi').hp") == hp0 - 7, (hp0, ev(a, "__t.chars.find(c=>c.name==='Testçi').hp")))
        check('olay sunucuda tamamlandı', all(e['done'] for e in server.t['dm_events']))
        a.click('nav button[data-v=sheet]'); a.wait_for_timeout(200)
        check('oyuncuda “DM’den gelenler” kaydı', 'DM’den gelenler' in a.inner_text('#v-sheet') and '7 hasar' in a.inner_text('#v-sheet'))
        tap(a, '[data-evundo]'); a.wait_for_timeout(200)
        check('geri al HP’yi geri getirir', ev(a, "__t.chars.find(c=>c.name==='Testçi').hp") == hp0)
        tap(g, f'[data-dmpcond="id_alice|{cid}"]'); g.select_option('#pcN', 'Restrained'); g.click('[data-m=pcond]'); a.wait_for_timeout(1500)
        check('DM durumu verdi (Restrained)', ev(a, "__t.chars.find(c=>c.name==='Testçi').conds.includes('Restrained')"))
        check('durum etkisi: hız 0', '0 ft' in a.inner_text('#vitals'))
        g.wait_for_timeout(1200)
        tap(g, f'[data-dmpc="id_alice|{cid}|cond_rm|Restrained"]'); a.wait_for_timeout(1500)
        check('DM durumu kaldırdı', not ev(a, "__t.chars.find(c=>c.name==='Testçi').conds.includes('Restrained')"))
        tap(g, f'[data-dmpcond="id_alice|{cid}"]'); g.click('[data-m=pexh][data-k$="|1"]'); a.wait_for_timeout(1500)
        check('DM Exhaustion verdi', ev(a, "__t.chars.find(c=>c.name==='Testçi').exh") == 1)
        tap(g, f'[data-dmpcond="id_alice|{cid}"]'); g.click('[data-m=pexh][data-k$="|-1"]'); a.wait_for_timeout(1500)
        g.fill('#dmall', '3'); tap(g, '[data-dmall=heal]'); a.wait_for_timeout(1500)
        check('Exhaustion geri alındı', ev(a, "__t.chars.find(c=>c.name==='Testçi').exh") == 0)

        # 10b-3. Zar: DM gizli zarı ve zar isteği (11b)
        n_ev = len(server.t['dm_events'])
        tap(g, f'[data-dmroll="id_alice|{cid}"]'); g.select_option('#rqT', 'save'); g.select_option('#rqK', 'wis'); g.fill('#rqD', '30'); g.click('[data-m=rqsecret]'); g.wait_for_timeout(300)
        dp = g.inner_text('#dmPanel')
        check('gizli zar: sonuç DM panelinde', 'Zar sonuçları' in dp and 'Bilgelik save' in dp and 'gizli' in dp)
        check('gizli zar: DC 30 → kaldı ✗', '✗' in dp.split('Zar sonuçları')[1].split('İnisiyatif')[0])
        check('gizli zar: oyuncuya olay gitmedi', len(server.t['dm_events']) == n_ev)
        a.wait_for_timeout(500)
        check('gizli zar: oyuncuda istek çubuğu yok', a.locator('#reqBar').count() == 0)
        tap(g, f'[data-dmpcond="id_alice|{cid}"]'); g.select_option('#pcN', 'Poisoned'); g.click('[data-m=pcond]'); a.wait_for_timeout(1500); g.wait_for_timeout(1200)
        tap(g, f'[data-dmroll="id_alice|{cid}"]'); g.select_option('#rqT', 'check'); g.select_option('#rqK', 'str'); g.click('[data-m=rqsecret]'); g.wait_for_timeout(300)
        check('gizli zar oyuncunun durumunu hesaba katar (Poisoned)', 'Poisoned' in g.inner_text('#dmPanel').split('Zar sonuçları')[1].split('İnisiyatif')[0])
        tap(g, f'[data-dmpc="id_alice|{cid}|cond_rm|Poisoned"]'); a.wait_for_timeout(1500)
        tap(g, '[data-dmroll=all]'); g.select_option('#rqT', 'skill'); g.select_option('#rqK', 'perception'); g.fill('#rqD', '1'); g.click('[data-m=rqask]'); a.wait_for_timeout(1500)
        check('zar isteği oyuncuya ulaştı', a.locator('#reqBar').count() == 1 and 'Perception' in a.inner_text('#reqBar'))
        check('istekte DC oyuncuya gönderilmez', all('dc' not in (e.get('payload') or {}) for e in server.t['dm_events'] if e['kind'] == 'roll'))
        a.click('#reqBar [data-req]'); a.wait_for_timeout(300)
        check('oyuncu attı, çubuk kapandı', a.locator('#reqBar').count() == 0)
        g.wait_for_timeout(1500)
        rs = g.inner_text('#dmPanel').split('Zar sonuçları')[1].split('İnisiyatif')[0]
        check('sonuç DM’e döndü (DC 1 → ✓)', '✓' in rs and 'bekleniyor' not in rs, rs[:200])
        tap(g, '[data-dm=rclear]'); g.wait_for_timeout(200)
        check('zar sonuçları temizlenir', 'Zar sonuçları' not in g.inner_text('#dmPanel'))
        # 10b-4. Ganimet ve ödül (11c)
        inv0 = len(ev(a, '__t.cur.inv'))
        tap(g, f'[data-dmloot="id_alice|{cid}"]'); g.fill('#lc_gp', '50'); g.fill('#lxp', '300')
        g.locator('#lootRows .lN').nth(0).fill('Potion of Healing'); g.locator('#lootRows .lQ').nth(0).fill('2')
        g.click('[data-m=lootrow]'); g.locator('#lootRows .lN').nth(1).fill('Weapon +1 (Longsword)')
        g.click('[data-m=lootrow]'); g.locator('#lootRows .lN').nth(2).fill('Ejder pulu'); g.locator('#lootRows .lD').nth(2).fill('Parlıyor')
        g.fill('#lnote', 'Mağara'); g.click('[data-m=lootsend]'); a.wait_for_timeout(1500)
        check('ödül oyuncuya kabul için ulaştı', a.locator('#reqBar [data-loot]').count() == 2 and '50 gp' in a.inner_text('#reqBar'))
        check('kabulden önce karaktere dokunulmadı', len(ev(a, '__t.cur.inv')) == inv0 and not (ev(a, '__t.cur.coins') or {}).get('gp'))
        a.click('#reqBar [data-loot$="|1"]'); a.wait_for_timeout(400)
        cc = ev(a, '__t.cur')
        check('kabul: para ve XP eklendi', cc['coins']['gp'] == 50 and cc['xp'] == 300)
        names_ = [i['name'] for i in cc['inv']]
        check('kabul: eşyalar eklendi', len(cc['inv']) == inv0 + 3 and 'Potion of Healing' in names_ and 'Longsword +1' in names_ and 'Ejder pulu' in names_, names_[-4:])
        pot = next(i for i in cc['inv'] if i['name'] == 'Potion of Healing'); lsw = next(i for i in cc['inv'] if i['name'] == 'Longsword +1')
        check('SRD eşyası tam özellikli (adet, +1 silah)', pot['qty'] == 2 and lsw['kind'] == 'weapon' and lsw['atkB'] == 1)
        a.click('nav button[data-v=gear]'); a.wait_for_timeout(200)
        check('Para ve XP kartı', 'Para ve XP' in a.inner_text('#v-gear') and a.locator('[data-coin=gp]').input_value() == '50')
        a.locator('[data-coin=gp]').fill('45'); a.locator('[data-coin=gp]').dispatch_event('change'); a.wait_for_timeout(100)
        check('para elle düzenlenir', ev(a, '__t.cur.coins.gp') == 45)
        g.wait_for_timeout(1800)
        check('DM kabul edildiğini görüyor', 'kabul etti' in g.inner_text('#dmPanel'))
        a.click('nav button[data-v=sheet]'); a.wait_for_timeout(200)
        a.locator('[data-evundo]').first.click(); a.wait_for_timeout(200)
        cc = ev(a, '__t.cur')
        check('ödül geri alınabilir', len(cc['inv']) == inv0 and cc['coins']['gp'] == 0 and cc['xp'] == 0)
        tap(g, '[data-dmloot=all]'); g.fill('#lc_gp', '7'); g.fill('#lxp', '10'); g.click('[data-m=lootsend]'); a.wait_for_timeout(1500)
        n_pc = len(ev(g, '__t.party') and server.t['party_members'] and [1 for m in server.t['party_members'] if m['code'] == code for _ in (m.get('chars') or [])]) or 1
        ex = [e for e in server.t['dm_events'] if e['kind'] == 'loot'][-1]['payload']
        check('tüm partiye: eşit bölündü', ex['coins'].get('gp', 0) == 7 // n_pc and ex['xp'] == 10 // n_pc, (ex, n_pc))
        a.click('#reqBar [data-loot$="|0"]'); g.wait_for_timeout(1800)
        check('ret: karakter değişmedi', ev(a, '__t.cur.coins.gp') == 0)
        check('DM reddedildiğini görüyor', 'reddetti' in g.inner_text('#dmPanel'))
        tap(g, '[data-dm=lclear]'); g.wait_for_timeout(200)
        check('ödül listesi temizlenir', 'Gönderilen ödüller' not in g.inner_text('#dmPanel'))
        r = server.handle({'op': 'insert', 'me': 'id_alice', 'table': 'dm_events', 'row': {'code': code, 'from_dm': 'id_alice', 'to_user': 'id_dm', 'char_id': 'x', 'kind': 'dmg', 'payload': {'n': 5}}})
        check('DM olmayan olay gönderemez', r.get('error') is not None)
        a.click('nav button[data-v=party]'); a.wait_for_timeout(300)
        g.click('[data-dmtab=dm]') if g.locator('#dmPanel').count()==0 else None

        # 10c. Çoklu DM: her DM'in ayrı paneli
        g.click('[data-dm=addnpc]'); g.fill('#nnName', 'Gizli Ejder'); g.fill('#nnHp', '200'); g.click('[data-m=npcadd]'); g.wait_for_timeout(800)
        a.click('nav button[data-v=sheet]'); a.click('nav button[data-v=party]'); a.wait_for_timeout(500)
        check('oyuncuya “Ek DM ol” seçeneği', 'Ek DM ol' in a.inner_text('#v-party'))
        tap(a, '[data-a=dmclaim]'); a.wait_for_timeout(1500)
        check('ek DM sunucuda kayıtlı (owner değil)', any(d['user_id'] == 'id_alice' and not d['is_owner'] for d in server.t['party_dms']))
        check('ek DM rolü gm', next(r['role'] for r in server.t['party_members'] if r['user_id'] == 'id_alice') == 'gm')
        check('ek DM kendi panelini görüyor', a.locator('#dmPanel').count() == 1)
        check('ek DM kurucunun gizli canavarını görmüyor', 'Gizli Ejder' not in a.inner_text('#dmPanel'))
        check('ek DM sunucudan kurucunun savaşını okuyamaz', all(r['dm'] == 'id_alice' for r in server.handle({'op': 'select', 'me': 'id_alice', 'table': 'dm_combat'})['data']))
        a.click('[data-dm=addnpc]'); a.fill('#nnName', 'Test Kobold'); a.click('[data-m=npcadd]'); a.click('[data-dm=start]'); a.wait_for_timeout(1200)
        g.click('[data-dmtab=party]'); g.wait_for_timeout(1000)
        check('ek DM test savaşı varsayılan olarak gizli', 'Test Kobold' not in g.inner_text('#v-party'))
        a.click('[data-dm=pub]'); a.wait_for_timeout(1500)
        check('görünür yapılınca diğerleri görür', 'Test Kobold' in g.inner_text('#v-party'))
        check('ek DM karakteri partide kalır', 'Testçi' in g.inner_text('#pMembers'))
        g.click('[data-dmtab=dm]'); g.wait_for_timeout(300)
        tap(g, '[data-dmrm="id_alice"]'); g.wait_for_timeout(1500)
        check('kurucu ek DM’i çıkardı', not any(d['user_id'] == 'id_alice' for d in server.t['party_dms']))
        check('çıkarılan DM’in savaş verisi silindi', not any(r['dm'] == 'id_alice' for r in server.t['dm_combat'] + server.t['combat_public']))
        check('kurucunun verisi duruyor', any(r['dm'] == 'id_dm' for r in server.t['dm_combat']))
        a.click('nav button[data-v=sheet]'); a.click('nav button[data-v=party]'); a.wait_for_timeout(1500)
        check('çıkarılan DM’de DM paneli kapandı', a.locator('[data-dmtab=dm]').count() == 0)
        # Oyuncu ol: DM'likten dönüş
        tap(a, '[data-a=dmclaim]'); a.wait_for_timeout(1500)
        check('DM panelinde “Oyuncu ol” görünür', a.locator('#dmPanel [data-a=dmquit]').count() == 1)
        tap(a, '[data-a=dmquit]'); a.click('[data-m=dmquit]'); a.wait_for_timeout(1500)
        check('ek DM “Oyuncu ol” ile oyuncuya döndü', not any(d['user_id'] == 'id_alice' for d in server.t['party_dms']) and a.locator('[data-dmtab=dm]').count() == 0 and 'Ek DM ol' in a.inner_text('#v-party'))
        g.click('[data-dmtab=party]'); g.wait_for_timeout(300)
        check('parti sekmesinde de “Oyuncu ol” var', g.locator('[data-a=dmquit]').count() == 1)
        tap(g, '[data-a=dmquit]'); g.click('[data-m=dmquit]'); g.wait_for_timeout(1500)
        check('kurucu “Oyuncu ol”: parti sahipsiz kaldı', not any(p['code'] == code for p in server.t['parties']) and not any(d['code'] == code for d in server.t['party_dms']))
        check('kurucu oyuncu oldu, rolü player', next(r['role'] for r in server.t['party_members'] if r['user_id'] == 'id_dm') == 'player' and g.locator('[data-dmtab=dm]').count() == 0)
        check('“DM ol” seçeneği geri geldi', g.locator('[data-a=dmclaim]').count() == 1)
        tap(g, '[data-a=dmclaim]'); g.wait_for_timeout(1500)
        check('yeniden DM olundu', any(p['code'] == code and p['dm'] == 'id_dm' for p in server.t['parties']))
        g.click('[data-dmtab=party]'); g.wait_for_timeout(300)
        no_overflow(g, 'DM paneli')
        g.fill('#nBody', 'Test notu'); g.click('[data-a=nadd]'); g.wait_for_timeout(800)
        a.click('nav button[data-v=party]'); a.wait_for_timeout(800)
        check('oyuncu notu görüyor', 'Test notu' in a.inner_text('#v-party'))
        tap(g, '#pMembers [data-kick]'); g.click('[data-m=kickdo]'); g.wait_for_timeout(1500)
        check('üye çıkarıldı (GM)', 'Testçi' not in g.inner_text('#pMembers'))
        a.wait_for_timeout(800)
        check('çıkarılan oyuncunun partisi kapandı', ev(a, '__t.party') is None)
        no_overflow(g, 'parti')

        # 11. Yeniden açılışta veri korunuyor
        hp_before = ev(a, "__t.chars.find(c=>c.name==='Testçi').hp")
        a.wait_for_timeout(900)
        a.reload(); a.wait_for_timeout(800)
        check('yeniden açılışta karakter yerinde', ev(a, "__t.chars.some(c=>c.name==='Testçi')"))
        check('yeniden açılışta HP korundu', ev(a, "__t.chars.find(c=>c.name==='Testçi').hp") == hp_before)

        # 12. Karakter paneli (Modül 1)
        a.click('nav button[data-v=sheet]')
        hs = a.inner_text('#hstats')
        check('panel: PB görünüyor', 'PB +3' in hs.replace('\n', ' '), hs)
        check('panel: pasif algı', 'Pasif Algı' in hs)
        check('panel: büyü DC ve saldırı (Wizard INT 9: DC 10, +2)', 'Büyü DC 10' in hs.replace('\n', ' ') and '+2' in hs, hs)
        check('panel: 6 yetenek skoru', a.locator('#habs button').count() == 6)
        a.click('#habs [data-roll-ab=str]'); a.wait_for_timeout(100)
        check('panel: skora dokununca zar atılır', 'Güç kontrolü' in a.inner_text('#toast'))
        a.click('[data-cond=Poisoned]'); a.wait_for_timeout(100)
        check('panel: aktif durum üstte', 'Poisoned' in a.inner_text('#hstats'))
        a.click('#hstats .hcond'); a.wait_for_timeout(100)
        a.click('[data-cond=Poisoned]')
        check('panel: durum kaldırılınca üstten gider', 'Poisoned' not in a.inner_text('#hstats'))
        a.fill('#hpAmt', '5'); a.click('[data-a=tmp]')
        check('panel: geçici HP gösterilir', '+5 geçici' in a.inner_text('#vitals'))
        check('sayfada eski Yetenekler kartı yok (tekrar yok)', 'Yetenekler' not in a.inner_text('#v-sheet'))
        no_overflow(a, 'karakter paneli')

        # 13. Durum etkileri (otomatik)
        a.click('nav button[data-v=sheet]')
        def toast_after(sel):
            tap(a, sel); a.wait_for_timeout(120); return a.inner_text('#toast')
        a.click('[data-cond=Poisoned]')
        t = toast_after('#habs [data-roll-ab=str]')
        check('Poisoned: check’te dezavantaj', 'dezavantaj' in t and 'Poisoned' in t, t)
        a.click('[data-cond=Invisible]')
        a.click('nav button[data-v=gear]')
        t = toast_after('#v-gear [data-rk=attack]')
        check('Invisible + Poisoned: saldırıda birbirini götürür', 'birbirini götürdü' in t, t)
        a.click('nav button[data-v=sheet]')
        a.click('[data-cond=Invisible]'); a.click('[data-cond=Poisoned]')
        a.click('[data-cond=Paralyzed]')
        t = toast_after('[data-roll-save=dex]')
        check('Paralyzed: DEX save otomatik başarısız', 'Otomatik başarısız' in t and '✗' in t, t)
        t = toast_after('[data-roll-save=wis]')
        check('Paralyzed: WIS save normal', 'Otomatik' not in t, t)
        check('Paralyzed: hız 0', '0 ft' in a.inner_text('#vitals'))
        a.click('[data-cond=Paralyzed]')
        check('durum kalkınca hız geri gelir', '30 ft' in a.inner_text('#vitals'))
        tap(a, '[data-exh="1"]'); tap(a, '[data-exh="1"]')
        check('Exhaustion 2: hız yarıya', '15 ft' in a.inner_text('#vitals'))
        t = toast_after('#habs [data-roll-ab=dex]')
        check('Exhaustion 1+: check’te dezavantaj', 'Exhaustion' in t and 'dezavantaj' in t, t)
        tap(a, '[data-exh="1"]'); tap(a, '[data-exh="1"]')
        check('Exhaustion 4: maks HP yarıya', ev(a, '__t.hpMax(__t.cur)') == 31)
        check('üst panelde Exhaustion etiketi', 'Exhaustion 4' in a.inner_text('#hstats'))
        a.click('[data-a=long]')
        check('uzun dinlenme Exhaustion’ı 1 azaltır', ev(a, '__t.cur.exh') == 3)
        for _ in range(3): tap(a, '[data-exh="-1"]')
        check('Exhaustion sıfırlandı, HP normale döner', ev(a, '__t.hpMax(__t.cur)') == 62)

        # 14. Concentration + ölüm save'leri
        def hit(n, kind='dmg'):
            a.fill('#hpAmt', str(n)); a.click(f'[data-a={kind}]'); a.wait_for_timeout(120)
        tap(a, '[data-a=ccnew]'); a.fill('#ccN', 'Bless'); a.click('[data-m=ccset]')
        check('concentration başladı, üstte görünür', ev(a, '__t.cur.conc') == 'Bless' and 'Conc: Bless' in a.inner_text('#hstats'))
        hit(30)
        check('hasarda CON save istendi (DC 15)', a.locator('#reqBar [data-lreq]').count() == 1 and 'DC 15' in a.inner_text('#reqBar'))
        a.click('#reqBar [data-lreq]'); a.wait_for_timeout(150)
        check('CON save atıldı', 'DC 15' in a.inner_text('#toast') and a.locator('#reqBar').count() == 0)
        tap(a, '[data-a=ccnew]') if not ev(a, '__t.cur.conc') else None
        if not ev(a, '__t.cur.conc'): a.fill('#ccN', 'Bless'); a.click('[data-m=ccset]')
        a.click('[data-cond=Stunned]')
        check('Stunned concentration’ı bozar', ev(a, '__t.cur.conc') == '')
        a.click('[data-cond=Stunned]')
        tap(a, '[data-a=ccnew]'); a.fill('#ccN', 'Haste'); a.click('[data-m=ccset]')
        hit(40)
        cc = ev(a, '__t.cur')
        check('0 HP: bilinçsiz, concentration bitti', cc['hp'] == 0 and 'Unconscious' in cc['conds'] and cc['conc'] == '' and a.locator('#reqBar').count() == 0)
        check('ölüm save kartı görünür', 'Ölüm save’leri' in a.inner_text('#v-sheet'))
        hit(5)
        check('0 HP’de hasar = 1 başarısız', ev(a, '__t.cur.df') == 1)
        tap(a, '[data-a=dsroll]'); a.wait_for_timeout(100)
        cc = ev(a, '__t.cur')
        check('ölüm save’i atıldı', cc['hp'] == 1 or cc['ds'] + cc['df'] >= 2, (cc['hp'], cc['ds'], cc['df']))
        hit(10, 'heal')
        cc = ev(a, '__t.cur')
        check('iyileşince bilinç geri gelir, sayaçlar sıfır', cc['hp'] >= 10 and 'Unconscious' not in cc['conds'] and cc['ds'] == 0 and cc['df'] == 0)
        hp = ev(a, '__t.cur.hp'); hit(hp + 62)
        check('büyük hasar: anında ölüm', ev(a, '__t.cur.df') == 3 and 'Öldü' in a.inner_text('#v-sheet'))
        hit(62, 'heal')
        check('iyileştirmeyle sıfırlandı', ev(a, '__t.cur.hp') == 62 and ev(a, '__t.cur.df') == 0)

        # 15. Şifre kurtarma
        check('kurtarma kodu sunucuda', server.recovery.get('alice@oyuncu.karakterdefteri.app') == alice_rc.replace('-', ''))
        a.click('#saveSt'); a.wait_for_timeout(100)
        a.click('#modalIn [data-a=pwch]'); a.fill('#pwA', 'yeni1234'); a.fill('#pwB', 'yeni1234'); a.click('[data-m=pwdo]'); a.wait_for_timeout(200)
        check('şifre değiştirildi', server.users['alice@oyuncu.karakterdefteri.app']['pw'] == 'yeni1234')
        a.click('#saveSt'); a.click('#modalIn [data-a=fbout]'); a.wait_for_timeout(300)
        a.click('#saveSt'); a.click('#modalIn [data-a=fbin]'); a.fill('#auU', 'alice'); a.click('[data-m=aufg]')
        a.fill('#fgC', 'YANLIS-KOD-1234-5678'); a.fill('#fgP', 'kurtar99'); a.click('[data-m=fgdo]'); a.wait_for_timeout(200)
        check('yanlış kod reddedildi', 'yanlış' in a.inner_text('#fgMsg'))
        a.fill('#fgC', alice_rc.lower()); a.click('[data-m=fgdo]'); a.wait_for_timeout(600)
        check('doğru kodla şifre sıfırlandı ve giriş yapıldı', server.users['alice@oyuncu.karakterdefteri.app']['pw'] == 'kurtar99' and ev(a, '!!document.querySelector("#rcCode")'))
        new_rc = a.inner_text('#rcCode').strip(); a.click('#modalIn [data-m=close]')
        check('eski kod geçersiz, yeni kod verildi', new_rc != alice_rc and server.recovery.get('alice@oyuncu.karakterdefteri.app') == new_rc.replace('-', ''))

        check('konsol/sayfa hatası yok', not errors, '; '.join(errors[:5]))
        br.close()

    width = max(len(n) for n, _, _ in results)
    fails = [r for r in results if not r[1]]
    for n, ok, d in results:
        print(('GEÇTİ ' if ok else 'KALDI ') + n.ljust(width) + (('  → ' + str(d)) if (not ok and d != '') else ''))
    print(f'\n{len(results) - len(fails)}/{len(results)} test geçti')
    sys.exit(1 if fails else 0)

if __name__ == '__main__':
    main()
