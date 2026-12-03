# Which Egyptian couriers report delivery and COD payment status by API or webhook?

Ticket: [#18](https://github.com/ahmed-alqasaby/dabarha/issues/18) · Map: [#15](https://github.com/ahmed-alqasaby/dabarha/issues/15)

## Decision question

For each courier a Daberha Merchant might use (Bosta, Mylerz, Aramex, J&T Express, R2S), can Daberha create the shipment, receive its delivery status automatically (webhook or polling), read a clean failed-attempt reason, and read COD-collected/settled amounts — all by API — or does a step stay a manual job for Staff? And how does each courier's status map onto the repo's `delivery_result` (`no_answer` / `refused` / `rescheduled` / `delivered`) and `order_outcome` (`pending` / `delivered` / `refused` / `no_answer` / `returned`) enums?

**What would flip the recommendation:** a courier publishing a structured failed-attempt-reason enum or a COD-settlement API that this search did not find (most promising candidate: Mylerz's full status-code table, which exists but was only visible as a paywalled slide deck).

## Answer

1. **Bosta** is the only courier of the five with a fully public, self-serve, structured API: shipment creation, a real push **webhook on every status change**, and a documented `exceptionCode` table for failed attempts. It is the easiest courier for Daberha to integrate and the only one whose data cleanly auto-fills `delivery_attempts.result`. *(Verified — official docs.)*
2. **Bosta does not send a single "outcome" field** — Daberha must derive `order_outcome` itself from the sequence of webhook events (final `state` + `exceptionCode` history), because Bosta's own model is a state machine with ~20 states, not a 4-value enum. *(Verified, inference from the docs' own state table.)*
3. **Aramex** has a long-standing, official SOAP API (`CreateShipments`, `TrackShipments`) and supports a COD amount on shipment creation, but `TrackShipments` returns free-text checkpoint events (`UpdateCode` + `UpdateDescription`), not a small closed set of failure reasons — mapping to `delivery_result` needs text-pattern matching Staff should spot-check, not a lookup table. *(Verified for the shape of the API; the exact `UpdateCode` dictionary was not found in a document this search could open — Unverified.)*
4. **Mylerz** has a documented order-creation API and a package-status-polling endpoint, but this search could not reach a public, authoritative table of its status codes (the one PDF that claims to list them is a 2022 Slideshare upload, not Mylerz's own site) — treat the status mapping as **Unverified** until someone opens a Mylerz sandbox account and reads the real codes. No evidence of a push webhook was found; integrators appear to poll. *(First-party claim for the endpoints; Unverified for status codes and push support.)*
5. **J&T Express Egypt** exposes order creation and does push shipment-status webhooks, but — per a carrier-integration platform's own setup guide — the webhook has to be manually arranged with a J&T account manager; it is not self-serve from public docs, and no failed-attempt-reason table was found. *(First-party claim for existence; Secondary for the manual-registration detail.)*
6. **R2S appears to no longer be an operating company.** Three independent company-data sources (PitchBook, RocketReach, LinkedIn's own "About" copy) describe R2S Logistics in the past tense or mark it "no longer active" / "Out [of business]", consistent with roughly 2023. No API docs, developer portal, or recent integration announcement after 2021 was found. **Recommendation: drop R2S from the courier list the demo targets**; it was likely named from older market knowledge. *(Secondary, from three independent data aggregators — strong enough to act on, but no courier-side shutdown notice was found to make it Verified.)*
7. **COD settlement (the courier actually paying the Merchant) is manual everywhere.** None of the four live couriers' public APIs expose "cash settled to your bank account" — only Bosta's webhook carries the *collected-on-the-door* `cod` amount at the moment of delivery. The reconciliation between "courier says they collected X" and "X actually hit the Merchant's bank account" is a statement/invoice the Owner or Staff downloads from each courier's own dashboard. *(Verified for Bosta's webhook field; First-party claim / absence-of-evidence for the other three and for settlement generally.)*
8. **For the 24 Dec demo, only Bosta gives Daberha a clean, buildable, same-day integration** (creation + webhook + typed exception codes). Aramex is buildable but its failure reasons need a translation table Staff should audit early. Mylerz and J&T need a live sandbox account before anyone can trust their status codes. R2S should not be built against.

## Evidence

| Claim | Grade | Source |
|---|---|---|
| Bosta: order creation via `POST /api/v2/deliveries`, webhook fires on every status change (not on creation), carries `state`, `exceptionCode`, `exceptionReason`, `numberOfAttempts`, `cod` (only at Delivered) | Verified | [Bosta docs — webhook](https://docs.bosta.co/docs/how-to/get-delivery-status-via-webhook/), [Bosta docs — create delivery](https://docs.bosta.co/docs/how-to/create-your-first-delivery/) |
| Bosta state table (20 state codes) and 2 exception-reason tables (forward NDR codes 1–14,100,101; return NDR codes 20–30,100,101) | Verified | same, Bosta webhook doc |
| Bosta has no single "final outcome" field; `Delivered` (45), `Returned to business`/`Returned to stock` (46/60), `Lost`/`Damaged`/`Terminated` (100/101/48) are separate terminal states the integrator must classify | Verified (inference from the state table itself) | same |
| Aramex: official SOAP services — Shipping (`CreateShipments`, `PrintLabel`, `CreatePickup`, `CancelPickup`), Tracking (`TrackShipments` → `UpdateCode`/`UpdateDescription`/`ProblemCode`), Rate, Location; `PaymentType` "C" = Collect (COD), `CashOnDeliveryAmount` field on shipment | Verified (operation/field names cross-checked against Aramex's own PDF manuals' titles and an independent SDK's generated types) | [Aramex Developer Solutions Center](https://www.aramex.com/eg/en/developers-solution-center/aramex.com-platform), API summary reproduced from the manuals: [NBOX help mirror](https://portal.nbox.qa/help/aramex-api) (Secondary — third-party mirror, Aramex's own PDF manuals 403'd for direct fetch) |
| Aramex's exact `UpdateCode` dictionary (which checkpoint codes mean refused/no-answer/rescheduled) | Unverified | not found in any document this search could open; the manual PDFs on aramex.com returned HTTP 403 to automated fetch |
| Aramex COD settlement/payout reporting via API | Unverified (absence of evidence) | not mentioned in any manual summary or SDK found |
| Mylerz: order creation `POST /api/orders/addorders`, status via `POST /api/packages/GetPackageListStatus`, AWB/cancel/pickup endpoints, OAuth2 password-grant auth | First-party claim | community SDK mirroring the official contract: [shipbridge-mylerz API.md](https://github.com/mohamedhekal/shipbridge-mylerz/blob/main/docs/API.md); endpoint existence corroborated by Mylerz's own Swagger UI: [integration.mylerz.net/swagger](https://integration.mylerz.net/swagger/ui/index) and ASP.NET help pages (`mobile.mylerz.net/Help`, `GetNextStatus`) |
| Mylerz full status-code table (what each `StatusID`/package state means) | Unverified | only lead found is a 3rd-party 2022 Slideshare PDF, not Mylerz's own site; not opened |
| Mylerz push webhook support | Unverified (absence of evidence) | no webhook-registration doc found; all documented endpoints are request/response (polling pattern) |
| J&T Express Egypt: order API + push status webhook exists but webhook must be registered manually with J&T's account team; no self-serve failed-reason table documented | Secondary | [Carriyo carrier guide — J&T Express (Egypt)](https://carriyo.com/docs/guides/carriers/j-t-express-egypt) (a third-party multi-carrier platform's own integration notes, current as of their "Updated December 2, 2026" page) |
| J&T Egypt has an "Open Platform" developer portal | First-party claim | [open.jtjms-eg.com](https://open.jtjms-eg.com/) / [open.jtexpress.co](https://open.jtexpress.co/) (both JS-rendered; page text could not be read, only confirmed to exist and require a merchant account) |
| R2S Logistics: founded 2015/2016, described as "(2016–2023)" in its own LinkedIn About text; PitchBook lists company Status as "Out [of business]"; RocketReach says "the company is no longer active" | Secondary (3 independent company-data aggregators, one quoting the company's own LinkedIn copy) | [LinkedIn](https://linkedin.com/company/10399384), [PitchBook](https://pitchbook.com/profiles/company/489999-52), [RocketReach](https://rocketreach.co/r2s-profile_b7aaa9dfc53b8b21) |
| No R2S developer-API documentation or integration announcement newer than 2021 found | Unverified (absence of evidence) | search only surfaced a 2020 "Approcks" partnership post and tracking-aggregator pages (ClickPost) with no working docs link |
| No courier among the four live ones publicly documents a "money settled to Merchant's bank account" API; Bosta's webhook `cod` field is door-side collection only, at `Delivered` state | Verified for Bosta's field scope (it's explicitly documented as "only in Delivered state"); absence-of-evidence for the others | Bosta webhook doc (above); no settlement endpoint found in Aramex, Mylerz, or J&T materials reviewed |

## Mapping to the repo's enums

`delivery_attempts.result`: `no_answer` / `refused` / `rescheduled` / `delivered`
`orders.outcome`: `pending` / `delivered` / `refused` / `no_answer` / `returned`

### Bosta → Daberha (the one mapping built from a real, open status table)

| Bosta signal | `delivery_result` | Notes |
|---|---|---|
| `state` 45 (Delivered) | `delivered` | also sets `order_outcome = delivered` |
| `exceptionCode` 7 "Customer is not answering" | `no_answer` | |
| `exceptionCode` 1 "Retry delivery - customer not in address" | `no_answer` | closest existing value; Bosta itself schedules a retry |
| `exceptionCode` 3 "Postponed - customer requested postponement" | `rescheduled` | |
| `exceptionCode` 2 "Retry delivery - customer changed address" | `rescheduled` | |
| `exceptionCode` 8 "Cancellation - customer refuses to receive the shipment" | `refused` | |
| `exceptionCode` 4 "Cancellation - customer wants to open the shipment" | `refused` | treat as refusal pending Staff follow-up; Bosta's own open-package flow is separate |
| `exceptionCode` 5/12/13/14 (address/phone data problems) | *(no clean fit — see below)* | not a Shopper-side outcome; it is a data-quality problem |
| `state` 46 "Returned to business" / `state` 60 "Returned to stock" | — | sets `order_outcome = returned`, after however many `delivery_attempts` rows preceded it |
| `state` 100 Lost, 101 Damaged, 102 Investigation, 48 Terminated, 104 Archived, 105 On hold | — | none map to the 4-value enum or to `order_outcome`; these are the cases that must stay a Staff queue, not an automatic write |

The repo's 4-value `delivery_result` was clearly designed around exactly the shape Bosta exposes (no_answer/refused/rescheduled/delivered mirror Bosta's forward-exception vocabulary almost one-for-one) — this is a good sign for Bosta-first integration, and a warning that **Aramex's and Mylerz's richer/vaguer status sets will not fit this enum without a lossy translation table that Staff should periodically audit** (e.g., Aramex's free-text checkpoints, Bosta's own data-quality exceptions above).

### Aramex, Mylerz, J&T → Daberha

Cannot be filled in with the same confidence: Aramex's `UpdateDescription` is free text (needs a maintained keyword table, e.g. "returned to shipper" → `returned`, "refused" → `refused`); Mylerz's and J&T's actual status vocabularies were not found in an open, authoritative document in this pass. Building a translation table for these three requires either a live sandbox account (Mylerz, J&T) or successfully opening Aramex's own PDF manual (blocked by a 403 on automated fetch — a human on a browser should be able to download it directly).

## What stays manual for Staff, by courier

- **Shopper-side data-quality exceptions** (wrong/unclear address or phone, on all couriers): a human must call or message the Shopper — no courier's API resolves this automatically.
- **COD settlement/payout reconciliation** (all four couriers): matching "courier says it collected ₴X from Shoppers this week" to "X actually arrived in the Merchant's bank account" is a statement/invoice a Staff member or Owner downloads from each courier's own dashboard; no API for this was found anywhere.
- **Aramex and Bosta's ambiguous terminal states** (Lost, Damaged, Investigation, On hold, Terminated, Archived for Bosta; any checkpoint Aramex's text table doesn't clearly classify): needs a Staff decision, not an automatic enum write.
- **Mylerz and J&T end-to-end**, until their actual status vocabularies are confirmed against a live account: until then, Staff should treat courier status as "read it off the courier's own tracking page", same as today.
- **R2S: everything** — the company looks to no longer operate; do not plan an integration.

## What I could not verify

- The exact Aramex `UpdateCode`/`UpdateDescription` dictionary (official PDF manuals returned HTTP 403 to automated fetch; a human should download them directly from aramex.com/eg/en/developers-solution-center).
- Mylerz's full package-status code table (only lead is a non-official 2022 slide deck).
- Whether Mylerz supports a push webhook at all, versus polling only.
- The structure of J&T Express Egypt's webhook payload and its failed-attempt-reason vocabulary (their developer portal is JS-rendered and requires a merchant login to see full docs).
- Whether R2S has formally ceased operating (strong secondary evidence from 3 data aggregators, but no first-party shutdown notice found) — it may have quietly rebranded; worth one direct check (call the number Merchants may already have) before fully ruling it out.

## Next action

Open one real sandbox/trial account each with Mylerz and J&T Express Egypt (both require a merchant signup to see full docs) and download Aramex's official Shipping/Tracking manuals directly in a browser (not an automated fetch) to replace the three "Unverified" rows above with Verified ones. Build the Bosta integration first — it is the only one ready today.

## Glossary

- **Courier**: the company that physically picks up and delivers packages (Bosta, Mylerz, Aramex, J&T, R2S are all couriers).
- **Webhook**: the courier's system calling Daberha's server automatically whenever a shipment's status changes, instead of Daberha having to repeatedly ask ("poll").
- **Polling**: Daberha repeatedly asking the courier's API "what's the status now?" instead of waiting for the courier to notify it.
- **AWB (Air Waybill)**: the courier's own tracking/shipment number (Aramex's term; Bosta calls it `trackingNumber`).
- **NDR (Non-Delivery Report)**: the courier's name for "we tried to deliver and could not" — Bosta's `exceptionReason`/`exceptionCode`.
- **COD (Cash on Delivery)**: the Shopper pays cash to the courier at the door instead of paying online in advance.
- **Settlement**: the courier transferring the cash it collected from Shoppers into the Merchant's bank account, usually on a schedule (e.g. weekly), reconciled against a statement.
- **SOAP API**: an older, XML-based way of calling a remote API (Aramex's shipping API uses this, instead of the more common JSON/REST style Bosta and Mylerz use).
