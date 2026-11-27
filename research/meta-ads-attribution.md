# Can Daberha read a Merchant's Meta ad spend and campaign results, and tie them to DM/WhatsApp orders?

Ticket: [ahmed-alqasaby/dabarha#3](https://github.com/ahmed-alqasaby/dabarha/issues/3) · Map: [#1](https://github.com/ahmed-alqasaby/dabarha/issues/1) · Researched 2026-11-27 against Graph/Marketing API v27.0 docs.

## Short answer

**Yes. Three Meta APIs cover it, and each needs its own permission.**

1. **Read spend and results** with the Marketing API **Ads Insights** edge (`/{ad-account|campaign|adset|ad}/insights`). It returns `spend`, `impressions`, `clicks` and `actions`, including `onsite_conversion.messaging_conversation_started_7d`. Needs `ads_read`.
2. **Tie a chat to an ad.** When a Shopper taps a Click-to-WhatsApp or Click-to-Instagram-Direct ad, the first message's webhook carries a `referral` object: WhatsApp sends `source_id` (= ad ID) plus `ctwa_clid` (the click ID); Instagram sends `ad_id`. Daberha stores it on the conversation, then joins conversation → order → ad → ad set → campaign.
3. **Send orders back to Meta (optional)** with the **Conversions API for Business Messaging** (`action_source: business_messaging`), using `ctwa_clid` for WhatsApp or the IGSID for Instagram. It supports COD-relevant events: `OrderCreated`, `OrderDelivered`, `OrderReturned`, `Purchase`.

**Demo (Merchant = the team's own business):** Standard Access with no App Review works when every user has a role on the app. The Marketing API **sandbox ad account returns no Insights and serves no ads**, so a real spend → chat → order chain needs a small real ad on a real ad account.

**Multi-tenant SaaS:** needs Business Verification, App Review (Advanced Access for each permission), and the Marketing API Access Tier "Full access" (500 calls in 15 days). Per-Merchant tokens come from Facebook Login for Business / Embedded Signup.

## Glossary (plain words)

| Term | Meaning |
|---|---|
| Ad account → campaign → ad set → ad | Meta's ad hierarchy. Spend is billed per ad account; an ad has one ID that shows up in chat referrals. |
| Insights | Meta's reporting API: numbers per ad object for a date range. |
| CTWA / CTD | "Click-to-WhatsApp" / "Click-to-Instagram-Direct" ads: tapping the ad opens a chat with the Merchant instead of a website. |
| `referral` | A block Meta attaches to the first chat message when that chat came from an ad. |
| `ctwa_clid` | A unique ID for one tap on a Click-to-WhatsApp ad. |
| IGSID / PSID | Instagram- or Page-scoped user ID: the per-business ID of a Shopper in a chat. |
| Conversions API (CAPI) | A server-to-server API that tells Meta "this conversion happened", so Meta's ad reports and optimisation count it. |
| Dataset | A Meta container that receives CAPI events; owned by the Merchant's business. |
| Attribution window | How long after a click or view Meta still credits a conversion to the ad (e.g. `7d_click`). |
| Standard / Advanced Access | Standard: the app only works for people with a role on it (admin/dev/tester). Advanced: works for anyone; needs App Review + Business Verification. |
| Marketing API Access Tier | A separate Marketing-API-only gate: "Limited" (default, dev-level rate limits) vs "Full". |
| Tech Provider | Meta's name for an app that serves other businesses' assets (Daberha serving Merchants). |
| BISU token | Business Integration System User token: a long-lived token scoped to one onboarded client (Merchant), issued through Facebook Login for Business / Embedded Signup. |

## Evidence

### 1. Reading spend and campaign results (Ads Insights API)

| Claim | Detail | Source | Grade |
|---|---|---|---|
| The Insights edge exists on every ad object | `/{ad-account-id}/insights`, `/{campaign-id}/insights`, `/{ad-set-id}/insights`, `/{ad-id}/insights`. Defaults to roughly the last 30 days; the default fields are `impressions` and `spend`. | [Ads Insights API](https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights) | Verified |
| Permission | `ads_read` (or `ads_management`) | same | Verified |
| Fields available | `spend`, `impressions`, `clicks`, `inline_link_clicks`, `actions` (list of AdsActionStats), `cost_per_action_type`, `attribution_setting`, … | [Ad Account Insights reference](https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/insights) | Verified |
| Messaging action types reported in `actions` | `onsite_conversion.messaging_conversation_started_7d` ("Messaging Conversations Started"), `onsite_conversion.messaging_first_reply` ("New Messaging Conversations"), `onsite_conversion.messaging_block`, `onsite_conversion.messaging_user_subscribed`, `onsite_conversion.purchase` | [Ads Action Stats reference](https://developers.facebook.com/docs/marketing-api/reference/ads-action-stats/) | Verified |
| Messaging ads optimise for conversations | CTWA/CTD ad sets use `optimization_goal=CONVERSATIONS` under `OUTCOME_ENGAGEMENT` | [Click to WhatsApp](https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-whatsapp), [Click to Instagram](https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-instagram) | Verified |
| History | `date_preset=maximum` returns at most 37 months; a start date older than 37 months gives error 3018 | [Ad Account Insights reference](https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/insights) | Verified |
| Large pulls | Asynchronous report runs exist for heavy queries | [Insights limits & best practices](https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights/best-practices) | Verified |

### 2. Attribution windows (Meta's own crediting)

| Claim | Detail | Source | Grade |
|---|---|---|---|
| Window parameter | `action_attribution_windows` takes values such as `1d_view`, `1d_click`, `7d_click`, `28d_click`, `1d_ev`, `default` | [Ad Account Insights reference](https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/insights) | Verified |
| 7-day-view and 28-day-view removed | Since **12 Jan 2026**, `7d_view` and `28d_view` are no longer returned. 1d click, 7d click, 28d click, 1d engaged view, 1d view and `default` remain. Unique-count and hourly breakdowns are limited to 13 months; frequency breakdowns to 6 months. | [Meta dev blog, 16 Oct 2025](https://developers.facebook.com/blog/post/2025/10/16/ads-insights-api-metric-availability-updates/) | Verified (first-party announcement) |
| API now mirrors Ads Manager | Since 10 Jun 2025, `use_unified_attribution_setting` and `action_report_time` are ignored. Results follow each ad set's attribution setting, with `action_report_time=mixed`. | [Insights best practices: "Discrepancy with Ads Manager"](https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights/best-practices) | Verified |
| CAPI events must be fresh | `event_time` may be at most 7 days before sending; otherwise the whole batch is rejected | [CAPI server event parameters](https://developers.facebook.com/documentation/ads-commerce/conversions-api/parameters/server-event) | Verified |
| Matching without a click ID is limited | Without `ctwa_clid`, hashed matching (phone, email, …) attributes only to ad interactions from the **past 7 days**, works only in "a subset of countries", and is "not guaranteed". `external_id` alone is ignored. | [CAPI for Business Messaging](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified |

### 3. Tying a chat to an ad (messaging webhooks)

| Claim | Detail | Source | Grade |
|---|---|---|---|
| WhatsApp Cloud API `referral` on CTWA messages | Fields: `source_url`, `source_id` (= **ad ID**), `source_type: "ad"`, `body`, `headline`, `media_type`, `image_url`/`video_url`/`thumbnail_url`, `ctwa_clid`, `welcome_message.text`. Present only on messages sent via a CTWA ad. | [WhatsApp `messages` webhook – text](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages/text) | Verified |
| Status-ad gap | For ads shown in **WhatsApp Status**, `ctwa_clid` is omitted entirely (`source_id` is still sent) | same | Verified |
| WhatsApp usernames | `wa_id`/`from` (phone) can be absent when the user has adopted a username. Use `user_id`/`from_user_id` (business-scoped user ID). | same | Verified |
| Instagram `referral` on CTD messages | Fields: `ref`, `ad_id`, `source: "ADS"`, `type: "OPEN_THREAD"`, `ads_context_data` (ad title, photo/video URL). Both the Messenger-Platform IG API and **Instagram API with Instagram Login** ("Business Login for Instagram") deliver it. | [IG Messaging webhooks](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/webhooks), [IG Platform webhook examples](https://developers.facebook.com/documentation/instagram-platform/webhooks/examples) | Verified |
| IG `messaging_referral` | A separate event fires when an existing conversation is reopened via an `ig.me` link with a `ref` parameter. It is not an ad signal. | [IG Messaging webhooks](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/webhooks) | Verified |
| No ad ID → campaign mapping in the webhook | The webhook carries only the ad ID. Ad set and campaign come from a Marketing API lookup (`/{ad-id}?fields=adset_id,campaign_id`) or from Insights rows at `level=ad`. | Inferred from the webhook payloads + [Insights API](https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights) | [INFERENCE] |

### 4. Sending orders back (Conversions API for Business Messaging)

| Claim | Detail | Source | Grade |
|---|---|---|---|
| Endpoint | `POST /{DATASET_ID}/events` with `action_source: "business_messaging"` and `messaging_channel: whatsapp \| instagram \| messenger` | [CAPI for Business Messaging](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified |
| Dataset per asset | `POST /{WABA_ID}/dataset`, `POST /{IG_USER_ID}/dataset` or `POST /{PAGE_ID}/dataset` creates the dataset, or returns the existing one. The business (Merchant) owns it. One dataset per Page. | same | Verified |
| Identifiers | WhatsApp: `user_data.whatsapp_business_account_id` + `ctwa_clid`. Instagram: `user_data.instagram_business_account_id` + `ig_sid`. | same | Verified |
| Supported events | Purchase, LeadSubmitted, InitiateCheckout, AddToCart, ViewContent, **OrderCreated, OrderShipped, OrderDelivered, OrderCanceled, OrderReturned**, CartAbandoned, QualifiedLead, RatingProvided, ReviewProvided | same (FAQ) | Verified |
| Optimisation | Purchase optimisation is available for click-to-Messenger and click-to-WhatsApp ads, **not for Instagram** (IG ads optimise for conversations only) | same (FAQ) | Verified |
| Dedup is on the sender | "Meta does not assist with deduplicating events" for business messaging | same (FAQ) | Verified |
| Partner tagging | Use one app for all clients and set `partner_agent` | same (FAQ) | Verified |

### 5. Permissions

| Capability | Permission(s) | Source | Grade |
|---|---|---|---|
| Read Insights | `ads_read` (`ads_management` also works); feature **Marketing API Access Tier** | [Marketing API Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization) | Verified |
| Create CTWA ads via API (not needed to read) | `ads_management`, `pages_manage_ads`, `pages_read_engagement`, `pages_show_list` | [Click to WhatsApp](https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-whatsapp) | Verified |
| WhatsApp messaging for clients | Advanced `whatsapp_business_messaging` + `whatsapp_business_management` | [Become a Tech Provider](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers) | Verified |
| WhatsApp CAPI | Advanced `whatsapp_business_management` + `whatsapp_business_manage_events` + Marketing API Access Tier. `manage_events` is auto-approved on request if `whatsapp_business_messaging` is already Advanced. | [CAPI for Business Messaging](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified |
| ⚠ Conflicting Meta guidance | The WhatsApp App Review page says to request `whatsapp_business_manage_events` "only if you are using the Marketing Messages API … with Conversions API", but the CAPI-for-BM guide lists it as required for CTWA. | [WhatsApp App Review](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/app-review) vs CAPI BM guide | Verified (conflict) |
| Instagram messaging (Messenger-Platform route) | `instagram_basic`, `instagram_manage_messages`, `pages_manage_metadata`, `pages_read_engagement`, `pages_show_list`; `business_management` as a dependency | [IG webhook fields](https://developers.facebook.com/documentation/instagram-platform/webhooks/fields), [IG App Review – apps for other businesses](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/app-review/apps-for-other-businesses) | Verified |
| Instagram messaging (Instagram Login route) | `instagram_business_basic`, `instagram_business_manage_messages` | [IG webhook fields](https://developers.facebook.com/documentation/instagram-platform/webhooks/fields) | Verified |
| Instagram CAPI | Advanced `instagram_manage_events` (auto-approved if `instagram_manage_messages` is Advanced) + Marketing API Access Tier | [CAPI for Business Messaging](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified |
| `ads_read` only through Facebook Login | The Facebook Login for Business permission table lists `ads_read`/`ads_management` for user and BISU tokens. The Instagram-Login permissions are `instagram_business_*` only. So an Instagram-Login-only integration cannot read ad spend. | [Facebook Login for Business](https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business), [IG webhook fields](https://developers.facebook.com/documentation/instagram-platform/webhooks/fields) | [INFERENCE] from both tables |

### 6. App Review, Advanced Access, Business Verification

| Claim | Detail | Source | Grade |
|---|---|---|---|
| Standard Access = role users only | Standard-Access permissions can only be granted by people with a role on the app; all permissions start at Standard automatically | [Access Levels](https://developers.facebook.com/documentation/development/graph-api/overview/access-levels) | Verified |
| Advanced Access needs Business Verification | "Business Verification is required to get Advanced Access"; App Review per permission | same; [Business Verification](https://developers.facebook.com/documentation/development/release/business-verification) | Verified |
| No verification for own-use | Apps used only by role holders need no verification | [Business Verification](https://developers.facebook.com/documentation/development/release/business-verification) | Verified |
| Own vs others' ad accounts | Managing **your own** ad account: Standard `ads_read`/`ads_management` is enough. **Other people's** accounts: Advanced Access needed. | [Marketing API Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization) | Verified |
| Access Tier "Full" | Requires ≥500 Marketing API calls in 15 days with <15 % errors in the last 500 calls. The CAPI-BM page still says 1,500 calls / <10 % in its sub-bullets, while its own banner says 500. | [Marketing API Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization), [CAPI for BM](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified (docs inconsistent; Authorization page is newer) |
| Limited tier is dev-only | "Heavily rate-limited per ad account. For development only. Not for production apps running for live advertisers." 1 system user + 1 admin system user (Full: 10 + 1). | [Marketing API Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization) | Verified |
| App Review content | Separate screencast + written description **per permission**. WhatsApp review averages ~24 h. IG review wants to see an automated reply within 30 s, human escalation, and unsent-message handling. | [WhatsApp App Review](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/app-review), [IG App Review](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/app-review/apps-for-other-businesses) | Verified / first-party claim (24 h) |
| Access Verification retired | Since 9 Oct 2026 Meta no longer requires the separate Tech-Provider Access Verification. **Business Verification and App Review still required.** | [Meta dev blog, 9 Oct 2026](https://developers.facebook.com/blog/post/2026/10/09/retiring-access-verification-for-tech-provider-apps) | Verified |
| Annual Data Use Checkup | Required for any Advanced Access permission | [Access Levels](https://developers.facebook.com/documentation/development/graph-api/overview/access-levels) | Verified |

### 7. What works in development mode / with test ad accounts

| Claim | Detail | Source | Grade |
|---|---|---|---|
| "Calls on ANY access level are against production data" | There is no separate staging Graph | [Marketing API Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization) | Verified |
| Sandbox ad account: no Insights | One sandbox ad account per app; API-only (not in Ads Manager). Ads are **never delivered**, so there is no spend, no impressions, no clicks, and the Insights API is "not supported". | [Meta dev blog, 21 Jun 2023](https://developers.facebook.com/blog/post/2023/06/21/marketing-api-sandbox-capability-now-re-enabled) | Verified (first-party; no newer source found) |
| Consequence: no ad clicks in sandbox | No delivery means no real CTWA/CTD click, so no `referral`/`ctwa_clid` arrives from a sandbox ad | Follows from the row above | [INFERENCE] |
| Real-account path for the demo | With Standard Access, an app whose admins/devs own (or have a role on) the ad account, Page/IG account and WABA can read Insights and receive referrals without App Review | [Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization), [WhatsApp App Review](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/app-review) ("Direct Developer … do not need Advanced access or app review") | Verified |
| IG Standard-Access limit | "Apps with Standard Access can only interact with people who have a role on the app". Demo Shoppers on Instagram must be app testers. | [IG Messaging overview](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/overview) | Verified |
| CTWA ad prerequisites | Requires a Facebook Page with the WhatsApp number linked | [Click to WhatsApp](https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-whatsapp) | Verified |

### 8. Rate limits (Marketing API is separate from Graph API throttling)

| Limit | Limited (dev) tier | Full tier | Source | Grade |
|---|---|---|---|---|
| Ad-account score (read = 1, write = 3; decays over 300 s) | max **60**, 300 s block | max **9,000**, 60 s block | [Rate Limiting](https://developers.facebook.com/documentation/ads-commerce/marketing-api/overview/rate-limiting) | Verified |
| `ads_insights` BUC quota per ad account per hour | **600** + 400 × active ads | **190,000** + 400 × active ads | same | Verified |
| `ads_management` BUC per ad account per hour | 300 + 40 × active ads | 100,000 + 40 × active ads | same | Verified |
| Insights platform limit | App-level, capacity-based. Error 4 / subcodes 1504022, 1504039. Watch the `X-FB-Ads-Insights-Throttle` header. | same | same | Verified |
| Budget change limit (relevant to future ad-budget Recommendations) | ad set budget ≤ 4 changes/hour; account spend cap ≤ 10 changes/day | same | same | Verified |

A Merchant with a few dozen active ads pulling daily ad-level Insights is far under even the dev-tier hourly quota. The 60-point burst score is the dev-tier constraint that matters [INFERENCE from the numbers above].

### 9. Multi-tenant SaaS shape (Tech Provider)

| Claim | Detail | Source | Grade |
|---|---|---|---|
| Daberha is a Tech Provider | An app serving other businesses' assets. WhatsApp onboarding requires: verified business → App Review (Advanced `whatsapp_business_messaging` + `whatsapp_business_management`). | [Become a Tech Provider](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers) | Verified |
| Per-Merchant token | Tech Providers use **Business Integration System User** tokens, scoped to one onboarded client and obtained by exchanging the code from **Embedded Signup** (WhatsApp) / **Facebook Login for Business**. No re-auth needed. | [WhatsApp access tokens](https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens), [Facebook Login for Business](https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business) | Verified |
| One login can grant ads + IG + WA | Facebook Login for Business configurations can request `ads_read`, `business_management`, `instagram_manage_messages`, `instagram_manage_events`, `whatsapp_*` for BISU tokens. The FL4B doc cites "hourly, automated server-to-server conversion API calls" as a BISU use. | [Facebook Login for Business](https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business) | Verified |
| Own-business system users | Direct developers use (admin/employee) system users. The Limited Marketing tier allows 1 + 1; Full allows 10 + 1. Per-Merchant system users are **not** the Tech Provider pattern; BISU tokens are. | [WhatsApp access tokens](https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens), [Authorization](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization) | Verified |
| Datasets stay Merchant-owned | Each Merchant's WABA/IG/Page gets its own dataset, owned by the Merchant and accessed by Daberha | [CAPI for BM](https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging) | Verified |
| Billing | Onboarded WhatsApp clients add their own card to the WhatsApp Business Platform account | [Become a Tech Provider](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers) | Verified |

## What I could not verify

- **Which attribution window Meta applies to CAPI business-messaging conversions** (e.g. whether a COD `Purchase`/`OrderDelivered` 10 days after the click still credits the ad when sent with `ctwa_clid`). Docs only state the 7-day limit for the hashed-data path and the 7-day `event_time` freshness rule. Unverified.
- **Whether Egypt is in the "subset of countries"** for hashed-data matching without `ctwa_clid`. No list found.
- **Whether an ad preview or share link** produces a real `referral`/`ctwa_clid` without paid delivery. Unverified; plan on a real, small-budget ad.
- **Whether Instagram CTD conversions sent via CAPI appear in Insights `actions`** as a purchase-type action, given IG optimisation is conversations-only. Unverified.
- **Business Verification for an unregistered student team / Egyptian entity.** The document requirements weren't researched (park list: onboarding/billing is out of scope on the map).
- Meta docs disagree on the Access Tier threshold (500 vs 1,500 calls) and on when `whatsapp_business_manage_events` is required. Both are noted above.

## What would change the answer

- If a Merchant's ads are **not** messaging ads (e.g. Instagram profile-visit or website ads), no `referral` arrives. Attribution then falls back to Meta's own aggregate `actions` or to manual tagging (ask the Shopper, promo codes).
- If Meta withholds `ctwa_clid` for more placements (it already does for WhatsApp Status ads), click-level CAPI attribution shrinks to ad-level only.
- If the team cannot complete Business Verification, the platform cannot go beyond role-holder Merchants (Standard Access), i.e. the multi-tenant vision is blocked regardless of code.

## Implications for the decision tickets

Facts only; the architecture decision belongs to the later grilling ticket (#12 is blocked by this one).

- **Data model.** The scaffold `001_core.sql` has no place for ad attribution: `conversations` has no referral/ad fields, and `orders` has **no `conversation_id`** (only `customer_id`). The order → conversation → ad chain needs both.
  - Raw fields to store per conversation (first inbound message): `source_id`/`ad_id`, `ctwa_clid`, `source_url`, `headline`, IGSID or WhatsApp `user_id`.
  - The `wa_id`/phone may be absent (usernames), and `customers.phone` is currently the WhatsApp key.
- **Ingest point.** The `referral` arrives in the same webhook the n8n inbound flows already receive. Capture is a parse-and-store step, no new channel.
- **New periodic job.** Spend and results need a scheduled Insights pull per Merchant ad account (daily, `level=ad`, `time_increment=1`), plus an ad → ad set → campaign lookup. Dev tier: 60-point burst score, 600 Insights calls per ad account per hour.
- **Two attribution numbers will coexist.** Meta's own (Insights `actions`, ad-set attribution setting, no 7d/28d-view windows since 12 Jan 2026) vs Daberha's first-party join (referral → order → COD outcome). The campaign-attribution Recommendation domain must pick one, or show both.
- **CAPI write-back is optional** and outbound to Meta. It supports COD lifecycle events (`OrderCreated`/`OrderDelivered`/`OrderReturned`). It requires sending within 7 days of the event and doing our own dedup, and it improves Meta's optimisation only for WhatsApp/Messenger, not Instagram.
- **Auth model.** Multi-Merchant needs Facebook Login for Business / Embedded Signup with per-Merchant BISU tokens stored per tenant. The single shared env token implied by the scaffold works only for the demo (own assets, Standard Access).
- **Demo feasibility (24 Dec 2026).** Feasible without App Review if the demo Merchant's ad account, Page/IG and WABA belong to people with app roles. It needs a small **real** ad budget, because the sandbox gives no Insights and no clicks.
- **Vision lead time.** Business Verification, then App Review for each permission (`ads_read`, `business_management`, `instagram_manage_messages`, `whatsapp_business_messaging`, `whatsapp_business_management`, optionally `*_manage_events`), then 500 Marketing API calls for the Full tier. This is calendar work that can start before the code is final.

## Parked (out of scope)

Creating or editing ads via API (autonomous execution is out of scope); Marketing Messages API for WhatsApp; Messenger (Facebook Page) channel; Meta Pixel / web CAPI; Business Verification document specifics; Embedded Signup UX.

## Next action (smallest test for the biggest gap)

Run one ~1-day, minimum-budget CTWA ad from the team's own ad account to the demo WABA. Confirm: (a) the webhook carries `referral.source_id` + `ctwa_clid`; (b) `/{ad-id}/insights?fields=spend,impressions,clicks,actions` shows `onsite_conversion.messaging_conversation_started_7d`; (c) a CAPI `Purchase` with that `ctwa_clid` shows up in Events Manager.

## Sources (all accessed 2026-11-27)

- Ads Insights API — https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights
- Ad Account Insights reference (v27.0) — https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/insights
- Insights limits & best practices — https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights/best-practices
- Ads Action Stats reference — https://developers.facebook.com/docs/marketing-api/reference/ads-action-stats/
- Ads Insights API Metric Availability Updates (blog, 2025-10-16) — https://developers.facebook.com/blog/post/2025/10/16/ads-insights-api-metric-availability-updates/
- Marketing API Authorization — https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization
- Marketing API Rate Limiting — https://developers.facebook.com/documentation/ads-commerce/marketing-api/overview/rate-limiting
- Click to WhatsApp ads — https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-whatsapp
- Click to Instagram ads — https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/messaging-ads/click-to-instagram
- Conversions API for Business Messaging — https://developers.facebook.com/documentation/ads-commerce/conversions-api/business-messaging
- CAPI server event parameters — https://developers.facebook.com/documentation/ads-commerce/conversions-api/parameters/server-event
- WhatsApp messages webhook (text) — https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages/text
- WhatsApp access tokens — https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens
- Become a Tech Provider — https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers
- WhatsApp App Review — https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/app-review
- Instagram Messaging webhooks — https://developers.facebook.com/documentation/business-messaging/instagram-messaging/webhooks
- Instagram Messaging overview — https://developers.facebook.com/documentation/business-messaging/instagram-messaging/overview
- IG App Review (apps for other businesses) — https://developers.facebook.com/documentation/business-messaging/instagram-messaging/app-review/apps-for-other-businesses
- Instagram Platform webhook examples / fields — https://developers.facebook.com/documentation/instagram-platform/webhooks/examples , https://developers.facebook.com/documentation/instagram-platform/webhooks/fields
- Facebook Login for Business — https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business
- Access Levels — https://developers.facebook.com/documentation/development/graph-api/overview/access-levels
- Business Verification — https://developers.facebook.com/documentation/development/release/business-verification
- Retiring Access Verification (blog, 2026-10-09) — https://developers.facebook.com/blog/post/2026/10/09/retiring-access-verification-for-tech-provider-apps
- Marketing API Sandbox re-enabled (blog, 2023-06-21) — https://developers.facebook.com/blog/post/2023/06/21/marketing-api-sandbox-capability-now-re-enabled
- Team scaffold (read-only): RahmaDawy/daberha `supabase/migrations/001_core.sql`
