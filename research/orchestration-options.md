# Orchestration options for Daberha (ticket #5)

## Short answer
- **n8n** gives durable Wait nodes and quick visual wiring, but its Sustainable Use License only allows "internal business purposes". A multi-tenant SaaS that runs Merchants' flows on n8n needs a separate commercial agreement. Flows are JSON, not typed code, so they are hard to review in PRs and test in CI.
- **Supabase-native** (Supabase Queues/pgmq + pg_cron + a Python worker using `SKIP LOCKED`) needs no new infrastructure and costs nothing extra. Delivery is exactly-once only *within a visibility window*, so in practice it is at-least-once. Durable timers, waits for an Owner and resuming a flow must be built by hand as state tables.
- **DBOS Transact (Python)** is a library on top of the same Supabase Postgres. It adds durable workflows, durable sleep, `recv`/`send` waits for humans, idempotency keys and queues with concurrency limits. It has the smallest operational burden of the durable engines.
- **Temporal / Restate / Hatchet / Inngest** have equal or stronger durability semantics. Each adds a server, or a paid cloud service with a free tier, plus a programming model the team must learn.

## Evidence
- n8n license: "use or modify the software only for your own internal business purposes or for non-commercial or personal use … not making n8n available to your customers"; any other use needs a commercial agreement. https://docs.n8n.io/sustainable-use-license/
- n8n queue mode (Redis + workers), Wait node, sub-workflows: https://docs.n8n.io/hosting/scaling/queue-mode/ , https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.wait/ . A Wait longer than 65 s stores the execution in the DB, so it survives restarts. Git-based source control is an Enterprise/Business feature: https://docs.n8n.io/source-control-environments/ . The Python Code node runs in task runners and cannot use arbitrary pip packages without a custom runner image: https://docs.n8n.io/hosting/configuration/task-runners/
- Supabase Queues: "Postgres-native durable Message Queue … built on pgmq"; "A Message is delivered exactly once to a consumer within a customizable visibility window" (docs updated 18 Nov 2026). https://supabase.com/docs/guides/queues . pg_cron: https://supabase.com/docs/guides/cron
- DBOS: "timeouts are durable: they are stored in the database and persist across restarts". It also provides durable sleep, workflow IDs as idempotency keys, and queues with concurrency/partition keys. https://docs.dbos.dev/python/tutorials/workflow-tutorial , https://docs.dbos.dev/python/tutorials/queue-tutorial
- Inngest pricing: Free plan $0 with 50k executions/month, Pro $99/mo. https://www.inngest.com/pricing
- Temporal Python SDK: https://docs.temporal.io/develop/python ; Hatchet: https://docs.hatchet.run ; Restate: https://docs.restate.dev

## Criteria table
| Criterion | n8n self-hosted | Supabase Queues + pg_cron + worker | DBOS (Python, on Supabase PG) | Temporal | Inngest | Hatchet | Restate |
|---|---|---|---|---|---|---|---|
| Durable timers / waits for an Owner over hours or days | Wait node (persisted) | DIY state table + pg_cron | `sleep`, `recv` with timeout | Timers, signals | `step.sleep`, `waitForEvent` | durable sleep / events | durable timers, awakeables |
| Retries / idempotency | per-node retry; idempotency DIY | DIY (read_ct, archive) | step retries; workflow ID = idempotency key | built-in | built-in; event idempotency key | built-in | built-in |
| Exactly-once handling of an event | no | within the visibility window only | exactly-once workflow start per ID; steps at-least-once | per workflow ID | dedupe key (24h) | dedupe keys | yes, via journal |
| Per-Merchant routing / concurrency | DIY | one queue per tenant, or DIY | queue partition/concurrency | task queues | concurrency `key` | concurrency keys | virtual objects keyed per tenant |
| Typed code in PRs + CI | JSON workflows, weak | Python, yes | Python, yes (tests run on local PG) | yes (test server) | yes (dev server) | yes | yes |
| Add a flow without touching others | new workflow | new queue + handler | new decorated function | new workflow | new function | new task | new service |
| Observability | execution UI | SQL / logs | system tables; Conductor UI (paid tiers) | Web UI | dashboard | dashboard | UI/CLI |
| Hosting / cost | free self-host; SaaS use needs a license | included in Supabase | library (MIT); no extra infra | self-host cluster or Cloud (paid) | Free 50k exec/mo | OSS self-host / cloud | OSS single binary / cloud |
| Ops burden for students | medium (Redis, workers) | low | low | high | low (cloud) | medium | medium |
| Ramp-up | days | days, but semantics are hand-built | ~days | 1–2 weeks (determinism rules) | days | days | ~week |

Cells without a direct link above come from each vendor's linked docs and are [INFERENCE] at summary level.

## Implications for the decision tickets (#8)
- Using n8n as the runtime engine of the Recommendation SaaS raises a license question. Confirm with license@n8n.io, or limit n8n to internal tooling or a demo.
- To keep the stack "Supabase + one FastAPI app", DBOS and plain pgmq are the only options that add no service. DBOS covers the COD-reminder and Owner-approval waits without hand-built state machines.
- Hosted engines (Inngest free tier) trade operational burden for a third-party dependency and quota limits. Temporal's ramp-up is the riskiest within 1 month.
