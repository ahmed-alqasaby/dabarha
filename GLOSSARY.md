# Daberha

Daberha runs the daily operations of Egyptian fashion brands (Shopper conversations, Cash-on-Delivery orders, stock) and recommends business decisions to their Owners.

## Parties

**Daberha**:
The platform the team builds and operates, serving many Merchants.
_Avoid_: the system, the app

**Merchant**:
A fashion brand that subscribes to Daberha and sells through it (e.g. Noura Fashion). One tenant of the platform.
_Avoid_: brand, store, client, customer, tenant (outside infrastructure talk)

**Owner**:
The person at a Merchant who makes business decisions and acts on Recommendations.
_Avoid_: admin, user, store owner

**Staff**:
People at a Merchant who handle handed-off conversations and orders.
_Avoid_: agent, user, operator

**Shopper**:
A person who messages a Merchant on Instagram or WhatsApp and places orders. The same person on both channels is one Shopper once a phone number links them.
_Avoid_: customer, user, client

**Shopper Profile**:
What Daberha knows about one Shopper at one Merchant: their history (conversations, orders, deliveries, payments) and the estimates drawn from it (preferences, value, risk of leaving). It shapes how Daberha talks to and treats that Shopper.
_Avoid_: customer profile, user profile

## Shopper journey

**Conversation**:
Everything between a Shopper and a Merchant from her first message until every order it produced is received, rejected or cancelled, typically 2–4 days. Without an order, it ends after 7 days of her silence: as abandoned if she showed buying intent, otherwise as non-buying. Messages about an order she already received start a new Conversation linked to that order.
_Avoid_: chat, session, thread

**Buying intent**:
A Shopper message that searches for products, asks about an item, places an order or gives order details. A Conversation without an order closes as abandoned if any of its messages showed buying intent.
_Avoid_: purchase intent, lead

**Rejected**:
An order the Shopper doesn't receive because she refused it at the door or never answered the courier. Saying no to a suggestion during a Conversation is not a rejection.
_Avoid_: refused (on its own), failed delivery

**Exchange**:
A return in which the Shopper takes a different variant instead. It creates a new order linked to the returned one and is not a lost sale.
_Avoid_: swap, replacement

## Decisions

**Recommendation**:
A business decision Daberha proposes to an Owner with its evidence; it takes effect only when the Owner approves it. Daberha never executes one on its own.
_Avoid_: auto-decision, action

**Inference**:
One logged call to an AI model or classifier (e.g. an intent label, a risk score, a reply check), kept as evidence and evaluation data.
_Avoid_: decision, AI decision

**Decision Engine**:
One decision domain (replenishment, COD policy, ad budget, ...) that turns a Merchant's data into Recommendations by predicting, then optimising or applying a cost rule.
_Avoid_: agent, solver (the solver is one part of it)

**Policy**:
An Owner-set value that governs routine operations (e.g. the COD confirmation threshold), versioned per Merchant.
_Avoid_: rule, setting, config

**Chat Insight**:
A structured fact taken from a conversation, such as demand for an out-of-stock variant or a price objection.
_Avoid_: signal, chat analytics

**Purchase Order**:
A restock order to a supplier, created only when the Owner approves a replenishment Recommendation.
_Avoid_: reorder, PO request

**Offer**:
A discount or compensation Daberha gives a Shopper on its own, paid from the Merchant's monthly offer budget, which the Owner sets as a Policy.
_Avoid_: promo, voucher, compensation (as a separate term)
