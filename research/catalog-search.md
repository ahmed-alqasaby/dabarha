# Catalog search: open embedding models for Egyptian/Franco-Arabic short product queries

Ticket: [#34](https://github.com/ahmed-alqasaby/dabarha/issues/34) — child of map [#15](https://github.com/ahmed-alqasaby/dabarha/issues/15), shapes [#30](https://github.com/ahmed-alqasaby/dabarha/issues/30).

## Decision question

To fill `product_embeddings` (`vector(768)` in `db/001_schema.sql`, currently unused — `app/catalog.py` only does keyword overlap), which open embedding model should Daberha use to embed catalog variants and Shopper queries, how should a variant's text be written, and should the current keyword search stay alongside it (hybrid) rather than be replaced?

**What would flip the recommendation:** issue #30's own real-pilot-data comparison (keyword vs. embedding vs. embedding+`laya-ara-rag` rerank, Recall@3). That ticket is the actual acceptance test; this ticket only narrows the model/text-format choices it should test.

## Answer

Use **`intfloat/multilingual-e5-base`** (768-dim, MIT licence) to embed both catalog variants and Shopper queries — it's the only model here that fills `vector(768)` without a schema change, it's small enough to run on CPU per request, and it comes from the one family independently confirmed strong on Arabic in a dedicated RAG study. Write each variant as a short natural sentence (name, category, colour, size — spoken and coded, pack size, 1-2 Egyptian synonyms), not a keyword tag-bag, reusing `catalog.py`'s existing `_SIZE_WORDS`/`_NORMALIZE` tables so the embedding text and the keyword index stay in sync. Keep the current keyword overlap running alongside the embedding (hybrid), not instead of it — product-search literature and Daberha's own small-catalog finding (#19) both point the same way. Do not pick a model on dialect benchmark score alone: the strongest dialect performer found (Swan-Small/Large, UBC-NLP) was **not found publicly downloadable**, and no embedding model anywhere has published evidence on Franco-Arabic — that gap is closed by normalization, not model choice. All of this is a *starting point* for #30's real-data test, not a substitute for it.

## Evidence

| Claim | Detail | Source | Grade |
|---|---|---|---|
| `product_embeddings` is `vector(768)`, unfilled; keyword overlap is the only live search today | `db/001_schema.sql` (`create table product_embeddings … embedding vector(768) not null`); `app/catalog.py` docstring: "the real path is pgvector search … this keeps the demo free of an embedding model" | Repo artifacts | Verified |
| Graded metric for catalog search is Recall@3 on `search_catalog` | `docs/architecture.md` line 146 | Repo artifact | Verified |
| multilingual-e5-base: 768-dim, MIT licence, built on XLM-RoBERTa-base, ~278M params | HF MTEB leaderboard page / model card | huggingface.co, leaderboard.mteb.org | Verified |
| multilingual-e5-large: 1024-dim, MIT licence, 560M params | HF MTEB leaderboard page | leaderboard.mteb.org | Verified |
| bge-m3: 1024-dim (all variants), MIT licence, 100+ languages, 8192 tokens | BAAI/bge-m3 model card | huggingface.co | Verified |
| GATE-AraBert-v1: 768-dim ("767" typo in its own table), Apache-2.0, 135M params, trained only on MSA NLI/STS (no retrieval or dialect training/eval shown) | GATE-AraBert-v1 model card, its own comparison table | huggingface.co | Verified |
| On a 6-dataset Arabic RAG study (RAGAS, mostly MSA factual text: Wikipedia, QA, religious/literary text — not dialectal chat), **bge-m3 (70.99 avg) and multilingual-e5-large (70.31) beat 4 other multilingual/Arabic-specific models**; reranking lifted the average RAG score from 70.99 → 74.15, more on noisy/ambiguous datasets, roughly flat on clean structured ones | Alsubhi et al., "Optimizing RAG Pipelines for Arabic" (2025), RQ2/RQ3, read in full | arxiv.org/html/2506.06339v1 | Verified (their study; MSA-leaning, not dialect-specific) |
| On ArabicMTEB's **dialectal** suite (19 datasets: Egyptian/Gulf/Moroccan retrieval, bitext mining, classification, Egyptian STS), average scores: Me5-base 43.65, Me5-small 45.27, Me5-large 57.61, Swan-Small (768-dim, 164M) 63.41, Swan-Large (4096-dim, 7.2B) 70.45, e5-mistral-7b 60.81 | Bhatia et al., "Swan and ArabicMTEB" (NAACL Findings 2025), Table 5, read in full | arxiv.org/html/2411.01192v2 | Verified (their benchmark) |
| Swan models are **not findable as downloadable weights** on Hugging Face (no `UBC-NLP/swan*` or similar repo found; the paper only says weights "will be made publicly accessible") | HF model search for "UBC-NLP swan" → 0 results | huggingface.co | Unverified (absence of evidence, not evidence of absence — may exist under an unlisted name) |
| No embedding/retrieval model has published evaluation on **Franco-Arabic (Arabizi)** text; the one Franco-Arabic embedding effort found, AraFranco, is a FastText *word*-embedding research prototype evaluated on emotion classification (F1 ≈ 0.61), not sentence retrieval, and its own paper states "there is no pre-trained word embedding model capable of understanding Franco-Arabic user-generated text" | AraFranco paper (Springer 2022) abstract/claim | researchgate.net/link.springer.com via AraFranco paper | First-party claim (their own framing of the gap) |
| CPU latency for 300-700M-param multilingual sentence encoders (bge-base/e5-base-multilingual, 768-dim) on short/medium text is roughly 150-350 ms per `encode()` call on commodity CPU hardware; batch throughput for multilingual-e5-base on a CPU core is ~3 chunks/s (vs. ~95-450/s on a GPU, a 30-150× gap) | Two independent small benchmark repos, different hardware, English/mixed text (not Arabic, not Daberha's traffic) | github.com (claude-dejavu MODEL_BENCHMARK.md; e5-base-embedding-benchmark) | Anecdote (small sample, not Arabic text, directional only) |
| Hybrid BM25/keyword + vector retrieval typically gives 15-30% higher recall and roughly halves zero-result queries vs. either alone in e-commerce product search; BAAI's own guidance for bge-m3 is "hybrid retrieval + re-ranking" as the recommended production pipeline | Qdrant/Target engineering write-ups (secondary, case studies at larger catalog scale than Daberha's); bge-m3 model card (first-party) | qdrant.tech, arxiv.org/pdf/2609.31498 (Target), huggingface.co/BAAI/bge-m3 | Secondary + First-party claim |
| On catalogs of a few hundred SKUs, Daberha's own prior research found simple methods (segmented popularity) already beat most recommenders — a small-catalog precedent for not over-engineering retrieval | Issue #19 resolution (Decisions-so-far index, map #15) | Repo (GitHub issue) | Verified (Daberha's own prior finding) |
| `catalog.py` already normalizes Arabic orthography (أ/إ/آ→ا, ة→ه, ى→ي) and maps Latin size codes to spoken Egyptian words (`_SIZE_WORDS`), and strips و/ب/ف/ك + الـ prefixes before matching | `app/catalog.py` lines ~15-30 | Repo artifact | Verified |

## Recommended variant text template

Build the embedding text from the same fields the keyword path already indexes, as one short natural sentence (not a tag list — embedding models are trained on sentence-like text, and GATE/Swan's own training data is short dialectal sentences, not field dumps):

```
{name_ar} {category} لون {color} مقاس {size}/{_SIZE_WORDS[size]}{، علبة N قطع if pack_size>1}. {egyptian_synonyms}
```

Example: `فستان سهرة لون أحمر مقاس L/لارج. يُعرف كمان بـ فستان روب.`

- Reuse `_NORMALIZE`/`_SIZE_WORDS` from `catalog.py` when generating this text so the embedding index and the keyword fallback never drift apart.
- Egyptian synonyms (`طرحة`/`طرحه`/`شال`, `بنطلون`/`بنطال`) should live as a small per-product/category synonym list an Owner or the team curates — no evidence found that any model needs or benefits from more than 1-2 synonyms per variant; this is a data-entry decision, not a modelling one.
- Embed each variant **once at catalog load/update time** (write path), and embed the Shopper's query text at request time; `multilingual-e5-base` requires an `"query: "` / `"passage: "` instruction prefix per its own documentation — use `"passage: "` for variants, `"query: "` for Shopper messages.

## What I could not verify

- Whether Swan-Small/Large weights are actually downloadable anywhere (only the arXiv paper's "will be made publicly accessible" claim found; no live HF repo located in two search passes).
- Real CPU latency and Recall@3 for any of these models on Daberha's own catalog text and Shopper phrasing — the benchmarks above are from other corpora (MSA Wikipedia/QA, English chat, synthetic dialect data), not Egyptian fashion-retail short queries.
- Whether `laya-ara-rag`'s own embedding space (used internally for reranking) differs from whatever embedding model feeds `product_embeddings` — the map issue describes it as a reranker over candidates, implying it's downstream of retrieval, but the exact interface wasn't checked here (out of this ticket's scope; #30 owns that comparison).
- Franco-Arabic performance of multilingual-e5-base/bge-m3/GATE specifically — no one has tested any of them on Arabizi; this is inferred as a gap, not measured as a failure.

## Park list (out of scope here)

- Whether `laya-ara-rag` reranking beats plain embedding retrieval — that is issue #30's question, not this one.
- Fine-tuning any embedding model on Daberha's own catalog/chat data — no real Shopper data exists yet to fine-tune on (per the map's "real data only" rule); revisit once #30's pilot-data harness exists.

## Next action

Before #30 runs its real-pilot-data comparison, do two cheap prep steps: (1) write a small script that builds the variant-text template above from the existing `products`/`variants` tables and embeds them with `multilingual-e5-base` into `product_embeddings`; (2) if Franco-Arabic queries are common in the pilot data sample, add a lightweight transliteration pass (rule-based Arabizi→Arabic, e.g. the approach in open repos like `Franco2Arabi`) before embedding the query, since no embedding model was found trained for Arabizi directly. Then let #30 measure Recall@3 for keyword-only vs. embedding vs. hybrid vs. +rerank on real data — that result, not this one, should decide the final model.

## Glossary

- **Embedding model**: converts text into a fixed-length vector of numbers so that similar meanings land close together; used to find catalog variants that match what a Shopper typed even without exact word overlap.
- **Dimension (dim)**: the length of that vector (e.g. 768 numbers); the database column storing it must declare the same length (`vector(768)`).
- **CPU latency**: how long one embedding call takes on an ordinary server CPU (no graphics card); matters because Daberha's demo infra has no GPU.
- **Dialect-aware**: trained or evaluated on how people actually write (Egyptian Arabic, etc.), not just formal/standard Arabic (MSA).
- **Franco-Arabic / Arabizi**: Arabic written with Latin letters and numbers (e.g. "3ayzah fustan 2ahmar"), common in Egyptian chat.
- **Hybrid search**: combining old-style keyword matching with embedding similarity so each covers the other's blind spot (exact SKU/brand names vs. fuzzy natural-language requests).
- **Reranker**: a second-pass model (here, `laya-ara-rag`) that re-orders a short list of already-retrieved candidates by relevance; it doesn't do the initial search itself.

## Sources

- `db/001_schema.sql`, `app/catalog.py`, `docs/architecture.md` (repo, read 2026-12-03)
- Issues [#30](https://github.com/ahmed-alqasaby/dabarha/issues/30), [#19](https://github.com/ahmed-alqasaby/dabarha/issues/19), [#20](https://github.com/ahmed-alqasaby/dabarha/issues/20), map [#15](https://github.com/ahmed-alqasaby/dabarha/issues/15) (GitHub, read 2026-12-03)
- intfloat/multilingual-e5-base, intfloat/multilingual-e5-large, BAAI/bge-m3, Omartificial-Intelligence-Space/GATE-AraBert-v1 — Hugging Face model cards (accessed 2026-12-03)
- Alsubhi, Alahmadi et al., "Optimizing RAG Pipelines for Arabic: A Systematic Analysis of Core Components" (2025), arxiv.org/html/2506.06339v1
- Bhatia, Nagoudi et al., "Swan and ArabicMTEB" (NAACL Findings 2025), arxiv.org/html/2411.01192v2
- AraFranco paper abstract (Springer 2022), via researchgate.net
- Qdrant "Lessons From Building E-Commerce Search" (qdrant.tech); Target retail search paper (arxiv.org/pdf/2609.31498) — hybrid-search recall figures, dated 2025-2026 blog/preprint, larger-catalog context than Daberha's
- github.com/HthSolid/claude-dejavu (MODEL_BENCHMARK.md), github.com/sergey-automation/e5-base-embedding-benchmark — CPU latency anecdotes, non-Arabic corpora
