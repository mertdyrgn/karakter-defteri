-- Karakter Defteri — Supabase şeması (projede uygulandı)
create table public.characters (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  id text not null check (char_length(id) between 1 and 64),
  data jsonb not null,
  upd bigint not null default 0,
  updated_at timestamptz not null default now(),
  primary key (user_id, id)
);
alter table public.characters enable row level security;
create policy "own characters select" on public.characters for select to authenticated using (user_id = (select auth.uid()));
create policy "own characters insert" on public.characters for insert to authenticated with check (user_id = (select auth.uid()));
create policy "own characters update" on public.characters for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "own characters delete" on public.characters for delete to authenticated using (user_id = (select auth.uid()));

create table public.party_members (
  user_id uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  code text not null check (code ~ '^[A-Z0-9]{6}$'),
  role text not null default 'player' check (role in ('player','gm')),
  name text not null default '' check (char_length(name) <= 40),
  chars jsonb not null default '[]'::jsonb,
  at bigint not null default 0,
  updated_at timestamptz not null default now()
);
create index party_members_code_idx on public.party_members (code);
alter table public.party_members enable row level security;

create schema if not exists private;
revoke all on schema private from public, anon;
grant usage on schema private to authenticated;
create or replace function private.my_party_code() returns text
language sql stable security definer set search_path = '' as $$
  select code from public.party_members where user_id = (select auth.uid())
$$;
revoke all on function private.my_party_code() from public, anon;
grant execute on function private.my_party_code() to authenticated;

create policy "party read same party" on public.party_members for select to authenticated
  using (user_id = (select auth.uid()) or code = (select private.my_party_code()));
create policy "party insert own" on public.party_members for insert to authenticated with check (user_id = (select auth.uid()));
create policy "party update own" on public.party_members for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "party delete own or same party" on public.party_members for delete to authenticated using (user_id = (select auth.uid()) or code = (select private.my_party_code()));

alter publication supabase_realtime add table public.party_members;

-- Parti notları
create table public.party_notes (
  id uuid primary key default gen_random_uuid(),
  code text not null check (code ~ '^[A-Z0-9]{6}$'),
  author uuid default auth.uid() references auth.users(id) on delete set null,
  author_name text not null default '' check (char_length(author_name) <= 40),
  cat text not null default 'genel' check (cat in ('genel','gorev','npc','yer','esya','ipucu')),
  body text not null check (char_length(body) between 1 and 2000),
  done boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index party_notes_code_idx on public.party_notes (code);
alter table public.party_notes enable row level security;
create policy "notes read own party" on public.party_notes for select to authenticated using (code = (select private.my_party_code()));
create policy "notes insert own party" on public.party_notes for insert to authenticated with check (code = (select private.my_party_code()) and author = (select auth.uid()));
create policy "notes update own party" on public.party_notes for update to authenticated using (code = (select private.my_party_code())) with check (code = (select private.my_party_code()));
create policy "notes delete own party" on public.party_notes for delete to authenticated using (code = (select private.my_party_code()));
create or replace function private.party_notes_guard() returns trigger language plpgsql set search_path = '' as $$
begin new.author := old.author; new.code := old.code; new.created_at := old.created_at; new.updated_at := now(); return new; end $$;
create trigger party_notes_guard before update on public.party_notes for each row execute function private.party_notes_guard();
alter publication supabase_realtime add table public.party_notes;

-- ===== 11a: DM temeli + inisiyatif =====
create table public.parties (
  code text primary key check (code ~ '^[A-Z0-9]{6}$'),
  dm uuid not null default auth.uid() references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.parties enable row level security;
create or replace function private.code_in_use(c text) returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.party_members where code = c) or exists (select 1 from public.parties where code = c) $$;
create or replace function private.is_dm(c text) returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.parties where code = c and dm = (select auth.uid())) $$;
revoke all on function private.code_in_use(text) from public, anon; revoke all on function private.is_dm(text) from public, anon;
grant execute on function private.code_in_use(text) to authenticated; grant execute on function private.is_dm(text) to authenticated;
create policy "parties read own party" on public.parties for select to authenticated using (dm = (select auth.uid()) or code = (select private.my_party_code()));
create policy "parties create as dm" on public.parties for insert to authenticated with check (dm = (select auth.uid()) and (not private.code_in_use(code) or code = (select private.my_party_code())));
create policy "parties delete by dm" on public.parties for delete to authenticated using (dm = (select auth.uid()));
create or replace function private.party_role_guard() returns trigger language plpgsql security definer set search_path = '' as $$
begin if new.role = 'gm' and not exists (select 1 from public.parties p where p.code = new.code and p.dm = new.user_id) then new.role := 'player'; end if; return new; end $$;
create trigger party_role_guard before insert or update on public.party_members for each row execute function private.party_role_guard();
create table public.dm_combat (code text primary key references public.parties(code) on delete cascade, state jsonb not null default '{}'::jsonb, updated_at timestamptz not null default now());
alter table public.dm_combat enable row level security;
create policy "dm combat select" on public.dm_combat for select to authenticated using (private.is_dm(code));
create policy "dm combat insert" on public.dm_combat for insert to authenticated with check (private.is_dm(code));
create policy "dm combat update" on public.dm_combat for update to authenticated using (private.is_dm(code)) with check (private.is_dm(code));
create policy "dm combat delete" on public.dm_combat for delete to authenticated using (private.is_dm(code));
create table public.combat_public (code text primary key references public.parties(code) on delete cascade, state jsonb not null default '{}'::jsonb, updated_at timestamptz not null default now());
alter table public.combat_public enable row level security;
create policy "combat public read party" on public.combat_public for select to authenticated using (code = (select private.my_party_code()) or private.is_dm(code));
create policy "combat public insert dm" on public.combat_public for insert to authenticated with check (private.is_dm(code));
create policy "combat public update dm" on public.combat_public for update to authenticated using (private.is_dm(code)) with check (private.is_dm(code));
create policy "combat public delete dm" on public.combat_public for delete to authenticated using (private.is_dm(code));
alter publication supabase_realtime add table public.combat_public;

-- ===== Çoklu DM (her DM'in ayrı paneli) =====
-- party_dms: partinin DM'leri; kurucu (parties.dm) otomatik owner olur.
-- dm_combat / combat_public artık (code, dm) anahtarlı; her DM yalnız kendi satırını yazar/okur (oyuncular yalnız combat_public'i okur).
-- Üye partiden ayrılınca/çıkarılınca ya da DM'likten çıkarılınca DM verisi silinir ve rolü 'player' olur.
-- (Tam SQL: Supabase migration'ları "multi_dm" ve "dm_gone_resets_role".)
create table public.party_dms (code text not null check (code ~ '^[A-Z0-9]{6}$'), user_id uuid not null default auth.uid() references auth.users(id) on delete cascade, is_owner boolean not null default false, created_at timestamptz not null default now(), primary key (code, user_id));
alter table public.party_dms enable row level security;
create or replace function private.is_dm(c text) returns boolean language sql stable security definer set search_path = '' as $$ select exists (select 1 from public.party_dms where code = c and user_id = (select auth.uid())) $$;
create or replace function private.is_owner(c text) returns boolean language sql stable security definer set search_path = '' as $$ select exists (select 1 from public.parties where code = c and dm = (select auth.uid())) $$;
create policy "dms read own party" on public.party_dms for select to authenticated using (user_id = (select auth.uid()) or code = (select private.my_party_code()));
create policy "dms join as co-dm" on public.party_dms for insert to authenticated with check (user_id = (select auth.uid()) and is_owner = false and code = (select private.my_party_code()));
create policy "dms leave or owner removes" on public.party_dms for delete to authenticated using (user_id = (select auth.uid()) or private.is_owner(code));
-- tetikleyiciler: parties_add_owner, party_role_guard (party_dms'e bakar), member_gone, dm_gone (veri temizliği + rol sıfırlama)
-- dm_combat / combat_public (code, dm) ile yeniden kuruldu; politikalar: "dm combat own", "combat public read party", "combat public write/update/delete own".

-- ===== DM → oyuncu olayları (hasar, iyileştirme, durum, exhaustion, zar isteği) =====
-- dm_events: yalnız partinin DM'i kendi partisindeki birine gönderir; gönderen ve alıcı okur;
-- alıcı yalnız done/result alanlarını değiştirebilir (dm_events_guard); üye ayrılınca olayları silinir.
-- (Tam SQL: Supabase migration "dm_events".)

-- 11c + DM'likten dönüş (2026-12-15)
-- dm_events.kind artık 'loot' da alır (oyuncu kabul ederse uygulanır; result {accepted|declined}).
-- Kurucu DM'in party_dms satırı silinince parties satırı da silinir (on_dm_gone),
-- parties satırı silinince kurucunun party_dms satırı silinir (party_gone tetikleyicisi).

-- 2026-12-15: party_meta (parti adı), dm_private (DM'e özel hazırlık/notlar, (code,dm) başına),
-- party_msgs (DM <-> oyuncu özel mesaj; oyuncu-oyuncu yasak), party_log (oturum günlüğü),
-- private.recovery + set_recovery_code / has_recovery_code / reset_password_with_code (kurtarma kodu;
-- 5 yanlış denemede 15 dk kilit; kod tek kullanımlık). Ayrıntı: migration "party_meta_private_msgs_log_recovery".
-- 2026-12-16: party_bag (ortak çanta; alma = delete returning), party_meta.coins + bag_coins(p_delta) RPC (atomik, eksiye düşmez),
-- party_meta.next_at/next_note, party_rsvp, party_handouts (sadece DM ekler, sıkıştırılmış data:image). Migration "party_bag_handouts_schedule".
-- 2026-12-16: party_unid (tanımlanmamış eşyanın gerçek hali; sadece koyan DM okur) + identify_item(p_secret) RPC
-- (partideki herkes çağırabilir; gerçek eşyayı döndürür, çantadaki kopyayı açar, sırrı siler). Migration "unidentified_items".
