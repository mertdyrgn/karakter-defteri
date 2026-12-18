# Karakter Defteri — Geliştirme Planı

Bu belge, kapsamlı geliştirme isteğinin (D&D Character Sheet – Kapsamlı Geliştirme) mevcut sisteme nasıl ve hangi sırayla ekleneceğini tanımlar. Kural: **her modül küçük, bağımsız ve test edilebilir; bir sonraki modüle ancak regresyon testleri geçince geçilir.**

## 1. Mevcut sistemin analizi (2026-12-15)

**Yapı.** Tek dosya `index.html` (~225 KB, ~1.200 satır; ~106 fonksiyon). Dış kütüphane yalnızca Supabase JS (CDN) ve Google Fonts. Tüm kod tek bir `<script>` bloğunda, global kapsamı kirletmeden.

**Veri modeli (karakter nesnesi, `v:2`).** `id, name, race, bg, classes[{c,l,s,sn}], base{6}, asi{6}, skills{k:0|1|2}, hpOv, hp, temp, hd{class:kullanılan}, slots[9], pact, arc[], res{}, prep{class:[]}, cants{class:[]}, infKnown[], infused[], inv[], conds[], ds, df, misc{ac,init,speed}, firearms, mageArmor, notes, tools, lang, elixirs[], choices{}, spellCfg{}, img, upd, sample`.
Eşya: `id, kind(weapon|armor|shield|magic|gear|custom), name, ref, qty, eq, att, reqAtt, acB, svB, spB, atkB, dmgB, setAb, addAb, chMax, chUsed, abil, profOv, mi, src, desc`.
Eski (v1, tek sınıf Artificer) kayıtlar `migrate()` ile v2'ye çevriliyor.

**Kayıt.** localStorage + IndexedDB (cihaz), Supabase `characters` tablosu (hesap), `.json` yedek dosyası. Birleştirme karakter başına `upd` zaman damgasıyla (yeni olan kazanır), silinenler `dels` listesiyle.

**Supabase.** `characters` (sahip okur/yazar), `party_members` (aynı partidekiler okur; herkes kendi satırını yazar; aynı partideki herkes silebilir), `party_notes` (aynı parti okur/yazar). Yardımcı: `private.my_party_code()`. Realtime: `party_members`, `party_notes`. Giriş: kullanıcı adı + şifre.

**Mevcut özellikler.** 13 sınıf (12 SRD + Artificer) ve alt sınıflar (SRD + Valor, Grave, Shepherd, 4 Artificer), multiclass ve 2014 multiclass slot tablosu, Pact Magic, sınıf kaynakları, sınıf seçimleri (Fighting Style, Invocations, Metamagic…), infusion'lar, büyü listeleri (yalnızca isim), envanter + SRD büyülü eşya kataloğu (267), attunement bölümü, kitaplık (özel içerik + JSON içe aktarma), ateşli silahlar, zar atıcı, kısa/uzun dinlenme, ölüm save'leri, durumlar (yalnızca etiket), karakter resmi, parti modu (canlı kart, özet, toplu inisiyatif, notlar, üye çıkarma).

**Belgede var sayılıp aslında olmayanlar.** Feat sistemi (yalnızca not alanı), exhaustion seviyeleri, concentration takibi, büyü ayrıntıları (süre, menzil vb.), ekipman slotları, para birimi. Bunlar plana *yeni* olarak alındı.

**Bilinen kısıtlar.** Parti rolü (GM/oyuncu) şu an kişinin kendi beyanı; gerçek DM yetkisi için parti sahibi kaydı gerekir (Modül 11). Telifli içerik (ör. Griffon's Saddlebag metinleri, SRD dışı büyü açıklamaları) veritabanına doldurulmaz; kaynak etiketi ve kullanıcının kendi girdiği içerik desteklenir.

## 2. Tasarım ilkeleri

- Ana ekran sade kalır; ileri özellikler açılır panellerde ya da ayrı görünümlerde.
- Alt menü en fazla 6 sekme. Yeni bölümler mevcut sekmelerin içine ya da "Daha fazla" altına girer.
- Mevcut renkler, yazı tipleri ve kart düzeni korunur; yalnızca iyileştirilir.
- Her otomatik hesap, hangi kurala/kaynağa dayandığını küçük bir notla belirtir.
- Bozuk ya da eksik veri için güvenli varsayılanlar; eski kayıtlar hep yüklenir.

## 3. Modüller (uygulama sırası)

Her modülde: veri modeli değişikliği (varsa geriye uyumlu), arayüz, test, yayın.

| # | Modül | İçerik | Veri modeli | Risk |
|---|---|---|---|---|
| 0 | Güvenlik ağı | Depoya otomatik regresyon testi (Playwright + sahte Supabase); her modülden sonra çalıştırılır | yok | düşük |
| 1 | Karakter paneli | Üst özet: HP/temp, AC, inisiyatif, hız, PB, pasif algı, büyü DC/saldırı; yetenek skorları kompakt; aktif durum ikonları | yok | düşük |
| 2 | Durum ve etki yöneticisi | 15 resmi durum + exhaustion seviyesi; özel buff/debuff (isim, açıklama, kaynak, tur sayacı, concentration, bitir) | `conds` → `effects[]` (göç) | orta |
| 3 | Combat Mode | Ayrı sade savaş görünümü: HP/temp, AC, inisiyatif, hareket, action/bonus/reaction işaretleri, ölüm save'leri, concentration, slotlar, kaynaklar, durumlar; saldırı seç → bonus dökümü → zar → hasar | `combat{}` (tur, eylemler) | orta |
| 4 | Ekipman yönetimi | Slotlar (Main/Off hand, Armor, Shield, Head, Neck, Cloak, Ring×2, Gloves, Boots, Belt, Other), takılı/taşınan ayrımı, çakışma uyarıları; kompakt görünüm + detay paneli | eşyaya `slot` (otomatik atanır) | orta |
| 5 | Büyü yönetimi | SRD büyü meta verisi (süre, menzil, bileşen, süre, concentration, ritual); kategoriler; cantrip slot harcamaz; detayda kullanıcı notu + SRD bağlantısı | büyü notları `spellNotes{}` | orta |
| 6 | Level-up yöneticisi + Feat sistemi | Rehberli seviye atlama: HP (zar/ortalama), yeni özellikler, ASI veya feat, yeni büyü/cantrip sayıları, eksik seçim uyarısı; feat'ler (SRD + kullanıcı tanımlı, isteğe bağlı skor artışı) | `feats[]`, `history[]` | yüksek |
| 7 | Yoldaşlar | Steel Defender, Homunculus, Eldritch Cannon, Familiar (SRD formlar), Find Steed, özel yaratık; kurala göre hesaplanan HP/AC/saldırı; kullanım ve notlar | `companions[]` | orta |
| 8 | Araçlar | Gelişmiş zar (formül, avantaj), taşıma kapasitesi, para + çevirici, görev günlüğü, oturum geçmişi, yazdırılabilir karakter (PDF) | `coins{}`, `quests[]`, `log[]` | düşük |
| 9 | Büyülü eşya veritabanı | Kaynak kategorisi (Official / Partnered / Homebrew), attunement ve kaynak filtresi, detay paneli, crafting bilgisi | kitaplık öğesine `cat` | düşük |
| 10 | Crafting atölyesi | Projeler: eşya, yöntem (DMG 2014 / Xanathar's / DM özel kuralı), süre, maliyet, malzeme, alet, ilerleme, tamamlayınca envantere aktarma | `crafting[]` | orta |
| 11 | DM paneli | Parti sahibi = gerçek GM (sunucu tarafında); inisiyatif takibi, karşılaşmalar, canavar/NPC kayıtları, ganimet, oturum notları; GM oyuncu verisini değiştiremez | yeni tablolar: `parties`, `dm_encounters`, `dm_records` (RLS) | yüksek |

### Modül 11 ayrıntısı (kullanıcı seçimi: dördü de, 2026-12-15)

DM paneli dört alt modüle bölündü; her biri ayrı yayınlanır ve test edilir. İlke: DM oyuncu karakterine doğrudan yazamaz; verdiği her şeyi oyuncu onaylar.

| # | Alt modül | İçerik | Veri modeli |
|---|---|---|---|
| 11a | DM temeli + inisiyatif | Parti sahibi = DM (sunucu tarafında, mevcut partiler korunur); Parti içinde yalnız DM'e görünen DM görünümü; inisiyatif (oyuncular otomatik, canavar/NPC eklenir), tur sayacı, canavar hasar/iyileşme/durum; oyuncular sırayı ve canavarların yaklaşık durumunu görür | `parties(code, dm)`, `dm_combat(code, state)` (DM yazar, parti okur — tam HP yalnız DM'e) |
| 11b | Zar isteği + DM gizli zarı | (1) DM istek gönderir (skill/save/check); oyuncu kendi bonusuyla tek dokunuşla atar; sonuçlar DM'e sıralı. (2) Gizli zar: DM, paylaşılan karakter verisinden bonusları hesaplayıp kendi ekranında atar; oyuncuya bildirim gitmez; tek karakter ya da tüm parti, avantaj/dezavantaj, DC'ye göre geçti/kaldı | `roll_requests`, `roll_results` (RLS); gizli zar veritabanı gerektirmez (isteğe bağlı DM günlüğü `dm_records`) |
| 11c | Ganimet ve ödül | DM eşya (katalog/serbest), altın, XP gönderir; oyuncu kabul edince envantere/paraya işlenir; ganimet geçmişi | `loot_offers` (RLS); karaktere `coins{}` |
| 11e | Özel mesajlar | DM → bir ya da birkaç oyuncu; oyuncu → yalnız DM; bildirim, okunmamış sayacı, kalıcı geçmiş; mesajı yalnız gönderen ve alıcı görür | `party_messages(code, from, to, body)` (RLS: gönderen veya alıcı okur) |
| 11d | Hazırlık ve notlar | Kayıtlı karşılaşmalar → tek dokunuşla inisiyatife; zorluk tahmini (DMG 2014 XP eşikleri); NPC defteri; DM'e özel notlar | `dm_records` (yalnız DM okur/yazar) |

**Gezinme (Modül 3 ve 8 ile birlikte).** Alt menü: *Karakter* (sayfa + Combat Mode düğmesi), *Büyü*, *Eşya* (ekipman, envanter, attunement, infusion, crafting, eşya veritabanı), *Parti* (parti, notlar, GM için DM paneli), *Daha fazla* (yoldaşlar, araçlar, kitaplık, sınıf rehberi). Bu geçiş ayrı ve geri alınabilir bir adım olarak yapılır.

## Durum

- Modül 0 (güvenlik ağı) — tamamlandı.
- Modül 1 (karakter paneli) — tamamlandı.
- Modül 11a (DM temeli + inisiyatif) — tamamlandı.
- 11a eki: çoklu DM — bir partide birden çok DM; her DM'in paneli ve savaşı ayrı; ek DM'in savaşı varsayılan olarak oyunculara gizli; kurucu ek DM'leri çıkarabilir; DM'likten/partiden çıkanın DM verisi silinir. Test ortamı merkezi sahte sunucuya (`tests/mock_server.py`) taşındı; sekmeler arası localStorage gecikmesinin yol açtığı sahte hatalar giderildi.
- Durum etkileri (adım A) — 2014 kurallarıyla durumlar zarlara otomatik etki eder (Poisoned → saldırı/kontrol dezavantajı, Paralyzed/Stunned → STR/DEX save otomatik başarısız, Restrained → hız 0 vb.); Exhaustion 0–6 seviye; avantaj+dezavantaj birbirini götürür.
- DM → oyuncu (adım B) — hasar, iyileştirme, geçici HP, durum ver/kaldır, exhaustion ±; tek karaktere veya tüm partiye; oyuncunun sayfasında DM günlüğü ve geri al.
- Modül 11b (adım C) — DM gizli zarı (oyuncuya hiçbir şey gitmez; oyuncunun durumları hesaba katılır) ve oyuncudan zar isteği (oyuncuda alt çubuk → tek dokunuşla atar, sonuç DM'e döner). DC yalnız DM cihazında kalır, oyuncuya gönderilmez.
- Modül 11c (ganimet) — DM tek oyuncuya ya da tüm partiye para (cp/sp/ep/gp/pp), XP ve eşya gönderir; tüm partiye gönderimde para/XP eşit bölünebilir. Oyuncu kabul etmeden karaktere dokunulmaz; kabul edilen ödül geri alınabilir. SRD eşya adları ve DM kitaplığı eşyaları tam özellikle gider. Eşya sekmesine “Para ve XP” kartı eklendi.
- “Oyuncu ol” — her DM (kurucu dahil) hem parti sekmesinden hem DM panelinden oyuncuya dönebilir; DM verisi silinir, parti sahipsiz kalırsa “DM ol” yeniden çıkar.
- Parti adı — kurarken ya da sonradan; partideki herkes değiştirebilir.
- Concentration + ölüm save'leri — hasarda otomatik CON save isteği (DC max(10, hasar/2)); Incapacitated/0 HP bozar; 0 HP'de Unconscious, sırası gelince ölüm save'i isteği, büyük hasarda anında ölüm, 0 HP'de hasar = başarısız save.
- Şifre kurtarma — yeni hesapta tek kullanımlık kurtarma kodu; giriş ekranında "Şifremi unuttum"; hesapta şifre değiştir / yeni kod.
- Modül 11d — DM hazırlığı hesapta (karşılaşmalar + 2014 DMG zorluk hesabı, NPC defteri, DM notları, zar/ödül geçmişi); sadece o DM görür.
- Modül 11e — DM ↔ oyuncu özel mesajları (oyuncular kendi aralarında yazışamaz).
- Oturum günlüğü — DM'den gelen hasar/iyileştirme/durum, ödüller, savaş başlangıç/bitiş, 0 HP, ölüm, concentration, seviye atlama; güne göre gruplu.
- Telefon uygulaması — manifest + service worker + ikonlar; iPhone (Safari → Ana Ekrana Ekle) ve Android (Chrome → Uygulamayı yükle); internetsiz açılış.
- Modül 6 (kısmi) — rehberli seviye atlama: sınıf / multiclass (şart kontrolü), HP ortalama/zar/elle (zarlar kaydedilir), yeni özellikler, alt sınıf, ASI ya da feat, büyü yuvası farkı, geri alma.
- Savaş paketi (Modül 2–3) — süreli etkiler (Bless, Shield of Faith… zar/AC bonusları otomatik, savaş turunda süre azalır), büyü yapma penceresi (slot/pact seçimi, upcast, ritual, concentration, DC ve saldırı), kısa dinlenme sihirbazı (hit die tek tek), savaş modu ekranı (HP, AC, aksiyon takibi, saldırılar, hazır büyüler, kaynaklar).
- Parti paketi — ortak çanta (eşya ve para; alma işlemi atomik, “payımı al”), DM’in görsel/mektup paylaşımı, sonraki oturum + katılım + .ics takvim, ortak zar geçmişi (kapatılabilir).
- Karakter paketi (Modül 4, 7, 8, 10) — kuşanılanlar kartı (el/yüzük uyarıları, tek zırh/kalkan), yardımcılar (Steel Defender, familiar, binek hazırları), yazdırılabilir karakter kâğıdı (PDF), alet yeterlilikleri + expertise, üretim projeleri (PHB: günde 5 gp).
- SRD 5.1 verisi (CC-BY-4.0) — srd/spells.json (319 büyü), srd/monsters.json (334 canavar), srd/ref.json (büyülü eşya, ekipman, sınıf/ırk özellikleri, feat, background, durumlar, kurallar); gerektiğinde yüklenir. Kitaplık’ta SRD başvuru araması, büyü adına dokununca açıklama, DM’de canavar adı yazınca AC/HP/CR/inisiyatif dolması, savaşta stat bloğu ve canavar saldırı zarları. Lisans notu: srd/KAYNAK.txt ve başvuru kartı.
- 2026-12-17 paketi — büyü notları (karaktere özel, büyü yaparken görünür); taşıma kapasitesi (SRD ağırlıkları, STR×15, paralar, isteğe bağlı variant kural: hız −10/−20 ve dezavantaj); Modül 9: kitaplıkta Resmi / Partnered / Homebrew kategorisi ve attunement filtresi; Inspiration (DM ★ ile gönderir, oyuncu kabul eder, sonraki d20’de avantaj); oturum özeti (günlükten, kopyala / parti notlarına ekle); sürüm geçmişi (cihazda karakter başına son 15 hal, silinen karakteri geri getirme).
- Bildirimler (Web Push) — Kayıt penceresinden açılır; DM zar isteyince, ödül gönderince ya da özel mesaj gelince uygulama kapalıyken de bildirim. Sunucu: `supabase/functions/push` (VAPID anahtarı ilk çağrıda üretilip `push_keys`’te saklanır), `push_subs` (kullanıcı yalnız kendi aboneliğini görür/siler; kayıt `push_register` RPC ile), `private.push_notify` tetikleyicisi (pg_net). Şifreleme testi: `tests/webpush_check.py`. iPhone’da yalnız ana ekrana eklenmiş uygulamada (iOS 16.4+).
- 2026-12-18 — DM panelinde pasif değerler tablosu (Algı, Sezgi, Araştırma, karanlıkta görüş); DM hızlı üretici (ırka göre isim, NPC özelliği, han adı → NPC defterine ekle); hesapsız cihazda 30 gün yedeksiz kalınca yedek hatırlatıcı; görünüm seçimi (telefona göre / açık / koyu).
- 2026-12-18 — XP sistemi arayüzden kaldırıldı (grup milestone kullanıyor; eski kayıtlardaki xp verisi silinmedi, sadece gösterilmiyor; karşılaşma zorluğu 2014 DMG hesabıyla içeride hesaplanmaya devam ediyor). DM panelinde Milestone: partideki her karakter için “Seviye atla” isteği (oyuncu rehberli seviye atlamayı kendisi yapar); “Geri al” atlayanları eski seviyesine döndürür, atlamayanların isteğini kaldırır. Olaylar dm_events ‘loot’ türüyle taşınır (payload ms / ms_undo), veritabanı değişikliği gerekmez.
- 2026-12-18 (2) — DM’den toplu kısa/uzun dinlenme (oyuncu “Dinlen” ya da “Atla”); karakter sayfasında eksik seçimler kartı (alt sınıf, cantrip, bilinen büyü, invocation/metamagic/fighting style); mühimmat takibi (ammo silahla saldırınca azalır, savaştan sonra yarısı toplanır); karakter kimliği (görünüş, kişilik, ideal, bağ, kusur, hikâye — partide paylaşılır, notlar özel kalır); hazırlanan büyü listeleri; sıra gelince ve yeni istekte titreşim (Kayıt → Titreşim).
- 2026-12-18 (3) — Seviye atlamayı geri alma artık sadece o seviyenin getirdiklerini geri alır (sınıf seviyesi, kazanılan HP, ASI/feat, alt sınıf; `lvLast`), sonradan yapılan değişiklikler korunur (eski kayıtlarda anlık görüntüye düşer). Sürüm geçmişi hesapla girişte son 5 hal `_hist` satırına da yazılır. Kısa dinlenmede Arcane Recovery / Natural Recovery seçimi. Wild Shape (SRD hayvanları, 2014 CR/uçma/yüzme sınırı; form HP’si ayrı, artan hasar druide geçer). DM dükkânı: 6 tür (demirci, okçu, simyacı, genel, büyü, tapınak), her üretimde rastgele eşya ve miktar, sabit fiyat (SRD; büyülü eşyalar ev fiyatı); oyuncu kendi parasıyla alır, stok DM’de günlükten düşer. Zaman ve hava: gün, gün içi saat, mevsim, rastgele hava (oyun etkisi notuyla); toplu uzun dinlenme bir gün ilerletir. Sıramı bitirdim: oyuncu bildirir, DM’de sıra kendiliğinden geçer. Dükkân/zaman combat_public durumuyla, sıra ve satın alma party_log ile taşınır; veritabanı değişikliği yok.
- 2026-12-18 (4) — Ekipman › Ekle’de “Mühimmat” düğmesi: Arrows, Crossbow Bolts, Sling Bullets, Blowgun Needles, Bullets (Renaissance/Modern); aynı türün üstüne eklenir. Silahtaki “mühimmat yok” etiketi doğru mühimmatı seçili açar. Ateşli silah artık Sling Bullets’ı mermi saymaz.
- 2026-12-18 (5) — Katlanır bölümler: her sayfadaki kartlar başlığa basınca açılır/kapanır (▸/▾). Varsayılan: sayfanın ilk kartı açık, diğerleri kapalı; durum cihazda hatırlanır (`kd_folds`). Ayarlar’da “Bölümler: Kapalı başlasın / Hep açık” (`kd_fold`). Uyarı kartları (Yedek zamanı, Eksik seçimler, Savaş, Zar sonuçları, Parti modu) katlanmaz. Testler eski kontroller için “Hep açık” modunda başlar; katlama ayrı bölümde test edilir.
- 2026-12-18 (6) — Irk özellikleri tek tek listelenir (`RTRAITS`) ve mekanikleri otomatik: Halfling Lucky (doğal 1 yeniden), Brave, Dwarven/Stout Resilience, Fey Ancestry (charm avantaj, büyülü uykuya bağışık), Gnome Cunning (büyüye karşı), Keen Senses/Menacing (skill yeterliliği, `raceSk`), Relentless Endurance (1/uzun dinlenme, kaynaklarda), Savage Attacks (kritik), Dragonborn Breath Weapon kaynağı, Drow Sunlight Sensitivity. Sınıf/etki: Danger Sense, Aura of Protection (+CHA save), Aura of Courage, Purity of Body, Nature’s Ward, Mindless Rage, Rage/Enlarge/Reduce/Haste/Heroism. DM zarında “Ne için?” (Zehir, Korku, Charm, Büyü, Uyku, Paralysis, Hastalık, Güneş ışığı) + “Kaynak büyülü”; kimin neyi otomatik aldığı önizlenir, bağışıklar “bağışık” görünür. Kurtarma kartında otomatik avantaj notu. Eski zar istekleri (why yok) aynen çalışır.
- 2026-12-18 (7) — Variant Human 1. seviye feat’i: Eksik seçimler ve Özellikler kartında “Feat seç” (feat `src:'race'`, seviye atlamada aynı listeden öneri `featDL`). Dissonant Whispers bard 1. seviye listesine eklendi; SRD dışı olduğu için kısa Türkçe özet `SP_SUM`’da.

## 4. Doğrulama

Her modülden sonra `tests/regression.py` çalıştırılır. Kapsam: ilk açılış, karakter oluşturma/düzenleme, multiclass hesapları (HP, AC, saldırı, save DC), büyü slotları, attunement, eşya kataloğu, kitaplık, JSON yedek/geri yükleme, eski (v1) kayıt göçü, hesap girişi, parti (kurma, katılma, canlı güncelleme, not, çıkarma), konsol hataları, 390 px mobil görünüm. Supabase kuralları gerçek veritabanında, geri alınan işlemlerle test edilir.

## 5. Kaynak politikası

Varsayılan D&D 5e 2014; 2024 kuralları karıştırılmaz. Resmi açık içerik SRD 5.1'den gelir; SRD dışı resmi içerik (Artificer, bazı alt sınıflar) kısa, kendi sözlerimizle özetlenir. Partnered (ör. Griffon's Saddlebag) ve homebrew içerik kullanıcı tarafından girilir ve kaynak etiketi taşır. DM'in özel kuralları resmi kurallardan ayrı alanlarda tutulur.
