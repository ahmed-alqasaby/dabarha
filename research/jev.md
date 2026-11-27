# Research: What is Jev, and is it usable for Egyptian Arabic message understanding? (ticket #4)

Researched 2026-11-27. Glossary terms per `GLOSSARY.md`. One call to Jev is an **Inference**; TypeSafe's own docs call the outputs "typed decisions". In this file that means *typed answers*, never a business **Recommendation**.

## Short answer

- **Jev is real, and Plan v2 describes it correctly.** It is TypeSafe AI's "System One" model, launched in early access on 15 Sep 2026, with v1.14 out since 14 Oct 2026. You send `state` (text, JSON or images) plus typed questions: **Choice** (up to 255 options), **Score** (ordered levels) and **Noul** (yes/no as a probability). You get back typed answers with probabilities and a confidence value. It never generates text.
- **No courier called Jev turned up in Egypt.** The team scaffold's `.env.example` label "shipping/courier API" for `JEV_API_KEY` looks wrong. My guess is a mix-up; it is not verified.
- **Price and speed (TypeSafe's own claims):** $0.042 per million input tokens, output free, 70–500 ms end to end. The service runs on the US West Coast.
- **Access:** you can call it today through OpenRouter with no waitlist. The direct TypeSafe API was still described as early access.
- **Arabic: no primary evidence.** TypeSafe publishes no list of supported languages and no Arabic eval. Its 1.14 changelog only says "better multilingual support". The only Arabic numbers come from one vendor blog (Entagl): 96.5% on Arabic against 99.1% on English. Its misses were dialect mix-ups, and they came with low confidence.
- **No published data at all for Egyptian Arabic or Franco-Arabic DMs.** It does not accept audio, so voice notes need transcription first.
- **Verdict:** it may well work, but nobody has shown it works for Egyptian Arabic. Day 1–3 must run a labelled side-by-side test against the LLM-with-structured-output fallback (§6).

## 1. What Jev is (evidence)

| Claim | Value | Source | Grade |
|---|---|---|---|
| Maker | TypeSafe AI, San Francisco; founder Diogo Almeida (ex-OpenAI), with Erik Gafni and Sasha Sheng | [Launch blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev), [InfoQ 2026-10-01](https://www.infoq.com/news/2026/10/typesafe-ai-jev-released/) | First-party + Secondary |
| Release | Early access 15 Sep 2026; Jev 1.14 on 14 Oct 2026 (`jev-1.14.0`; `jev-latest` points to it); `jev-1.13.0` still served | [Launch blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev), [Models](https://docs.typesafe.ai/models), [Changelog](https://docs.typesafe.ai/changelog) | Verified (docs) |
| What it does | Reads `state` + typed `questions` and returns only typed answers: no text, no reasoning, no explanations | [Introduction](https://docs.typesafe.ai/introduction), [Quick start](https://docs.typesafe.ai/introduction/quickstart), [OpenRouter Jev hub](https://openrouter.ai/docs/guides/community/jev) | Verified |
| Question types | **Choice**: one option from up to 255, with a probability per option plus `confidence`. **Score**: position on ordered levels, with per-level probabilities and `confidence`. **Noul**: probability of yes, no separate confidence. **Box**: image bounding box, 1.14 only | [Primitives](https://docs.typesafe.ai/primitives), [Choice](https://docs.typesafe.ai/primitives/choice), [Noul](https://docs.typesafe.ai/primitives/noul) | Verified |
| Typed output | Answers are always one of the options you supplied; "never a value outside them". Accuracy is a separate matter: an HN commenter notes it "can still emit a completely wrong valid value" | [Primitives](https://docs.typesafe.ai/primitives), [InfoQ](https://www.infoq.com/news/2026/10/typesafe-ai-jev-released/) | Verified (schema) / Secondary (critique) |
| Probabilities | Calibrated probabilities are the core product (training method "RLCD"); docs suggest thresholds such as 0.7/0.3 for Noul and confidence-based routing to a human | [Confidence](https://docs.typesafe.ai/confidence), [Routing by confidence](https://docs.typesafe.ai/patterns/confidence-routing) | Verified that they are returned; **calibration quality is a first-party claim** |
| Inputs | Text (string, JSON object, array) and PNG/JPEG images; **no audio or video** | [Models](https://docs.typesafe.ai/models) | Verified |
| Context | 64k tokens per request / 32k per question by default; 262k with the `TypeSafe-Danger-Zone-Long-Context` header ("slower and less accurate") | [Models](https://docs.typesafe.ai/models) | Verified |
| Customisation | No fine-tuning or LoRA; the same weights serve everyone. You shape answers through `state`, `instructions` and `criteria` | [Models § Customizing Jev](https://docs.typesafe.ai/models) | Verified |
| API | `POST https://api.typesafe.ai/v1/systemone`, Bearer key; Python (`typesafe-sdk`) and JS (`@typesafe-ai/sdk`) SDKs; LangChain integration | [Quick start](https://docs.typesafe.ai/introduction/quickstart), [SDKs](https://docs.typesafe.ai/sdk) | Verified |
| Known weak spots | Counting, arithmetic, date comparison, long noisy state, numeric/hex values, instructions that conflict with criteria | [Model jaggedness](https://docs.typesafe.ai/model-jaggedness) | First-party |

Example response, abridged from the [quick start](https://docs.typesafe.ai/introduction/quickstart):

```json
{"model":"jev-1.14.0","answers":{
  "department":{"type":"choice","choice":"technical","confidence":1.0,"probabilities":{"billing":0.0,"technical":1.0,"sales":0.0}},
  "is_urgent":{"type":"noul","noul":0.99}},
 "usage":{"input_tokens":428,"output_tokens":73}}
```

## 2. Price, latency, rate limits, access, terms

| Item | Value | Source | Grade |
|---|---|---|---|
| Price | $0.042 / M input tokens ($42 / B); output tokens free | [Models](https://docs.typesafe.ai/models); OpenRouter API `prompt: 0.000000042, completion: 0` for `typesafe/jev-1.14` | Verified |
| Billing model | Prepaid credits; promotional credits at TypeSafe's discretion | [MCA §8.2](https://typesafe.ai/legal/mca) | Verified |
| Latency (vendor) | "70ms–500ms" end to end; "our published evals are generally run from our laptops on the West Coast (this is where our service is currently based)" | [Launch blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev) | First-party |
| Latency (third party) | Median 76 ms, upper quartile 270 ms, from an analysis of launch tweets; one vendor's test had a median of 329 ms vs 1,598 ms for Gemini | [InfoQ](https://www.infoq.com/news/2026/10/typesafe-ai-jev-released/) (via OpenChamber); [Entagl](https://www.entagl.com/blog/typesafe-jev-benchmark-ai-decision-models) | Secondary / Anecdote |
| Latency from Egypt | Not measured; expect added round-trip to a US West Coast host | — | **Unverified [INFERENCE]** |
| Rate limits | Per organisation, in tokens/s and requests/s, shown in the console; `429` and `529 Overloaded` are retried by the SDKs. One article cites 250k tokens/s and 1,200 req/min (dynamic) | [Models § Rate limits](https://docs.typesafe.ai/models), [Errors](https://docs.typesafe.ai/api/errors), [Apidog](https://apidog.com/blog/how-to-access-jev/) | Verified (mechanism) / Secondary (numbers) |
| Direct access | Launched as "early access" with a waitlist; site footer still says "Try … Jev, in early access"; no published wait time | [Homepage](https://typesafe.ai/), [Apidog](https://apidog.com/blog/how-to-access-jev/) | First-party / Secondary |
| Access without waitlist | **OpenRouter**: "There's no waitlist or separate TypeSafe account." Model `typesafe/jev-1.14`, Decisions API `POST /api/alpha/decisions` or System One API `/api/v1/systemone` (TypeSafe SDK with a changed base URL). Note: OpenRouter sends requests over ~32k bytes, and every image request, to TypeSafe's long-context mode. Vercel AI Gateway is a second route (AI SDK only) | [OpenRouter Jev hub](https://openrouter.ai/docs/guides/community/jev), [Vercel changelog](https://vercel.com/changelog/typesafe-ai-jev-now-available-on-ai-gateway) | Verified (OpenRouter docs + live model API) |
| Data use | Not trained on customer requests/responses; ZDR for enterprise; OpenRouter lists a `typesafe/zdr` endpoint | [Models § Data handling](https://docs.typesafe.ai/models), [Legal](https://docs.typesafe.ai/legal) | First-party / Verified (endpoint listing) |
| Terms | US-centred: site Terms say it is "intended for visitors located within the United States"; MCA has a US export/sanctions clause (Egypt is not named; no Egypt-specific bar found); JAMS arbitration; "AS IS" | [Terms](https://typesafe.ai/legal/terms), [MCA](https://typesafe.ai/legal/mca) | Verified (text read); legal effect for an Egyptian student team **unverified** |
| Model churn | Promised 60 days' notice before deprecating 1.13, 30 days for 1.14; the `jev-latest` alias moves and answers can change, so pin a version | [1.14 blog](https://typesafe.ai/blog/jev-1-14), [Models § Aliases](https://docs.typesafe.ai/models) | First-party |

## 3. Arabic, Egyptian dialect, Franco-Arabic, voice notes

| Question | What exists | Source | Grade |
|---|---|---|---|
| Official language list? | **None found** in the docs index ([llms.txt](https://docs.typesafe.ai/llms.txt)) or the model pages. Docs say only that it "understands natural-language input" | [System One](https://docs.typesafe.ai/concepts/system-one) | Verified (absence) |
| Multilingual statements | Changelog for 1.14: "Better multilingual support." Blog: "we expect the largest gain in multi-lingual support" | [Changelog](https://docs.typesafe.ai/changelog), [1.14 blog](https://typesafe.ai/blog/jev-1-14) | First-party |
| "English is primary" | Entagl and Failproof quote TypeSafe docs saying English is the primary training language and others are "handled but not equally well". **I could not find that sentence in the current docs**; it may be in the JS-only FAQ or an older page | [Entagl](https://www.entagl.com/blog/typesafe-jev-benchmark-ai-decision-models), [Failproof](https://befailproof.ai/jev/language-support) | Secondary (unlocated) |
| Arabic accuracy | One vendor test: 283 hand-labelled cases across 13 tasks, including "four Arabic varieties" and "Arabic in Latin letters" (Franco-Arabic), plus a replay of a mostly-Arabic WhatsApp workspace. Results: English 99.1%, Turkish 98.4%, **Arabic 96.5%**. 6 of 9 Arabic misses were dialect mix-ups (Gulf read as Egyptian/Levantine), all at confidence 0.36–0.40, so an 85% gate caught them. No per-variety or Franco-Arabic breakdown published; small n; written by a company selling a competing product | [Entagl](https://www.entagl.com/blog/typesafe-jev-benchmark-ai-decision-models) | Anecdote / Vendor marketing |
| Template-text trap | The same test found Jev leaned on pre-filled click-to-WhatsApp ad text ("I'd like to know more…"), once at 0.92 confidence. Relevant to Instagram/WhatsApp ad traffic | [Entagl](https://www.entagl.com/blog/typesafe-jev-benchmark-ai-decision-models) | Anecdote |
| Egyptian Arabic / Franco-Arabic fashion DMs | **No public evaluation found** | — | Unverified |
| Voice notes | Not supported: no audio input. Needs a transcription step (e.g. the scaffold's `WHISPER_API_KEY`) before Jev | [Models](https://docs.typesafe.ai/models) | Verified |
| Writing replies | Jev cannot generate replies. A generative LLM is still needed for Shopper-facing text | [Introduction](https://docs.typesafe.ai/introduction), [OpenRouter FAQ](https://openrouter.ai/docs/guides/community/jev) | Verified |

## 4. Is there an Egyptian courier called "Jev"?

**None found.**

- Searches in English and Arabic for Jev + courier/shipping/COD in Egypt returned none.
- Lists of carriers serving Egyptian e-commerce don't include Jev either ([WeSell, 17 carriers](https://wesell.world/en/integrations), [Elmatajer guide, Oct 2026](https://elmatajer.com/guides/shipping-companies-online-stores-egypt?lang=en)). They name Bosta, Aramex, Mylerz, ShipBlu, J&T Express Egypt, Egypt Express, Turbo and others.
- The closest names are **J&T Express Egypt** and **JD Express** ([jdexpress-eg.com](https://jdexpress-eg.com/our-services)).

The scaffold line `JEV_API_KEY=… # Orders/COD: shipping/courier API` was added in the single scaffold commit `a155419` (Rahma Dawy, 2026-11-27). Nothing else in the repo references Jev or a courier integration.

[INFERENCE] The label is most likely a mislabel of the Plan v2 Jev model, or a confusion with J&T or JD Express. Ask the author.

## 5. Brief comparison with the plan's fallback (LLM classifier with structured output)

Prices are per million tokens from the live OpenRouter model API (`/api/v1/models`, read 2026-11-27); direct-provider prices may differ.

| | Jev 1.14 | GPT-5.4-mini / GPT-5-mini (structured outputs) | Gemini 3.5 Flash / 3.5 Flash-Lite (structured outputs) |
|---|---|---|---|
| Output | Typed answers only; schema always valid | JSON constrained to a schema; can also write the reply text | Same as GPT |
| Probabilities | Per option + confidence, calibrated (first-party claim) | None natively on OpenRouter for these models (no `logprobs` listed); a self-reported confidence is uncalibrated | None (no `logprobs` listed) |
| Price in / out | $0.042 / free | 5.4-mini $0.75 / $4.50; 5-mini $0.25 / $2.00 | 3.5 Flash $1.50 / $9.00; 3.5 Flash-Lite $0.30 / $2.50 |
| Rough cost per DM classification (~1,000 input + ~100 output tokens) [my arithmetic] | ≈ $0.00004 | ≈ $0.0012 (5.4-mini) / $0.00045 (5-mini) | ≈ $0.0024 / $0.00055 |
| Latency | 70–500 ms (vendor), US West Coast | Typically 1–2 s for this size; Entagl measured 1.6 s median for its Gemini baseline | similar |
| Arabic / Egyptian evidence | One small vendor test (§3) | Not researched here (out of scope) | Not researched here |
| Audio | No | gpt-audio-mini accepts audio | Gemini models accept audio (not checked per model) |
| Access | OpenRouter today; direct API early access | GA | GA |

**Also relevant:** Jev is no longer the only model of this kind. As of Oct 2026 OpenRouter lists **22+ "decision models"** behind one Decisions API (45 entries in the live list), including:

- `openai/gpt-6-luna-decisions` ($0.10/M input)
- `google/gemini-decision-1` ($0.10/M input; accepts audio)
- Microsoft, Perplexity, Cloudflare and Liquid models

The same request body works with any of them by changing `model`. Sources: [OpenRouter Jev hub](https://openrouter.ai/docs/guides/community/jev), `GET https://openrouter.ai/api/v1/models?output_modalities=decisions`. Grade: Verified (listing); quality not evaluated.

Cost is immaterial at demo scale. At 10,000 Inferences every option above costs under about $25 [my arithmetic]. The real differences are calibrated probabilities, latency, and proven Egyptian-Arabic accuracy.

## 6. What I could not verify, and the Day 1–3 test

**Unverified:**

- Any Egyptian Arabic or Franco-Arabic accuracy for Jev.
- Whether its calibration holds for that traffic.
- Latency from Egypt.
- The location of the "handled but not equally well" quote.
- Whether TypeSafe's US-centred terms matter for an Egyptian team (OpenRouter avoids a direct TypeSafe account).
- The intent behind the scaffold's `JEV_API_KEY` label.

**Smallest test that resolves the biggest gap (about half a day):**

1. Collect **~150 real or realistic Shopper messages**: Egyptian Arabic, Franco-Arabic, mixed with English, and Whisper transcripts of ~20 voice notes. Include ad-template openers. Two native speakers label intent, urgency and needs-human *before* running any model.
2. Make **one OpenRouter key**. Run the same question set on `typesafe/jev-1.14` (pinned), one Decisions-API alternative (e.g. `google/gemini-decision-1`), and the LLM fallback (e.g. `openai/gpt-5.4-mini` with JSON schema).
3. **Report per model:**
   - accuracy, split by Egyptian vs Franco vs transcript;
   - accuracy bucketed by Jev confidence/probability (e.g. ≥0.85 vs below), to check the routing gate;
   - p50/p95 latency measured from Egypt;
   - cost from `usage.cost`.
4. **Pass bar:** pick it before running, e.g. Jev within 2 points of the fallback on Egyptian/Franco, and errors concentrated below the gate.

## 7. What would change the answer

**Against Jev:**

- Jev clearly below the LLM fallback on Egyptian/Franco messages.
- Its confidence not separating right from wrong on that traffic.
- p95 latency from Egypt too high for the DM flow.
- Losing OpenRouter access.

**For Jev:**

- Parity on Egyptian/Franco accuracy plus a working confidence gate. That makes it a cheap, fast first-pass classifier that sends the uncertain cases to Staff or to an LLM.

## Implications for the decision tickets

Facts only; the choice belongs to the HITL decision ticket.

- **Jev can't be the whole message-understanding layer.** It writes no replies, takes no audio, and can't be fine-tuned. Any design needs a transcription step and a generative LLM for Shopper replies. Jev can only fill the classify/route/needs-human slot.
- **Its typed probabilities fit Daberha's needs.** The needs-human threshold and the Inference logs used as evaluation data map directly onto Jev's probabilities and confidence. The fallback LLM gives schema-valid JSON but no native calibrated probabilities.
- **Arabic quality is the deciding unknown.** It must be measured (§6) before any architecture commits to Jev.
- **Lowest-friction access is OpenRouter.** One key, no waitlist. The Decisions API there also lets the team swap Jev for other decision models without code changes, which limits lock-in to a startup launched two months ago.
- **`JEV_API_KEY` in the scaffold's `.env.example` sits under "Shipping (Orders/COD)".** It needs correcting or explaining. No courier of that name was found, so the courier/COD integration ticket(s) should name a real carrier (e.g. Bosta, J&T Express Egypt, Mylerz) instead.

## Glossary

- **System One model**: TypeSafe's term for a model that returns typed answers instead of generated text.
- **Choice / Score / Noul / Box**: Jev's question types. Choice: pick an option. Score: place on ordered levels. Noul: probability of yes. Box: image region.
- **Calibrated probability**: a stated 0.9 is right about 9 times in 10.
- **Structured output (LLM)**: an LLM forced to emit JSON that matches a schema. The JSON is valid, but there is no built-in calibrated probability.
- **OpenRouter**: a third-party API that resells many models under one key and bill.
- **ZDR**: zero data retention.

## Sources (accessed 2026-11-27)

- TypeSafe docs: [Introduction](https://docs.typesafe.ai/introduction), [Quick start](https://docs.typesafe.ai/introduction/quickstart), [Models](https://docs.typesafe.ai/models), [Changelog](https://docs.typesafe.ai/changelog), [Primitives](https://docs.typesafe.ai/primitives), [Confidence](https://docs.typesafe.ai/confidence), [Model jaggedness](https://docs.typesafe.ai/model-jaggedness), [Errors](https://docs.typesafe.ai/api/errors), [Legal](https://docs.typesafe.ai/legal), [llms.txt](https://docs.typesafe.ai/llms.txt)
- TypeSafe blog: [Introducing System One Models & Jev (2026-09-15)](https://typesafe.ai/blog/introducing-system-one-models-and-jev), [Jev 1.14 (2026-10-14)](https://typesafe.ai/blog/jev-1-14); [Homepage](https://typesafe.ai/); [Terms](https://typesafe.ai/legal/terms); [MCA](https://typesafe.ai/legal/mca)
- OpenRouter: [Jev hub](https://openrouter.ai/docs/guides/community/jev); live API `https://openrouter.ai/api/v1/models`, `…?output_modalities=decisions`, `…/models/typesafe/jev-1.14/endpoints`
- Press: [InfoQ, 2026-10-01](https://www.infoq.com/news/2026/10/typesafe-ai-jev-released/)
- Third-party / vendor content:
  - [Entagl benchmark (Sep 2026)](https://www.entagl.com/blog/typesafe-jev-benchmark-ai-decision-models)
  - [Failproof language guide (2026-09-22)](https://befailproof.ai/jev/language-support)
  - [Apidog: How to access Jev (Sep 2026)](https://apidog.com/blog/how-to-access-jev/)
  - [Apidog: What is Jev](https://apidog.com/blog/what-is-jev/)
  - [Sanity glossary](https://www.sanity.io/glossary/jev-typesafe-ai-model)
- Egyptian carriers: [WeSell integrations](https://wesell.world/en/integrations), [Elmatajer guide](https://elmatajer.com/guides/shipping-companies-online-stores-egypt?lang=en), [JD Express](https://jdexpress-eg.com/our-services)
- Team scaffold: `/tmp/daberha-team/.env.example` line 18, commit `a155419`

**Blocked/partial sources:**

- The FAQ answers on typesafe.ai (homepage and launch blog) render only with JavaScript; their text was not read.
- OpenRouter's live latency fields for Jev were `null` at read time.
