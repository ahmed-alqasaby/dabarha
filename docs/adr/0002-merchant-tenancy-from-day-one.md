---
status: proposed
---

# Every business row carries `merchant_id` from day one

The demo runs one Merchant, but the schema is multi-tenant from the first migration: `merchant_id` on every business, agent and policy table, uniqueness scoped per Merchant (`(merchant_id, sku)`, `(merchant_id, phone)`), RLS by `merchant_members`, and per-Merchant channel tokens in Supabase Vault. Retrofitting tenancy after data, models and RLS exist touches every table, query and policy; adding it before the contract v1 freeze costs one column per table. A person who buys from two Merchants is two Shoppers, so no Shopper data crosses Merchants.

## Consequences

Pooling data across Merchants to train shared models (COD risk, new-style demand) is an explicit later decision, not something the schema allows by accident.
