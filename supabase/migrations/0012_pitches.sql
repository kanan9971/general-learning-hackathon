-- Mock trade pitches: the idea, the interview and its scorecard. Additive.
create table if not exists pitches (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  level text not null check (level in ('beginner', 'intermediate', 'advanced')),
  status text not null check (status in ('questioning', 'awaiting_score', 'scored')),
  structure jsonb not null,
  pitch text not null,
  turns jsonb not null default '[]',       -- [{angle, question, reply}]
  level_check jsonb not null,              -- deterministic reward-to-risk check
  evidence jsonb not null,                 -- market facts and headlines frozen when the pitch began
  scorecard jsonb,
  score int check (score between 0 and 100),
  created_at timestamptz not null default now(),
  completed_at timestamptz                 -- when the third question was answered
);
create index if not exists pitches_recent on pitches (user_id, created_at desc);

alter table pitches enable row level security;
create policy own on pitches for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
