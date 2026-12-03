# Which labelling tool fits Egyptian-Arabic annotators confirming model pre-labels?

**Decision question:** Which self-hostable annotation tool (Argilla, Label Studio, or Doccano) supports right-to-left Arabic text, importing a model's pre-labels for a human to confirm, choice-question tasks (Laya's typed questions), span tasks (order-detail extraction), catalog-relevance tasks, multiple annotators with agreement metrics, and export to a frozen held-out set — while keeping Shopper personal data on Daberha's own host, as required by the [data-law ticket](https://github.com/ahmed-alqasaby/dabarha/blob/research/data-law/research/data-law.md)?

**Flip condition:** This changes if Argilla drops its free Apache-2.0 self-host tier, if Label Studio's Community Edition (free tier) adds built-in overlap assignment and agreement metrics, or if a student team finds Elasticsearch too heavy to operate and needs the lighter Doccano/Label Studio stack badly enough to build agreement metrics themselves.

**Scope:** In — Argilla, Label Studio, Doccano (the three tools the ticket names). **Parked**: Prodigy (paid per-seat licence, not free to self-host — excluded on cost grounds, not re-researched in depth), INCEpTION/UBIAI/Toloka (not named in the ticket, not evaluated).

## Answer

Use **Argilla** (Apache-2.0, self-hosted via Docker). It is the only one of the three with all six required capabilities built in, for free, without workarounds:

1. **RTL Arabic**: Argilla shipped a dedicated frontend patch release (v1.26.1, PR [#4686](https://github.com/argilla-io/argilla/pull/4686)) adding **automatic RTL-language detection** to the annotation UI. **Verified** (primary artifact: argilla-server CHANGELOG.md). Label Studio has no built-in RTL switch — it needs manual CSS (`direction: rtl; unicode-bidi: bidi-override`) added to every labeling-config template, and even HumanSignal's own support reply needed a follow-up CSS hack to hide stray hotkey superscripts. **Verified** (GitHub issue #6642, HumanSignal support thread). Doccano's RTL support is **partial and old**: a 2020 bug where annotating a span scrambled Arabic word order was fixed in 2021 PR #1511, but *only for the sequence-labelling (span) project type* — the fix note explicitly says "(only sequence labeling project)". **Verified** (GitHub issue #769).
2. **Model pre-labels for a human to confirm**: Argilla has this as a first-class concept — every question (choice, span, ranking) can carry a `Suggestion` (model's proposed answer + confidence score + model name) that pre-fills the UI; the annotator accepts or corrects it. **Verified** (Argilla docs, `rg.Suggestion` reference). Label Studio also supports this ("predictions" imported via API/SDK, shown pre-filled) and it's free in Community Edition. **Verified** (Label Studio docs, `guide/predictions`). Doccano supports importing labelled data for review too, though it's less built around a "suggestion vs. confirmed response" distinction.
3. **Choice tasks (Laya's typed questions)**: all three handle single/multi-choice classification natively.
4. **Span tasks (order-detail extraction: name, phone, address)**: Argilla's `SpanQuestion` (with `allow_overlapping`) is built for exactly this. Label Studio's NER/`Labels` tag and Doccano's sequence-labelling type both also do spans — but Doccano's RTL fix for spans is the oldest/shakiest of the three (point 1).
5. **Catalog-relevance tasks**: Argilla has a native `RankingQuestion` — annotators drag candidate catalog items into relevance order — which maps directly onto this task. **Verified** (Argilla `rg.Settings` reference: "Ranking Task"). Label Studio has an equivalent `Ranker` drag-and-drop tag. Doccano has no ranking question type; relevance would have to be shoehorned into multiple single-choice questions.
6. **Multiple annotators + agreement metrics**: this is the sharpest split between the three.
   - **Argilla**: free. Every dataset supports full overlap (all annotators answer all records) out of the box, and Argilla ships a Python `AgreementMetrics` module with **Krippendorff's alpha** and other NLTK inter-annotator-agreement coefficients computed per question type (label, multi-label, span, ranking), plus per-annotator accuracy-vs-suggestion metrics. **Verified** (Argilla docs, `python_annotation_metrics`; `assign_records` docs confirm "The Feedback Task supports having multiple annotations for your records by default").
   - **Label Studio**: in the free **Community Edition**, "Overlap configuration" (assigning the same task to >1 annotator) and "Agreement metrics" are both marked **✗ not included** on HumanSignal's own edition-comparison page — they require the paid Starter Cloud ("Limited") or Enterprise tier. A student team can still get multiple annotations per task and compute agreement manually via the SDK/pandas (HumanSignal publishes a tutorial doing exactly this), but there is no built-in UI for it. **Verified** (labelstud.io/guide/label_studio_compare, official feature-comparison table).
   - **Doccano**: no built-in inter-annotator agreement at all. A feature request for it (#1846) has been open since 2021 with no resolution; an earlier one (#114, "Compare Annotators") has been open since 2019. **Verified** (GitHub issues #1846, #114, both still open).
7. **Export to a frozen held-out set, data on own host**: Argilla's `dataset.to_disk(path)` writes the full dataset (fields, suggestions, responses) to a local directory with no Hugging Face Hub step required, so the frozen test set never has to leave Daberha's own infrastructure. **Verified** (Argilla docs, `how_to_guides/import_export`, "Local Disk" section). Label Studio and Doccano both export to local JSON/CSV equally easily; this point does not differentiate them.
8. **Licence**: Argilla is Apache-2.0 (confirmed via its GitHub repo metadata and LICENSE file) — free to self-host commercially, consistent with the data-law ticket's finding that training on one Merchant's own data for Daberha's exclusive use is lawful as long as the data stays under Daberha's control. Label Studio Community Edition is also Apache-2.0. Doccano is MIT. No licence blocks self-hosting for any of the three; the data-law constraint is about *where/how* data is processed, which self-hosting on Daberha's own infrastructure satisfies for all three candidates. **Verified** (repo metadata).

**Trade-off to flag**: Argilla's backend requires **Elasticsearch** (or OpenSearch) as its database layer, which is a heavier self-host footprint than Doccano (plain Django + Postgres/SQLite, no search engine) or Label Studio (also no search-engine dependency for Community Edition). **Verified** (Argilla docs: "Argilla is composed of a Python Server with Elasticsearch as the database layer"). For a small student team, this is one extra Docker Compose service (Argilla ships a ready-made `docker-compose.yaml` bundling both), not a redesign — a single `docker compose up` still gets the team running. Given it is the only candidate that meets every ticket requirement without a paid tier or a years-open missing feature, the added container is worth it.

## Evidence

| Claim | Grade | Source |
|---|---|---|
| Argilla v1.26.1 added automatic RTL-language detection to the frontend | Verified | argilla-server CHANGELOG.md, PR #4686 |
| Label Studio has no built-in RTL toggle; needs manual CSS per labeling config | Verified | GitHub label-studio#6642 (HumanSignal support reply) |
| Doccano's RTL span-rendering bug (word order scrambles on annotation) was filed 2020, fixed 2021 only for sequence-labelling projects | Verified | GitHub doccano#769 |
| Argilla suggestions (`rg.Suggestion`) represent model pre-labels distinct from human responses | Verified | Argilla docs, `reference/argilla/records/suggestions` |
| Label Studio supports importing "predictions" as pre-annotations, free in Community Edition | Verified | labelstud.io/guide/predictions |
| Argilla has a native `SpanQuestion` (with overlap option) and `RankingQuestion` | Verified | Argilla docs, `rg.Settings`/`questions` reference |
| Label Studio has an NER/`Labels` tag and a `Ranker` drag-and-drop tag | Verified | Label Studio tag library / templates |
| Doccano has no ranking question type | Unverified (absence) — not found in Doccano's documented project types (text classification, sequence labeling, seq2seq) | Doccano project-type docs |
| Label Studio Community Edition excludes "Overlap configuration" and "Agreement metrics" (Starter Cloud: limited; Enterprise: full) | Verified | labelstud.io/guide/label_studio_compare (official feature table) |
| Argilla datasets support full response overlap by default and ship a Python `AgreementMetrics` module (Krippendorff's alpha, per-annotator metrics) for free | Verified | Argilla docs, `assign_records`, `python_annotation_metrics` |
| Doccano has two long-open, unresolved feature requests for inter-annotator agreement (#1846 since 2021, #114 since 2019) | Verified | GitHub doccano#1846, #114 |
| Argilla `dataset.to_disk()` exports fields/suggestions/responses to a local directory, no Hub required | Verified | Argilla docs, `how_to_guides/import_export` |
| Argilla is Apache-2.0; Label Studio Community Edition is Apache-2.0; Doccano is MIT | Verified | Each project's GitHub repo metadata/LICENSE |
| Argilla's server backend requires Elasticsearch/OpenSearch; Label Studio and Doccano do not need a search engine | Verified | Argilla Docker Quickstart docs |

## What I could not verify

- Whether Doccano explicitly has no ranking/relevance-ordering question type beyond the three documented project types — inferred from the absence of any mention in Doccano's own docs, not a direct "no" statement from the maintainers.
- Real-world labelling throughput/ergonomics for Franco-Arabic (Arabizi, Latin-script transliterated Arabic) specifically — all RTL findings above are about Arabic-script text; Franco-Arabic is written left-to-right in Latin characters, so it is not actually an RTL rendering problem, but no source directly confirms any of the three tools handle mixed Arabic-script/Franco-Arabic text in the same conversation thread cleanly.
- Exact current-year (2026) performance/stability of Argilla's Elasticsearch dependency at small scale (a few annotators, thousands of rows) — reasoned from official Docker Compose docs, not a load test.
- Whether Argilla's Krippendorff's-alpha implementation handles the specific question types Daberha needs (span overlap agreement, ranking agreement) without extra glue code — the docs list it as available per question type but a working end-to-end calculation for a span task was not run.

## What would change the recommendation

- If HumanSignal moves "Overlap configuration" and "Agreement metrics" into Label Studio's free Community Edition, Label Studio becomes a strong alternative since it needs no Elasticsearch and already has solid pre-annotation/ranking support.
- If the team cannot run Elasticsearch/OpenSearch at all (e.g. memory-constrained demo machine), Doccano becomes the fallback for choice + span tasks, with agreement computed externally in a notebook (export CSV, compute Cohen's/Fleiss' kappa with `scikit-learn`/`statsmodels`) and relevance ranking modeled as a single-choice "most relevant of N" question instead of a true ranking widget.
- If a PDPC cross-border-transfer licence (per the data-law ticket) turns out to also cover self-hosted-but-cloud-provisioned infrastructure in a way that blocks all three tools running on a foreign cloud region, the choice of tool is unaffected — all three self-host identically on an Egypt-based host or on-prem machine.

## Next action

Stand up Argilla via its published `docker-compose.yaml` (Argilla server + Elasticsearch) on Daberha's own host, define one `SpanQuestion` dataset for order-detail extraction and one `LabelQuestion`/`RankingQuestion` dataset for Laya's typed questions and catalog relevance, import a small batch of real (consented, per the data-law ticket) Merchant messages pre-labelled by the current rule/model as `Suggestion`s, and have two team members annotate the same batch to confirm the Krippendorff's-alpha agreement metric runs end-to-end before scaling up labelling volume.

## Glossary

- **Pre-labelling / pre-annotation**: a model proposes a label first (shown pre-filled in the UI); a human annotator accepts or corrects it, instead of labelling from scratch.
- **Span task**: marking a start/end stretch of text as an entity (e.g. the substring that is the Shopper's phone number).
- **Choice task**: picking one or more options from a fixed list (e.g. Laya's typed question "is this Shopper angry?" → yes/no/unsure).
- **Inter-annotator agreement**: a statistic (e.g. Cohen's kappa, Krippendorff's alpha) measuring how much two or more annotators agree, used to check that labelling instructions are clear and the labels are trustworthy.
- **Frozen held-out set**: a fixed batch of labelled, real examples set aside and never used for training, used only to score a model consistently over time.
- **RTL (right-to-left)**: the reading/writing direction of Arabic script; a UI must reverse text flow and keep annotation highlights aligned to the correct words when the text is RTL.
- **Self-hostable**: the tool's source is open and it can be run entirely on infrastructure Daberha controls, rather than depending on a vendor's hosted service.

## Sources

- argilla-server CHANGELOG.md (v1.26.1 entry, RTL support, PR #4686) — https://github.com/argilla-io/argilla-server/blob/main/CHANGELOG.md
- Argilla docs, Questions reference (`LabelQuestion`, `SpanQuestion`, `RankingQuestion`) — https://docs.argilla.io/latest/reference/argilla/settings/questions
- Argilla docs, `rg.Suggestion` — https://docs.argilla.io/latest/reference/argilla/records/suggestions
- Argilla docs, `rg.Settings` (Ranking Task) — https://docs.argilla.io/latest/reference/argilla/settings/settings
- Argilla docs, Assign records to your team (full overlap by default) — https://docs.v1.argilla.io/en/develop/practical_guides/assign_records.html
- Argilla docs, Annotation metrics (Krippendorff's alpha, per-annotator metrics) — https://docs.v1.argilla.io/en/latest/reference/python/python_annotation_metrics.html
- Argilla docs, Import and export datasets (Local Disk) — https://docs.argilla.io/latest/how_to_guides/import_export/
- Argilla Docker Quickstart docs (Elasticsearch dependency) — https://docs.v1.argilla.io/en/latest/getting_started/installation/deployments/docker-quickstart.html
- Argilla GitHub repo (licence: Apache-2.0) — https://github.com/argilla-io/argilla
- Label Studio GitHub issue #6642, RTL CSS workaround (HumanSignal support) — https://github.com/HumanSignal/label-studio/issues/6642
- Label Studio docs, Import pre-annotated data — https://labelstud.io/guide/predictions
- Label Studio Community/Enterprise feature comparison table (official) — https://labelstud.io/guide/label_studio_compare
- Label Studio GitHub repo LICENSE (Apache-2.0) — https://github.com/HumanSignal/label-studio
- Doccano GitHub issue #769, RTL span-order bug, fixed 2021 (sequence labelling only) — https://github.com/doccano/doccano/issues/769
- Doccano GitHub issue #1846, inter-rater agreement feature request (open since 2021) — https://github.com/doccano/doccano/issues/1846
- Doccano GitHub issue #114, "Compare Annotators" feature request (open since 2019) — https://github.com/doccano/doccano/issues/114
- Doccano GitHub repo (licence: MIT) — https://github.com/doccano/doccano
- data-law research findings (research/data-law branch) — https://github.com/ahmed-alqasaby/dabarha/blob/research/data-law/research/data-law.md
