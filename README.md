# Daberha demo: WhatsApp → Postgres → Jais-3 → WhatsApp

A Shopper messages the Merchant's WhatsApp number; Daberha answers in Egyptian Arabic from the catalog, using
`Jais-3-0.9B` on local Ollama. No n8n: a FastAPI webhook and a Postgres outbox worker
([ADR-0001](docs/adr/0001-postgres-coordination-not-n8n.md)).

```mermaid
sequenceDiagram
  participant S as Shopper (WhatsApp)
  participant M as Meta Cloud API
  participant CF as Cloudflare tunnel
  participant API as FastAPI :8088
  participant DB as Postgres (ERD + events)
  participant W as worker
  participant J as Ollama / Jais-3
  S->>M: message
  M->>CF: POST /webhooks/meta (X-Hub-Signature-256)
  CF->>API: forward
  API->>DB: customer, conversation, message, event (one tx)
  API-->>M: 200
  W->>DB: claim event (FOR UPDATE SKIP LOCKED)
  W->>M: mark read + typing…
  W->>DB: history + catalog
  W->>J: /api/generate (Jais chat template)
  W->>M: send reply
  W->>DB: outbound message, customer_interactions
```

| Path | What |
|---|---|
| `db/001_schema.sql` | Tables from `daberha_new_erd`, price/total triggers, `events` outbox |
| `db/002_seed.sql` | Demo catalog (6 products, 15 variants) |
| `app/main.py` | `GET /webhooks/meta` handshake, `POST /webhooks/meta` signed intake |
| `app/worker.py` | Outbox worker; `message.received` handler |
| `app/llm.py` | Jais-3 prompt rendering + Ollama call |
| `app/tunnel.py` | Cloudflare tunnel + registers the callback URL with Meta |

## 1. Meta app (once)

1. [developers.facebook.com/apps](https://developers.facebook.com/apps) → **Create app** → use case
   *Connect with customers through WhatsApp* → pick or create a business portfolio.
2. **WhatsApp → API Setup**: note the **WhatsApp Business Account ID**. Under *To*, add your own WhatsApp
   number and confirm the code: in development mode the test number only messages listed recipients.
3. **App settings → Basic**: **App ID** and **App secret**.
4. Token: Business settings → **System users** → add an admin system user → assign the app and the WhatsApp
   account → **Generate token** with `whatsapp_business_messaging` and `whatsapp_business_management`.
   (The temporary token on API Setup also works, for 24 h.)
5. `cp .env.example .env` and fill in `META_APP_ID`, `META_APP_SECRET`, `WHATSAPP_TOKEN`, `WHATSAPP_WABA_ID`,
   and any random `META_VERIFY_TOKEN` (`openssl rand -hex 16`).

## 2. Run

```sh
docker compose up -d --wait        # Postgres + pgvector on 127.0.0.1:5433, schema and seed on first start
uv run python -m app               # API on 127.0.0.1:8088
uv run python -m app.worker        # second terminal
uv run python -m app.tunnel        # third terminal
```

Then message the test number from the phone you added in step 2.

## 3. How Meta gets the tunnel URL

`cloudflared tunnel --url http://127.0.0.1:8088` creates a *quick tunnel* with a random
`https://<words>.trycloudflare.com` hostname, **new on every start**. Meta only knows one callback URL per app,
so `app/tunnel.py` re-points it on every run:

1. Starts `cloudflared`, reads the hostname from its log.
2. Polls `GET https://<host>/webhooks/meta?hub.mode=subscribe&hub.verify_token=…&hub.challenge=…` until our
   API echoes the challenge through the tunnel (new hostnames take a few seconds to resolve). Meta runs the same
   handshake next and refuses URLs that fail it.
3. `POST /{app-id}/subscriptions` with the app token `APP_ID|APP_SECRET`, `object=whatsapp_business_account`,
   `callback_url=https://<host>/webhooks/meta`, `verify_token`, `fields=messages`. This is the same as
   **WhatsApp → Configuration → Callback URL / Verify token → Verify and save**, then subscribing the
   `messages` field. The dashboard shows the new URL afterwards.
4. `POST /{waba-id}/subscribed_apps`: the WhatsApp account delivers its events to this app, and any per-account
   override URL is cleared so the app URL above is the one used.

Every `POST` from Meta carries `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with the app secret); the API
rejects unsigned or mis-signed bodies with 401. Redeliveries of the same message id are dropped by the
`events.dedupe_key` unique key.

**Manual alternative**: start `cloudflared tunnel --url http://127.0.0.1:8088`, paste
`https://<host>/webhooks/meta` and your verify token into WhatsApp → Configuration, verify, and subscribe
`messages`. Repeat whenever the hostname changes.

**Stable URL**: with a domain on Cloudflare, a named tunnel keeps one hostname, so Meta is set once:

```sh
cloudflared tunnel login
cloudflared tunnel create daberha
cloudflared tunnel route dns daberha wa.example.com
cloudflared tunnel run --url http://127.0.0.1:8088 daberha
uv run python -m app.tunnel --url https://wa.example.com   # registers once
```

## Inspect

```sh
docker compose exec db psql -U daberha -c "select direction, text from messages order by created_at"
docker compose exec db psql -U daberha -c "select id, status, attempts, last_error from events order by id"
```

## Limits of this demo

- Single Merchant: no `merchant_id` yet ([ADR-0002](docs/adr/0002-merchant-tenancy-from-day-one.md)).
- Stock is decided in code: the model only sees in-stock variants, and a message asking for a sold-out variant
  gets a code-written reply. Prices are still written by the model from its prompt, with no reply check yet
  (architecture §6 has code fill numbers into slots); the 0.9B model sometimes mixes them up.
- Catalog lookup is keyword overlap; `product_embeddings` (pgvector) is in the schema but not filled.
- No Inference log rows; text messages only (voice notes get a fixed reply).
