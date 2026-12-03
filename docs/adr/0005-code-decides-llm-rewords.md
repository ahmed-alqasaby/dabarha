---
status: proposed
---

# Code and Laya choose every reply step; the LLM only rewords

Each Shopper message is routed by code. Its inputs come from three sources:
- **Laya** answers closed-list questions only: intent, frustration, stated urgency, whether the bot can resolve it, whether a person was asked for, and size.
- **Catalog search and the `laya-ara-rag` reranker** pick the product from real catalog candidates.
- **An extractor** copies open-ended values exactly as the Shopper wrote them: colour, name, phone, address. Code then validates them and maps them onto the catalog. A real-data test picks the extractor: an LLM with structured output or NuExtract.

The database supplies every fact. The LLM receives a reply template with slot names, never the values, and only rewords it for the Shopper using the Shopper Profile. Code fills the slots. A reply check rejects any wording that drops a slot or adds a number, and the plain template is sent instead. This replaces the tier-1 tool-calling agent in architecture spec §6.

## Considered options

- **Tool-calling agent (spec §6 as written).** Rejected:
  - The LLM chooses the path, so a hallucination can change what happens to the order, not just how the reply reads.
  - Jais-3-0.9B has no published tool-use evidence. The smallest size with a score, 3.7B, needs about 10 GB of GPU memory and a different serving engine.
  - Paths chosen by the model are hard to test.
- **Templates only, no LLM.** Rejected: replies read robotic and can't use the Shopper Profile.
- **Laya picks the colour from the variant's catalog colours.** Rejected: Laya only chooses among listed options, so a colour the Merchant doesn't stock would be lost instead of recorded as unmet demand.
