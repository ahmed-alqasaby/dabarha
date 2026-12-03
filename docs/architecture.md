# Daberha target architecture

Status: **proposed**, waiting for team approval. Map: [Daberha architecture: does the planned design fit the first stage and the vision?](https://github.com/ahmed-alqasaby/dabarha/issues/1)

Inputs: Plan v2 (n8n + Supabase + Jev), the 4-Week Execution Plan, the team scaffold [RahmaDawy/daberha](https://github.com/RahmaDawy/daberha) (`a155419`), *BrandOS AI Merged Plan v2*, and the map's research tickets. Terms follow [`GLOSSARY.md`](../GLOSSARY.md).

## 1. Verdict

The plan's **goals, data rules and evaluation discipline hold**. They are the golden rule, the DB-enforced order state machine, totals computed in SQL, typed contracts, one logged Inference per AI call, frozen test sets, and baselines. The plan's **coordination layer does not hold**: n8n workflows polling an `events` table, with flow logic and long waits inside n8n. Neither does its **single-tenant schema**. Both get worse with every module added, and both cost almost nothing to change before the contract v1 freeze on Sun 29 Nov.

| Layer | Planned | Verdict | Target |
|---|---|---|---|
| Channels | Meta IG Messaging + WhatsApp Cloud API, dev mode; n8n receives webhooks | **Modify** | Same Meta APIs. Webhooks land in FastAPI (`/webhooks/meta`, signature checked) and store the ad `referral`. The chat simulator stays as the fallback |
| Orchestration | n8n workflows; each polls `events` with `status='new'`; Wait nodes for reminders and approvals | **Replace** | Postgres is the coordination layer. A transactional outbox (`events`) plus one worker that claims with `FOR UPDATE SKIP LOCKED` and dispatches to handlers registered in code. A `timers` table holds every wait. See [ADR-0001](adr/0001-postgres-coordination-not-n8n.md) |
| Business logic | Split across n8n nodes, FastAPI stubs and SQL triggers | **Modify** | One modular FastAPI monolith. Domain services own all money and stock changes. SQL triggers stay as the last guard |
| Data | Supabase Postgres + pgvector + Auth; one global catalog; global uniques | **Keep platform, modify schema** | Same Supabase. `merchant_id` on every business row, per-Merchant uniques, membership-based RLS, per-Merchant versioned policies. See [ADR-0002](adr/0002-merchant-tenancy-from-day-one.md) |
| Message understanding | Jev, with an LLM classifier as fallback | **Keep, behind an interface** | A `Router` interface with three implementations: Jev, LLM with structured output, rules + TF-IDF baseline. The week-1 gate picks the default. Low confidence → escalate one tier |
| Shopper replies | `/understand` → route → `/search` → `/reply` + price check | **Modify to a hybrid** | Router tiers: tier 0 deterministic template (no LLM), tier 1 constrained LLM with a small tool set, then Staff. Numbers are filled into slots by code, and the reply check blocks any mismatch |
| ML services | One FastAPI app; sentence-transformers, Whisper, XGBoost, LightGBM | **Keep** | Same app and models. Each model is versioned, and the version is recorded on every Inference |
| Recommendations | `/stock/reorder/suggest` → `approvals` row; `policies` let small refunds and reorders run automatically | **Replace** | A Recommendation engine: predict → decide (optimiser or cost rule) → re-check in domain services → explain → Owner approves → domain service applies. Daberha never executes a business decision on its own. See [ADR-0003](adr/0003-recommend-only.md) |
| Dashboard | Next.js + Supabase Auth, read-only via RLS | **Keep** | Same. Reads are scoped to the user's Merchant by RLS. Approvals and writes go through the API. Recommendation cards show evidence |
| Evaluation | 5 features, frozen sets, baselines, 20 scenarios | **Keep, extend** | Same graded five. The replenishment solver and the COD cost rule are each scored against their rule baseline in a simulated backtest |

## 2. Shape

```mermaid
flowchart TB
  subgraph Edge
    IG[Instagram DM] & WA[WhatsApp] --> WH["/webhooks/meta"]
    SIM[Chat simulator] --> WH
  end
  subgraph App["FastAPI modular monolith (one image)"]
    WH --> CH[channels]
    CH --> CONV[conversations]
    CONV --> ORD[orders / COD]
    ORD --> INV[inventory]
    REC[recommendations] --> INV
    REC --> ORD
    API[dashboard API] --> REC
  end
  subgraph Worker["worker process (same image)"]
    DISP[dispatcher: claim event → handlers] 
    TIM[timer firing]
    SCHED[scheduled engine runs]
  end
  DB[("Supabase Postgres<br/>state + events outbox + timers + policies")]
  App <--> DB
  Worker <--> DB
  DASH[Next.js Owner dashboard] -->|read via RLS| DB
  DASH -->|approve| API
```

**Three rules carried over from BrandOS:**
- The database is the truth.
- Each kind of work goes to the right tool: code for money and stock, ML for predictions, solvers for plans, LLMs for language.
- The Owner approves every business decision.

**Two rules carried over from the scaffold:**
- The golden rule.
- One Inference row per AI call.

## 3. Coordination layer (replaces n8n)

| Concern | Mechanism |
|---|---|
| Emit | A domain service writes its state change **and** its `events` row in one transaction, through `psycopg` on the Supabase pooler. Never two PostgREST calls |
| Claim | The worker runs `UPDATE events SET status='processing', locked_until=now()+interval '1 min' … WHERE id IN (SELECT id … WHERE status IN ('new','retry') AND available_at<=now() ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT n)`. An expired lock is re-claimable |
| Route | Handlers are registered in code: `@on("order.confirmed")`. Several handlers per event type are allowed. A new module adds handlers and touches no other module |
| Idempotency | `event_handlings(event_id, handler)` is unique; a handler that already completed is skipped on retry. Effects keep their natural keys (e.g. `stock_movements (order_id, sku, reason)`) |
| Order per entity | A handler locks the entity row (`SELECT … FOR UPDATE` on the order) before acting. The status-transition trigger rejects illegal moves |
| Retry / dead letter | `attempts` with exponential backoff via `available_at`. After the max attempts, `status='dead'` and the event shows on the dashboard flow-trace page |
| Time | `timers(merchant_id, kind, due_at, correlation_id, payload, status)`. The worker turns due timers into events (`order.reminder_due`, `recommendation.expired`). Recurring runs (nightly forecast, weekly replenishment) are timers too |
| Behaviour control | `policies(merchant_id, key, value, version, valid_from)`. Code reads the current version and records it on the action it governs (e.g. `orders.cod_policy_version`). The DB holds values, never logic |
| Trace | `correlation_id` on events, Inferences, timers and Recommendations; `eval/e2e_check.sql` keeps working |

DBOS (a Python library on the same Postgres) offers the same guarantees off the shelf. It stays an option, to be re-researched on [Which orchestration options give durable waits, retries and typed code on Supabase within a month?](https://github.com/ahmed-alqasaby/dabarha/issues/5) while the hand-written version is built. The handler and timer interfaces above are what the modules depend on, so swapping later doesn't touch them.

**Runtime:** one Docker image with two commands, `api` (uvicorn) and `worker` (`python -m app.worker`). It is hosted on Railway or Render with public HTTPS, which the Meta webhooks need in any case. There is no n8n, no Redis and no pg_cron.

## 4. Modules and ownership

| Module | Owns (tables) | Team |
|---|---|---|
| `platform` | merchants, merchant_members, merchant_channels, policies, events, event_handlings, timers, inferences | Stock/Data (schema owner, as today) |
| `channels` | (none); webhook parsing, Meta send, simulator | Conversations (IG) + Orders/COD (WA) |
| `conversations` | shoppers, conversations, messages, product_embeddings, chat_insights | Conversations |
| `orders` | orders, order_items, order_status_transitions | Orders/COD |
| `inventory` | products, variants, suppliers, stock_movements, stock_snapshots, purchase_orders, purchase_order_items, forecasts | Stock/Data |
| `recommendations` | decision_runs, recommendations; engine framework | Stock/Data. The COD policy engine belongs to Orders/COD |
| `marketing` (phase 2) | ad_spend_daily, campaigns | phase 2 |

A module writes only its own tables. Other modules call its service functions in-process, or react to its events. Reads across modules go through views.

## 5. Data model changes to `001_core.sql` (before the v1 freeze)

- **Tenancy:**
  - `merchants`, plus `merchant_id not null` on every business, agent and policy table.
  - `variants` gets `id uuid` as its PK, with `unique (merchant_id, sku)`.
  - `customers` → **`shoppers`** with `unique (merchant_id, phone)` and `unique (merchant_id, ig_user_id)`. The same person buying from two Merchants is two Shoppers.
- **Access:**
  - `merchant_members(merchant_id, user_id, role owner|staff)`.
  - RLS: `merchant_id in (select merchant_id from merchant_members where user_id = auth.uid())`.
  - Service code uses the service role and passes `merchant_id` explicitly.
- **Channels:** `merchant_channels(merchant_id, channel, external_account_id, token_secret_id)`. Tokens live in Supabase Vault and are looked up per Merchant. The env token is only for the demo Merchant.
- **Rename:** `decisions` → **`inferences`**. Add `merchant_id`, `correlation_id`, `model_version` and `cost_usd`.
- **`approvals` → `recommendations`** (§7). Remove the policies `refund_auto_max_egp`, `reorder_auto_max_units` and `cancel_large_egp`.
- **Capture now for the vision:**
  - `conversations.referral` (ad_id/source_id, `ctwa_clid`, headline).
  - `orders.conversation_id` and `orders.cod_policy_version`.
  - `stock_snapshots(variant_id, day, on_hand, stocked_out)`.
  - `chat_insights(conversation_id, variant_id, signal)`, where signal is one of `unmet_demand`, `price_objection` or `size_issue`. In the first stage only `unmet_demand` is written, deterministically, when a search finds the requested variant out of stock.
  - `suppliers(moq_units, lead_time_days)`, and `variants.unit_cost`, `variants.supplier_id`.
  - `ad_spend_daily`: created now, filled by the simulator.
- **Events:**
  - Add `merchant_id`, `available_at`, `locked_until`, `last_error`, and status `retry`/`dead`.
  - Replace `source_agent` with `source_module`.
  - New types: `order.reminder_due`, `recommendation.proposed`, `recommendation.decided`, `recommendation.applied`.
  - `approval.decided` is removed.
- **Forecasts:** `p10, p50, p90` instead of a single `predicted_qty`.

Unchanged:
- The order state machine and `order_status_transitions`.
- The price-copy and total triggers.
- `match_variants`, which gains a `merchant_id` argument.

## 6. Shopper conversation (hybrid)

> **Superseded in part by [ADR-0005](adr/0005-code-decides-llm-rewords.md):** tier 1 is no longer a tool-calling LLM. Code and Laya choose every step from the database, an extractor reads open-ended values, and the LLM only rewords a template with locked slots.

```mermaid
flowchart LR
  M[message.received] --> T{voice?}
  T -->|yes| W[transcribe] --> R
  T -->|no| R["Router.route → intent, entities, confidence"]
  R -->|"order status, stock yes/no, fees"| T0[tier 0: SQL + template, no LLM]
  R -->|"product question, ordering, change"| T1["tier 1: LLM with tools<br/>search_catalog · check_stock · update_cart · create_draft_order · handoff"]
  R -->|"complaint, low confidence, anger"| H[Staff handoff]
  T1 --> C[reply check: every price/SKU/stock/total vs tool results]
  T0 --> S[send]
  C -->|ok| S
  C -->|mismatch| RG[regenerate once] --> C2{ok?}
  C2 -->|no| H
  C2 -->|yes| S
```

- The LLM picks the SKUs and the wording. Code inserts prices, stock and totals into slots, so the model never writes a number.
- Every Router call and every LLM call is one Inference row. A tier-1 turn with several tool calls logs one Inference per model call, all under one `correlation_id`.
- Graded metrics stay direct: intent macro F1 on the Router, Recall@3 on `search_catalog`, voice-vs-text intent accuracy, and reply-check block rate.
- The framework is plain provider SDK + Pydantic. Pydantic AI is allowed if the Conversations team wants it. No LangGraph and no multi-agent orchestrator in the first stage.
- Order drafting across turns uses `conversations.state` as the cart. `create_draft_order` writes the order, the items and `order.draft_created` in one transaction.

## 7. Recommendation engine

Every decision domain implements one interface and registers it:

```python
class DecisionEngine(Protocol):
    domain: str                      # "replenishment", "cod_policy", ...
    version: str
    def gather(self, merchant_id, as_of) -> Inputs: ...           # snapshot + inputs hash
    def predict(self, inputs) -> Predictions: ...                 # forecasts with intervals, risk scores
    def decide(self, inputs, predictions) -> Plan: ...            # optimiser / cost rule; report with binding constraints
    def validate(self, plan) -> list[Violation]: ...              # domain services re-check every limit
    def to_recommendations(self, plan) -> list[Recommendation]: ...
    def apply(self, recommendation) -> None: ...                  # called only after Owner approval
```

The run itself is shared code: a timer or the Owner's request starts `decision_runs`, and the engine fills it in. On success the run creates `recommendations` rows with `status='proposed'`. The LLM explanation is generated from the run report only, and any number not found in the report is rejected. The Owner approves or rejects on the dashboard, which emits `recommendation.decided`. On approval, `apply` runs through the domain service, for example a purchase order → `incoming` → `restock` movement on receipt.

**`recommendations`:**
- id, merchant_id, run_id, domain, kind
- status: `proposed | approved | rejected | expired | applied | failed`
- `action` jsonb (what `apply` does)
- `evidence` jsonb: inputs hash, prediction intervals, binding constraints, shadow price or relaxed-re-solve gain, expected gain vs the Owner's usual rule, model and policy versions
- `explanation`, `valid_until`, `decided_by`, `decided_at`, `applied_at`, `correlation_id`

| Domain | First stage (24 Dec) | Phase 2 (3 months) |
|---|---|---|
| **Replenishment** | LightGBM / baseline p10–p50–p90 forecast → newsvendor quantity per variant → one budget + MOQ MILP (HiGHS) across the catalog. Scored against a reorder-point rule in a simulated backtest | Scenario-based solve, supplier lateness, chat-corrected demand |
| **COD policy** | Calibrated refusal score (feature 4) + expected-cost rule decides auto-confirm vs WhatsApp confirmation vs Staff call. The threshold is a policy | Deposit/prepaid offer; cost tuning recommended to the Owner |
| **Ad budget + attribution** | Capture only: `referral` on conversations, `ad_spend_daily` filled by the simulator | Insights pull per Merchant, first-party ad → order → COD-outcome join, budget-shift Recommendations within ±20%/day; MMM only once ≥2 years of varied spend exist |
| **Assortment** | none | Sell-through/margin/cover ranking → keep/drop/re-order Recommendations |
| **Courier, pricing/markdown, Staff scheduling** | none | Each is a new `DecisionEngine` (courier per zone LP, markdown under stock cover, call capacity) |

## 8. Extension scenarios: added without a rewrite?

| Next-phase addition | What changes in this design | Under the planned n8n design |
|---|---|---|
| Ad-budget Recommendations | New `marketing` module (Insights pull handler + timer) and a new `DecisionEngine`. Dashboard cards are generic | New workflows plus approval wiring per kind; the global `approvals.kind` enum changes |
| Second Merchant | Rows in `merchants`, `merchant_channels` and `policies`. No code change | Global SKUs/phones collide; every workflow needs Merchant routing; credentials are per-instance |
| New channel (TikTok, web store) | New parser/sender in `channels`, emitting the same `message.received` | New inbound workflow, plus copying the downstream wiring |
| New Shopper intent or tool | Router label + one tool function + eval rows | New branch in the visual graph; untested in CI |
| Swap Jev ↔ LLM router | Config: which `Router` implementation | Edit the HTTP node in each workflow |
| Joint plan (Black Friday: stock vs ads vs COD under one cash cap) | An engine whose `decide` composes the domain engines under shared constraints | No place for it |

## 9. What stays out

- **Traffic scaling:** not what "scalable" means here.
- **Autonomous execution of any Recommendation.**
- **Merchant onboarding and billing.**
- **Owners building their own automations.** That is also exactly where n8n's license would bite.
- **LangGraph multi-agent orchestration in the first stage.** BrandOS's orchestrator is phase 2, and the joint plan arrives as an engine.
- **BrandOS's website storefront, 40-table simulator and 8-week schedule.** Taken from it: the simulator ideas that matter for the models, namely true demand vs censored sales, stockout flags, supplier MOQ/lead time, unmet-demand chats, and daily ad spend.

## 10. Handoff notes for the 4-week execution plan

Rewriting the execution plan is a separate effort after this map. The changes it must absorb:

- **Day 1 contract:**
  - `001_core.sql` is rewritten per §5 before v1 is tagged. It already sits on the scaffold's `main`, but contract v1 is agreed only in Day 1 hour 2 and no data exists yet, so nothing has to migrate.
  - `contracts.py` is renamed per the glossary (Shopper, Inference, Recommendation).
- **Team C, week 1:** builds the platform module (outbox, dispatcher, timers, policies, tenancy, webhook endpoint) instead of n8n hosting and the `event-router` workflow. Claude Code can generate most of it from §3.
- **Teams A and B:** build handlers and services in Python instead of n8n graphs. The webhook → `message.received` path replaces the `ig-inbound` and `wa-inbound` workflows.
- **Week 3:**
  - The `approvals` page becomes the Recommendations page.
  - `/stock/reorder/suggest` becomes the replenishment engine.
  - COD risk gains the cost rule.
- **Cut list:**
  - "Large-cancellation approval" leaves (it is removed by §5).
  - New first cut: the MILP falls back to per-variant newsvendor quantities with a budget cap, sorted by expected margin.
- **The Jev gate (Tue 1 Dec) is unchanged.** It picks the default `Router` implementation. See [What is Jev, and is it usable for Egyptian Arabic message understanding?](https://github.com/ahmed-alqasaby/dabarha/issues/4).
