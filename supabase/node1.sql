-- URFS Monitoring — node1 sensor readings table (Supabase / PostgreSQL).
--
-- This is the single live readings table used by both the posting
-- backend (live_esp32.py --supabase, anon INSERT) and the Android app
-- (anon SELECT via PostgREST). It already exists in the project with
-- real ESP32 rows; this file documents its current shape and re-applies
-- the RLS policies idempotently. Do not create a second readings table.
--
-- Columns mirror one ESP32 CSV row: pitch/roll/yaw, linear acceleration
-- ax/ay/az, piezoVal -> piezo. status: 1 = OK, 2 = Warning, 3 = Critical
-- (posted backend defaults it from the latest prediction; the app also
-- derives health from model score when reachable).

create table if not exists public.node1 (
  ax real not null,
  created_at timestamptz not null default now(),
  ay real,
  az real,
  pitch real,
  roll real,
  yaw real,
  piezo real,
  status numeric default 1
);

alter table public.node1 enable row level security;

drop policy if exists "anon select node1" on public.node1;
create policy "anon select node1"
  on public.node1
  for select
  to anon
  using (true);

drop policy if exists "anon insert node1" on public.node1;
create policy "anon insert node1"
  on public.node1
  for insert
  to anon
  with check (true);

-- Make sure PostgREST sees the current schema.
notify pgrst, 'reload schema';
