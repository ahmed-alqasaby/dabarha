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
A person who messages a Merchant on Instagram or WhatsApp and places orders.
_Avoid_: customer, user, client

## Decisions

**Recommendation**:
A business decision Daberha proposes to an Owner with its evidence; it takes effect only when the Owner approves it. Daberha never executes one on its own.
_Avoid_: auto-decision, action

**Inference**:
One logged call to an AI model or classifier (e.g. an intent label, a risk score, a reply check), kept as evidence and evaluation data.
_Avoid_: decision, AI decision
