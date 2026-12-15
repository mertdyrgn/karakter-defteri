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
create policy "party delete own" on public.party_members for delete to authenticated using (user_id = (select auth.uid()));

alter publication supabase_realtime add table public.party_members;
