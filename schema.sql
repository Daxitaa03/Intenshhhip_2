-- Supabase schema for realtime-ai-backend

create table if not exists sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid,
  created_at timestamptz not null default now()
);

create table if not exists events (
  id bigserial primary key,
  session_id uuid references sessions (id) on delete cascade,
  role text not null,                            -- "user" | "assistant" | "system"
  content text not null,
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists session_jobs (
  id bigserial primary key,
  session_id uuid references sessions (id) on delete cascade,
  job_type text not null,                        -- "summary" etc.
  payload jsonb default '{}'::jsonb,
  created_at timestamptz not null default now(),
  processed_at timestamptz
);


