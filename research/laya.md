# Research: `laya-ara` / `laya-ara-rag` fine-tuning, calibration, abstention, Arabic-dialect evidence, latency

## Decision question
Can Daberha adopt `Wouze/laya-ara` (typed `choice`/`score`/`noul` questions for Layer-1 intent/routing
signals) and `Wouze/laya-ara-rag` (catalog short-list reranking) as-is, and if so: how would we fine-tune
them on our own (Egyptian Arabic) Shopper data, can we trust their probabilities for abstention without
extra work, and will they run acceptably on CPU for a 24 Dec demo?

## What would change the answer
- Evidence the base `laya-multilingual` encoder or the `laya-ara` fine-tune was evaluated on Egyptian
  dialect or Franco-Arabic (Arabizi) text — none found; if found, abstention/confidence trust would rise.
- A CPU-latency number for the actual `laya-ara` checkpoint (encoder matches `laya-multilingual`'s
  322M mmBERT-base, so its published numbers are the best proxy).

## Answer (plain language)

`laya-ara` is a research-licensed (non-commercial, due to XNLI-ar data) fine-tune of the open
`laya-multilingual` encoder for **typed decisions only** — it answers pre-defined `choice`/`score`/`noul`
questions with a probability per option in one forward pass; it is not a chat model and does not extract
free text. It is fine-tuned with the vendor's own **RLCD** recipe (policy-gradient + soft cross-entropy
against a teacher's soft-label *distribution*, not just a hard label) on **two RTX 3090 GPUs**, using
thousands of labelled rows per task (2,000–11,500+), not a few examples. Its probabilities ship
**uncalibrated/over-confident** by the vendor's own admission and need **temperature scaling on held-out
data** before any threshold is trusted — this matches Daberha's architecture-map rule ("ECE on a held-out
set, temperature scaling if it drifts") almost exactly. Confidence-based **abstention** is a separate,
calibrated mechanism (a risk-controlled abstain threshold, a conformal "could still be X" set, and a
`route: auto|review` decision) layered on top of the raw probabilities — but it must be fit per-task on your
own labelled rows; the generic "ships uncalibrated" state does not give you a usable abstain threshold for
free. On the base model's own reported numbers, intent accuracy on MASSIVE ar-SA (Saudi **Modern Standard
Arabic**, not Egyptian) went from near-random (0.386, 20-option) zero-shot to 0.816 after this fine-tune —
but **no Egyptian-dialect or Franco-Arabic (Arabizi) evaluation exists anywhere in the chain** (base card,
fine-tune card, or repo); the fine-tune card explicitly flags this as an unmeasured gap. On CPU the base
encoder answers one question in ~0.19–0.3 s (small states) rising to ~1.3 s for longer (≈900-token) states,
with batching giving little benefit on CPU (unlike GPU); a small GPU (T4) answers in ~33–40 ms and batches
near-free. For a Dec 2026 Egyptian-Arabic demo, **laya-ara/-rag should be evaluated against the rules +
TF-IDF baseline on real Shopper messages before being trusted for routing decisions**, and any confidence
threshold used for abstention must be calibrated on Daberha's own held-out Egyptian-Arabic data, not taken
from the shipped config.

## Evidence

| Claim | Grade | Source |
|---|---|---|
| `laya-ara`/`laya-ara-rag` are fine-tunes of `convaiinnovations/laya-multilingual` (mmBERT-base, 322M), answering `choice`/`score`/`noul` typed questions, not generative | Verified | [Wouze/laya-ara README](https://huggingface.co/Wouze/laya-ara/raw/main/README.md), [laya-ara-rag README](https://huggingface.co/Wouze/laya-ara-rag/raw/main/README.md) |
| Training objective is "official Laya RLCD (policy gradient + soft cross-entropy, group size 4), DDP, fp16" on **two RTX 3090 GPUs** | First-party claim | `laya-ara` README "Method" section |
| Data mix: MASSIVE-ar train (intent/scenario), OSACT4 Subtask A (offensive language), capped XNLI-ar sample; XNLI makes weights CC BY-NC (non-commercial) | Verified (own repo NOTICE.md referenced) | `laya-ara` README, `NOTICE.md` link |
| `laya-ara-rag` continues from a MIRACL-ar Wikipedia specialist, adds in-house (unreleased) Arabic retrieval logs: ~31k docs, ~8.8k queries, teacher-rank labels (score-gap ≥0.08 kept), 35,591 total training items, 1 epoch | First-party claim | `Wouze/laya-ara-rag/DATA.md` |
| RLCD general recipe (runtime-wide): policy-gradient over GRPO-style sampled logits (4 samples/item, exploration noise 0.4→0.1) rewarded by proper scoring rules, plus full-weight soft cross-entropy against teacher probability distributions; AdamW, cosine LR, encoder LR 2.5e-5 / head LR 1e-4, 4 epochs, effective batch 64, fp16 + grad checkpointing | First-party claim | `NandhaKishorM/laya` `docs/finetune.md` ("training recipe" section) |
| Labelled-data format: JSONL per case = `state` + `questions` (choice/score/noul) + either `expected` (hard labels) or `gold` (teacher probability distribution per question); CSV also supported (one text column + one label column → auto choice question) | Verified | `docs/finetune.md` |
| Scale of labels actually used: fine-tune notebook example uses 6,000 typed decisions (1,200 cases); MASSIVE-ar runs use 2,694–2,974 test rows with much larger train splits (11,514 for English MASSIVE); `laya-ara-rag` uses 35,591 items | Verified/First-party | `docs/finetune.md`, `laya-ara` README, `laya-ara-rag/DATA.md` |
| Runtime on 2×T4 (demo-scale): ~4–6 min for 6,000 decisions; ~4–5 h for 4 epochs over ~30k questions | First-party claim | `docs/finetune.md` |
| Base `laya-multilingual` **ships uncalibrated**: flat temperature 1.0, mean confidence 0.75–0.83 vs much lower accuracy; refitting one temperature per (question-type, option-count) on held-out data moves mean ECE **0.314 → 0.106** | First-party claim (vendor's own measurement) | `convaiinnovations/laya-multilingual` README "Limits" |
| Classic-encoder fine-tune ECE example (typed-decisions benchmark, English checkpoint): base 0.174 ECE → RLCD fine-tune 0.150, soft-CE 0.157 — argmax/accuracy unaffected by temperature scaling, only confidence calibration changes | First-party claim | `docs/finetune.md` fine-tune options table + "Calibration is part of the run" |
| Calibration procedure: one temperature per question type (`choice`/`score`/`noul`) fit by LBFGS on a held-out slice (≤400 items or 10%) taken **before** training/sharding, clamped to [0.1,10]; stays 1.0 if slice <10 items | Verified | `docs/finetune.md` |
| Abstention mechanism (separate from calibration): `abstain` flag from a risk-controlled threshold (default target error 10%), `prediction_set` = conformal set at alpha 0.10, `unbound`=out-of-distribution flag (reported only, does not route alone — fired on 71% of normal banking77 rows so it floods review if used alone), `route: auto|review` decided by a precision-95% band fit on labelled rows via `agent.fit`/`agent.calibrate` | First-party claim | `convaiinnovations/laya-multilingual` README "How abstain and unbound work"; PyPI `laya` README fit/calibrate walkthrough |
| Minimum rows to get a *served* (usable) fitted head: 35 (5 per option of the widest question + a quarter held out, never fewer than 10); a usable `route` decision in practice needs "a few hundred rows" | First-party claim (vendor's own worked example output) | PyPI `laya` project README, `examples/42_fit_and_calibrate_vegaml.py` output |
| Base model MASSIVE ar-SA intent accuracy: zero-shot `laya-multilingual` 0.386 (20-option) / scenario 0.427 (18-way); per-language Arabic intent 0.110→0.400 after fine-tune note in base card's cross-language table | Verified | `laya-ara` README "Classification" table; `laya-multilingual` README "Why this checkpoint exists" |
| After `laya-ara` fine-tune: MASSIVE ar-SA intent 0.816 (+111% relative), scenario 0.865 (+103%), hierarchical intent 0.893 (+67%), XNLI-ar 0.723 (+5%), OSACT4-A offensive-language macro-F1 0.862 (+19%) | First-party claim | `laya-ara` README model-index + tables |
| **No Egyptian-dialect or Franco-Arabic (Arabizi) evaluation exists anywhere in the chain.** MASSIVE ar-SA is Saudi Modern Standard Arabic; `laya-ara`'s own Limitations section states diglossia is "unmeasured beyond MASSIVE (ar-SA MSA) and OSACT tweets" | Verified (explicit vendor admission) | `laya-ara` README "Limitations" |
| CPU latency (laya-multilingual, 322M, AWS m7a.xlarge, AMD EPYC 9R14 4 physical cores, fp32, 4 threads): 1 question ~193 ms, 5 ~912 ms, 10 ~1,842 ms, 50 ~11,157 ms; cold load ~2.5 s; batching barely helps on CPU (near-linear cost per question) | Secondary (independent benchmark citing upstream BENCHMARKS.md + raw JSON), corroborated by a second independent measurement | dev.to CPU benchmark article citing `NandhaKishorM/laya/BENCHMARKS.md`; independent HF discussion (`convaiinnovations/laya` #12): i9-14900HX, 37-token state → 50 ms/question, 227-token → 307 ms/question, 893-token → 1,315 ms/question |
| GPU latency (Tesla T4, `laya-multilingual`): 1 question 32.8 ms, 10 questions 72.3 ms batched (7.2 ms/q), 50 questions 337 ms (6.8 ms/q) — i.e. near-free batching on GPU vs ~linear on CPU | First-party claim | `laya-multilingual` README "Speed" table |
| Memory: loading up to 5 checkpoints concurrently on CPU peaked at ~9.3 GiB RAM (not a per-checkpoint figure); no GPU VRAM figure published specifically for `laya-ara`/`laya-multilingual` inference (322M params ⇒ roughly 1.3 GB in fp32, well under any small-GPU budget) | Secondary / inference from param count | dev.to CPU benchmark article "Cold starts and memory"; param count from model cards |
| `laya-ara-rag` rerank gains vs base on Arabic retrieval are large (MIRACL-ar dev 0.153→0.588 top-1@≤12, SadeemQuestion 0.168→0.871) but metric is "top-1 among ≤12 candidates", not standard nDCG@10, and relies partly on an unreleased in-house Arabic fiqh-domain corpus, not shared with the weights | First-party claim | `laya-ara-rag` README, `DATA.md` |

## What I could not verify
- Whether `laya-ara`/`laya-ara-rag` were fine-tuned via `laya-train`/`laya.train.finetune` specifically, or
  a custom script — the cards say "official Laya RLCD" but do not show the exact CLI/config used; the
  general RLCD/calibration mechanics above are read from the runtime's generic fine-tuning docs, applied by
  inference to these two checkpoints.
- Exact wall-clock/VRAM for fine-tuning or inferring **laya-ara specifically** on a small GPU (e.g. a single
  T4/3060) — published numbers are either for the base `laya-multilingual` checkpoint (same architecture,
  should transfer) or for the English `laya` checkpoint on 2×RTX 3090 (training only).
- Any informal/community (non-benchmarked) report of Egyptian-dialect or Franco-Arabic accuracy — none
  surfaced in search; treated as a confirmed gap, not just missing from official docs.
- Whether the now research/non-commercial licence (`laya-ara`, due to XNLI-ar) blocks Daberha's commercial
  use outright, or whether a re-fine-tune without XNLI (as `laya-ara-rag` already does) would restore
  Apache-2.0 — plausible from the NOTICE.md pointer but the file's exact wording was not read.

## Next action
Before adopting `laya-ara` for Layer-1 routing: (1) confirm the XNLI-ar-driven non-commercial licence is
acceptable, or plan to re-fine-tune on an XNLI-free mix (as the RAG sibling already does) to regain
Apache-2.0; (2) run a small pilot — collect ~500–1,000 labelled real Egyptian-Arabic Shopper messages per
typed question, fine-tune with `laya-train`/RLCD, then fit per-question-type temperature + abstain
threshold on a frozen held-out slice and measure ECE before trusting any confidence gate; (3) benchmark the
actual `laya-ara` checkpoint's CPU latency on representative (short, Franco-Arabic-mixed) Shopper messages,
since no dialect-matched number exists yet.

## Glossary
- **RLCD** — the training method these models use: instead of training only on a single right/wrong
  answer, it trains the model to match a teacher's full probability spread across all answer options.
- **ECE (Expected Calibration Error)** — how far a model's stated confidence is from its real accuracy;
  0 is perfect, higher is worse.
- **Temperature scaling** — a one-number fix applied after training that softens or sharpens a model's
  confidence without changing which answer it picks.
- **Abstention** — the model saying "I won't guess" instead of forcing an answer, used when it isn't
  confident enough.
- **Conformal prediction set** — instead of one answer, the model can report "it's one of these 2-3
  options" when it's genuinely unsure, with a guaranteed cover rate.
- **MASSIVE ar-SA** — a public benchmark dataset of Saudi Modern Standard Arabic sentences labelled with
  intent; it is not Egyptian dialect.
- **Franco-Arabic / Arabizi** — Arabic written with Latin letters and numbers (e.g. "3ayzah ashtri"),
  common in Egyptian WhatsApp/Instagram chat; not covered by any benchmark cited here.
- **Typed question (`choice`/`score`/`noul`)** — the three answer shapes Laya supports: pick-one-of-N,
  an ordinal rating, or a yes/no probability.

## Parked (out of scope here)
- Jev pricing — not researched, per assignment.
