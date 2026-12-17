-- Bildirimler (Web Push) — 2026-12-17. Yalnız ekleme: yeni tablolar, RPC ve tetikleyiciler.
-- Supabase → SQL Editor'e yapıştırıp çalıştırılabilir (birden çok kez çalıştırmak güvenli değil: politikalar zaten varsa hata verir).
create extension if not exists pg_net;

create table if not exists public.push_subs(
  endpoint text primary key check (char_length(endpoint) between 10 and 1000),
  user_id uuid not null references auth.users(id) on delete cascade,
  sub jsonb not null check (pg_column_size(sub) < 2000),
  created_at timestamptz not null default now());
create index if not exists push_subs_user on public.push_subs(user_id);
alter table public.push_subs enable row level security;
create policy push_subs_sel on public.push_subs for select to authenticated using (user_id = (select auth.uid()));
create policy push_subs_del on public.push_subs for delete to authenticated using (user_id = (select auth.uid()));
revoke insert, update on public.push_subs from anon, authenticated;

create table if not exists public.push_keys(id int primary key check (id = 1), jwk jsonb not null, pub text not null);
alter table public.push_keys enable row level security;
revoke all on public.push_keys from anon, authenticated;
create table if not exists public.push_sent(ev text primary key, at timestamptz not null default now());
alter table public.push_sent enable row level security;
revoke all on public.push_sent from anon, authenticated;

create or replace function public.push_register(p_sub jsonb) returns boolean
language plpgsql security definer set search_path = '' as $$
declare e text := p_sub->>'endpoint';
begin
  if auth.uid() is null then return false; end if;
  if e is null or e !~ '^https://' or char_length(e) > 1000 or pg_column_size(p_sub) >= 2000
     or coalesce(p_sub->'keys'->>'p256dh','') = '' or coalesce(p_sub->'keys'->>'auth','') = '' then return false; end if;
  delete from public.push_subs where endpoint = e;
  insert into public.push_subs(endpoint, user_id, sub)
    values (e, auth.uid(), jsonb_build_object('endpoint', e, 'keys', jsonb_build_object('p256dh', p_sub->'keys'->>'p256dh', 'auth', p_sub->'keys'->>'auth')));
  delete from public.push_subs where user_id = auth.uid() and endpoint not in (select endpoint from public.push_subs where user_id = auth.uid() order by created_at desc limit 5);
  return true;
end $$;
revoke execute on function public.push_register(jsonb) from public, anon;
grant execute on function public.push_register(jsonb) to authenticated;

create or replace function private.push_notify() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if TG_TABLE_NAME = 'dm_events' and NEW.kind not in ('roll', 'loot') then return NEW; end if;
  begin
    perform net.http_post(
      url := 'https://grxmdwjjbqddpjbzecdy.supabase.co/functions/v1/push',
      body := jsonb_build_object('table', TG_TABLE_NAME, 'id', NEW.id),
      headers := '{"Content-Type":"application/json"}'::jsonb,
      timeout_milliseconds := 8000);
  exception when others then null;
  end;
  return NEW;
end $$;
revoke execute on function private.push_notify() from public, anon, authenticated;
drop trigger if exists push_dm_events on public.dm_events;
create trigger push_dm_events after insert on public.dm_events for each row execute function private.push_notify();
drop trigger if exists push_party_msgs on public.party_msgs;
create trigger push_party_msgs after insert on public.party_msgs for each row execute function private.push_notify();
