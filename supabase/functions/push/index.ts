// Karakter Defteri — uygulama kapalıyken bildirim (Web Push).
// GET  → { pub }  : tarayıcının abone olacağı VAPID açık anahtarı.
// POST { table, id } : veritabanı tetikleyicisi (private.push_notify) çağırır. Gövdeye güvenilmez:
//   satır sunucu anahtarıyla yeniden okunur, yalnız son 10 dakikadaki ve daha önce bildirilmemiş satırlar gönderilir.
// Bildirimler: DM'den zar isteği ve ödül (dm_events: roll, loot), DM ↔ oyuncu özel mesajı (party_msgs).
import { createClient } from 'npm:@supabase/supabase-js@2';
import { vapidNew, sendPush } from './webpush.js';

const cors = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
};
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...cors, 'Content-Type': 'application/json' } });
const sb = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
const SUBJECT = 'https://mertdyrgn.github.io/karakter-defteri/';
const COIN = ['pp', 'gp', 'ep', 'sp', 'cp'];

let KEY: { jwk: JsonWebKey; pub: string } | null = null;
async function vapid() {
  if (KEY) return KEY;
  let { data } = await sb.from('push_keys').select('jwk,pub').eq('id', 1).maybeSingle();
  if (!data) {
    const k = await vapidNew();
    await sb.from('push_keys').upsert({ id: 1, jwk: k.jwk, pub: k.pub }, { onConflict: 'id', ignoreDuplicates: true });
    ({ data } = await sb.from('push_keys').select('jwk,pub').eq('id', 1).single());
  }
  KEY = data as { jwk: JsonWebKey; pub: string };
  return KEY;
}

function lootText(p: Record<string, any>) {
  const a: string[] = [];
  if (p.insp) a.push('★ Inspiration');
  const c = p.coins || {};
  COIN.forEach((k) => { if (+c[k]) a.push(+c[k] + ' ' + k); });
  (Array.isArray(p.items) ? p.items : []).forEach((x: any) => a.push(String(x.n || x.mi || 'eşya') + (+x.q > 1 ? ' ×' + x.q : '')));
  return a.join(', ') || 'ödül';
}

async function memberName(code: string, user: string) {
  const { data } = await sb.from('party_members').select('name').eq('code', code).eq('user_id', user).maybeSingle();
  return data && data.name ? String(data.name) : '';
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  try {
    if (req.method === 'GET') return json({ pub: (await vapid()).pub });
    if (req.method !== 'POST') return json({ error: 'method' }, 405);
    const { table, id } = await req.json().catch(() => ({}));
    if (!['dm_events', 'party_msgs'].includes(table) || typeof id !== 'string' || id.length > 64) return json({ error: 'bad' }, 400);
    const { data: row } = await sb.from(table).select('*').eq('id', id).maybeSingle();
    if (!row) return json({ skip: 'yok' });
    if (Date.now() - new Date(row.created_at).getTime() > 10 * 60e3) return json({ skip: 'eski' });
    const { error: dup } = await sb.from('push_sent').insert({ ev: table + ':' + id });
    if (dup) return json({ skip: 'gönderildi' });

    let to = row.to_user as string, t = '', b = '', tag = '';
    if (table === 'dm_events') {
      const p = row.payload || {}, dm = (await memberName(row.code, row.from_dm)) || 'DM';
      if (row.kind === 'roll') { t = dm + ' zar istiyor'; b = String(p.label || 'Zar') + (+p.adv === 1 ? ' · avantaj' : +p.adv === -1 ? ' · dezavantaj' : ''); tag = 'roll'; }
      else if (row.kind === 'loot' && p.ms_undo) return json({ skip: 'geri alma' });
      else if (row.kind === 'loot' && p.rest) { t = dm + ': ' + (p.rest === 'long' ? 'uzun' : 'kısa') + ' dinlenme'; b = 'Dinlenmek için uygulamayı aç'; tag = 'rest'; }
      else if (row.kind === 'loot' && p.ms) { t = dm + ': milestone!'; b = 'Seviye atlama zamanı — uygulamayı aç'; tag = 'ms'; }
      else if (row.kind === 'loot') { t = dm + ' ödül gönderdi'; b = lootText(p) + (p.note && p.note !== 'Inspiration' ? ' · ' + String(p.note) : ''); tag = 'loot-' + id; }
      else return json({ skip: 'tür' });
    } else {
      const from = (await memberName(row.code, row.from_user)) || 'Partiden biri';
      t = from + ' sana yazdı'; b = String(row.body || '').slice(0, 140); tag = 'msg-' + row.from_user;
    }
    const { data: subs } = await sb.from('push_subs').select('endpoint,sub').eq('user_id', to);
    if (!subs || !subs.length) return json({ sent: 0 });
    const key = await vapid(), msg = JSON.stringify({ t, b, tag, u: './#party' });
    let sent = 0;
    for (const s of subs) {
      try {
        const st = await sendPush(s.sub, msg, key, SUBJECT);
        if (st === 404 || st === 410) await sb.from('push_subs').delete().eq('endpoint', s.endpoint);
        else if (st < 300) sent++;
      } catch (_) { /* tek abonelik hatası diğerlerini durdurmaz */ }
    }
    if (Math.random() < 0.05) await sb.from('push_sent').delete().lt('at', new Date(Date.now() - 2 * 864e5).toISOString());
    return json({ sent });
  } catch (e) {
    return json({ error: String(e && (e as Error).message || e) }, 500);
  }
});
