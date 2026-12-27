-- Email accounts: server-side learner profile, and the plan/usage records that paid plans will build on.
-- Additive. No limits are enforced yet: an empty `ai_limits` means unlimited.

alter table profiles alter column level set default 'beginner';
alter table profiles alter column goal set default 'st_prep';
alter table profiles alter column target_desk set default 'general';
alter table profiles add column if not exists placement jsonb;      -- last placement result
alter table profiles add column if not exists interests jsonb;      -- {sections, watch}
alter table profiles add column if not exists onboarded_at timestamptz;
alter table profiles add column if not exists updated_at timestamptz not null default now();

create table if not exists plans (
  id text primary key,
  name text not null,
  ai_limits jsonb not null default '{}',   -- e.g. {"daily_calls": 50}; {} = unlimited
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);
insert into plans (id, name) values ('free', 'Free') on conflict (id) do nothing;

-- One row per paying user. No row = the free plan. Written only by the service role (a payment webhook, later).
create table if not exists subscriptions (
  user_id uuid primary key references auth.users(id) on delete cascade,
  plan_id text not null default 'free' references plans(id),
  status text not null default 'active' check (status in ('active', 'trialing', 'past_due', 'canceled')),
  provider text,
  provider_customer_id text,
  provider_subscription_id text unique,
  current_period_end timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table plans enable row level security;
create policy read_auth on plans for select to authenticated using (true);
alter table subscriptions enable row level security;
create policy read_own on subscriptions for select to authenticated using (user_id = auth.uid());
-- RLS already blocks writes (no write policy); revoke too, so a future policy slip can't grant a free upgrade.
revoke insert, update, delete, truncate on plans, subscriptions from anon, authenticated;

-- Usage per learner. `llm_calls` stays service-only; learners get a count, never the rows.
create index if not exists llm_calls_user_day on llm_calls (user_id, created_at desc);
create or replace function my_ai_calls_since(since timestamptz) returns bigint
language sql stable security definer set search_path = public as $$
  select count(*) from llm_calls where user_id = auth.uid() and ok and created_at >= since;
$$;
revoke all on function my_ai_calls_since(timestamptz) from public, anon;
grant execute on function my_ai_calls_since(timestamptz) to authenticated;
