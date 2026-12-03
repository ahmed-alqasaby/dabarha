-- Daberha demo schema: tables from daberha_new_erd, plus the `events` outbox
-- (docs/architecture.md §3). Additions to the ERD are marked "not in ERD".

create extension if not exists vector;

create type channel as enum ('whatsapp', 'instagram');
create type conversation_status as enum ('open', 'handoff', 'closed');
create type message_direction as enum ('in', 'out');
create type interaction_kind as enum ('asked', 'shown', 'recommended', 'ordered', 'refused', 'ignored');
create type order_status as enum ('draft', 'confirmed', 'shipped', 'delivered', 'cancelled', 'returned');
create type order_source as enum ('whatsapp', 'instagram', 'manual');
create type order_outcome as enum ('pending', 'delivered', 'refused', 'no_answer', 'returned');
create type delivery_result as enum ('no_answer', 'refused', 'rescheduled', 'delivered');
create type stock_reason as enum ('sale', 'cancel', 'return', 'restock', 'adjustment');

-- Catalog ------------------------------------------------------------------

create table products (
  id         bigint generated always as identity primary key,
  code       text not null unique,
  name_en    text not null,
  name_ar    text not null,
  category   text not null,
  gender     text,
  style_code text,
  active     boolean not null default true
);

create table variants (
  sku           text primary key,
  product_id    bigint not null references products (id),
  size          text,
  color         text,
  color_group   text,
  pack_size     int not null default 1 check (pack_size > 0),
  price_egp     numeric(10, 2) not null check (price_egp >= 0),
  stock_qty     int not null default 0 check (stock_qty >= 0),
  reorder_point int not null default 0 check (reorder_point >= 0)
);
create index on variants (product_id);

create table product_embeddings (
  sku       text primary key references variants (sku) on delete cascade,
  text      text not null,
  embedding vector(768) not null
);

-- Customers and conversations ---------------------------------------------

create table customers (
  id          uuid primary key default gen_random_uuid(),
  name        text,
  phone       text unique,
  ig_user_id  text unique,
  governorate text,
  city        text,
  source      text
);

create table customer_profiles (
  customer_id       uuid primary key references customers (id) on delete cascade,
  cod_risk          numeric(5, 4),
  refusal_rate      numeric(5, 4),
  no_answer_rate    numeric(5, 4),
  deliveries        int not null default 0,
  avg_order_egp     numeric(10, 2),
  pref_sizes        text[] not null default '{}',
  pref_color_groups text[] not null default '{}',
  pref_categories   text[] not null default '{}',
  taste_embedding   vector(768),
  last_order_at     timestamptz,
  refreshed_at      timestamptz not null default now()
);

create table conversations (
  id          uuid primary key default gen_random_uuid(),
  customer_id uuid not null references customers (id),
  channel     channel not null,
  status      conversation_status not null default 'open',
  state       jsonb not null default '{}'
);
-- At most one open conversation per customer per channel.
create unique index conversations_one_open on conversations (customer_id, channel) where status = 'open';

create table messages (
  id              uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references conversations (id),
  direction       message_direction not null,
  text            text,
  media_url       text,
  transcript      text,
  created_at      timestamptz not null default now() -- not in ERD: needed to order history
);
create index on messages (conversation_id, created_at);

-- Orders --------------------------------------------------------------------

create table orders (
  id             uuid primary key default gen_random_uuid(),
  customer_id    uuid not null references customers (id),
  status         order_status not null default 'draft',
  total_egp      numeric(10, 2) not null default 0, -- maintained by order_items trigger
  governorate    text,
  cod_risk_score numeric(5, 4), -- frozen at confirm
  source         order_source not null,
  outcome        order_outcome not null default 'pending',
  created_at     timestamptz not null default now()
);
create index on orders (customer_id);

create table order_items (
  order_id       uuid not null references orders (id) on delete cascade,
  sku            text not null references variants (sku),
  qty            int not null check (qty > 0),
  unit_price_egp numeric(10, 2) not null, -- copied from variants by trigger
  primary key (order_id, sku)
);

create table delivery_attempts (
  id           uuid primary key default gen_random_uuid(),
  order_id     uuid not null references orders (id),
  attempt_no   int not null check (attempt_no > 0),
  result       delivery_result not null,
  courier_note text,
  created_at   timestamptz not null default now(),
  unique (order_id, attempt_no)
);

create table stock_movements (
  id       uuid primary key default gen_random_uuid(),
  sku      text not null references variants (sku),
  order_id uuid references orders (id),
  delta    int not null check (delta <> 0),
  reason   stock_reason not null,
  unique (order_id, sku, reason)
);

create table forecasts (
  sku           text not null references variants (sku),
  week_start    date not null,
  model         text not null,
  predicted_qty numeric(10, 2) not null,
  primary key (sku, week_start, model)
);

create table customer_interactions (
  id              uuid primary key default gen_random_uuid(),
  customer_id     uuid not null references customers (id),
  conversation_id uuid references conversations (id),
  product_id      bigint not null references products (id),
  sku             text references variants (sku),
  kind            interaction_kind not null,
  created_at      timestamptz not null default now()
);
create index on customer_interactions (customer_id, created_at);

-- Price and total triggers: code never writes a price or a total.

create function order_items_copy_price() returns trigger language plpgsql as $$
begin
  select price_egp into strict new.unit_price_egp from variants where sku = new.sku;
  return new;
end $$;

create trigger order_items_copy_price before insert or update of sku on order_items
  for each row execute function order_items_copy_price();

create function orders_recompute_total() returns trigger language plpgsql as $$
declare
  oid uuid;
begin
  if tg_op = 'DELETE' then oid := old.order_id; else oid := new.order_id; end if;
  update orders
     set total_egp = coalesce((select sum(qty * unit_price_egp) from order_items where order_id = oid), 0)
   where id = oid;
  return null;
end $$;

create trigger order_items_total after insert or update or delete on order_items
  for each row execute function orders_recompute_total();

-- Outbox (not in ERD): the webhook writes its rows and one event in one
-- transaction; app/worker.py claims events with FOR UPDATE SKIP LOCKED.

create table events (
  id           bigint generated always as identity primary key,
  type         text not null,
  payload      jsonb not null,
  dedupe_key   text unique, -- e.g. 'wa:<wamid>': Meta redelivers webhooks
  status       text not null default 'new' check (status in ('new', 'processing', 'retry', 'done', 'dead')),
  attempts     int not null default 0,
  available_at timestamptz not null default now(),
  locked_until timestamptz,
  last_error   text,
  created_at   timestamptz not null default now()
);
create index events_claimable on events (available_at) where status in ('new', 'retry', 'processing');
