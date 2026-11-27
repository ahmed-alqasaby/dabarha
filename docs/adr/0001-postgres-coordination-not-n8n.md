---
status: proposed
---

# Postgres is the coordination layer, not n8n

Modules coordinate only through Supabase Postgres: a domain service writes its state change and an outbox event in one transaction; one Python worker claims events with `FOR UPDATE SKIP LOCKED` and dispatches them to handlers registered in code; every wait (COD reminders, Owner decisions, scheduled runs) is a row in `timers`. We dropped n8n, which Plan v2 made the orchestrator, because its flow logic lives in JSON graphs outside code review and CI, its Wait nodes split flow state between n8n and Supabase, its per-workflow polling of `events` has no claim lock, and each new module or Merchant means editing several graphs. n8n's licence was not the reason: backend use where Merchants never build workflows is allowed under the free Community licence.

## Considered options

- **n8n as orchestrator (Plan v2).** Fastest first wiring and a free run-history UI; rejected for the reasons above.
- **n8n at the edges only** (webhooks in, alerts out). Workable, but adds a second runtime for little gain once webhooks are a FastAPI route.
- **DBOS, Temporal, Inngest, Hatchet, Restate.** DBOS gives the same guarantees as a library on the same Postgres and remains the upgrade path; the others add a server or a paid cloud and more ramp-up than a 4-week build allows.

## Consequences

The team writes the dispatcher, timers and retry code (a few hundred lines) and builds the flow-trace page itself instead of using n8n's execution view.
