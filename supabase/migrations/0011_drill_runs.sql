-- Finished maths drills: speed and accuracy over time. Additive.
create table if not exists drill_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  drill_key text not null,          -- from the signed ticket: one result per drill
  mode text not null check (mode in ('sprint', 'test')),
  level text not null check (level in ('beginner', 'intermediate', 'advanced')),
  correct int not null check (correct >= 0),
  answered int not null check (answered >= correct),
  seen int not null check (seen >= answered),
  seconds int not null check (seconds > 0),
  by_topic jsonb not null default '{}',   -- {topic: [correct, seen]}
  finished_at timestamptz not null default now(),
  unique (user_id, drill_key)
);
create index if not exists drill_runs_recent on drill_runs (user_id, finished_at desc);
create index if not exists drill_runs_best on drill_runs (user_id, mode, correct desc);

alter table drill_runs enable row level security;
create policy own on drill_runs for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
