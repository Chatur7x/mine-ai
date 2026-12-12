-- URFS Monitoring — sensor readings table (Supabase / PostgreSQL).
--
-- One row per ESP32 sample post from live_esp32.py --supabase
-- (pitch/roll/yaw, linear acceleration ax/ay/az, piezo).
-- status: 1 = OK, 2 = Warning, 3 = Critical. The posting backend does
-- not send status yet, so it defaults to 1; the Android app derives
-- health from the live model score when available and falls back to
-- this column.
--
-- Apply with any Postgres client using the project's direct connection,
-- e.g. psql "$DATABASE_URL" -f supabase/sensor_readings.sql
-- Idempotent: safe to re-run.

create table if not exists public.sensor_readings (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  pitch double precision,
  roll double precision,
  yaw double precision,
  ax double precision,
  ay double precision,
  az double precision,
  piezo double precision,
  status integer not null default 1 check (status in (1, 2, 3))
);

alter table public.sensor_readings enable row level security;

drop policy if exists "anon select sensor_readings" on public.sensor_readings;
create policy "anon select sensor_readings"
  on public.sensor_readings
  for select
  to anon
  using (true);

drop policy if exists "anon insert sensor_readings" on public.sensor_readings;
create policy "anon insert sensor_readings"
  on public.sensor_readings
  for insert
  to anon
  with check (true);

-- Make the new table visible to PostgREST immediately.
notify pgrst, 'reload schema';
