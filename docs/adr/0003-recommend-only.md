---
status: proposed
---

# Daberha recommends business decisions; it never executes them

Restocking, refunds, price changes, ad-budget shifts and policy changes are Recommendations: Daberha proposes them with evidence and applies them only after the Owner approves. Routine operations inside Owner-set policy (replying to a Shopper, sending a COD confirmation, moving stock on a confirmed order, handing off to Staff) run automatically. This removes the scaffold's automatic paths (`refund_auto_max_egp`, `reorder_auto_max_units`) and folds `approvals` into one `recommendations` record, so every decision domain uses the same propose → approve → apply path and audit trail.

Amended by ADR-0004: Offers to Shoppers run automatically inside the Owner's monthly offer budget.

## Considered options

- **Act alone within Owner-set limits.** Rejected for now: trust with Egyptian SME Owners is unproven, and an unchecked forecast or solver error moves real money.
