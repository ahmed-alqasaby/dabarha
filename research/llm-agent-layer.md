# How do production commerce chat agents combine LLM tool calls with verified data?

Ticket: [#6](https://github.com/ahmed-alqasaby/dabarha/issues/6) · Blocks: [#9](https://github.com/ahmed-alqasaby/dabarha/issues/9) (the decision) · Researched 2026-11-27

## Short answer

1. Most published production systems are **constrained**: a router or fixed workflow, with an LLM making bounded choices inside it. In the 2025 *Measuring Agents in Production* study, 16 of 20 interviewed teams used structured workflows, 17 of 20 wrote their own orchestration instead of using a framework, and 68% of surveyed agents run at most 10 steps before a human steps in. Open tool-calling loops do exist (Shopify Sidekick, Klarna on LangGraph), but those teams keep the tool list small and lean heavily on evaluation.
2. **No framework or schema stops a model from writing a wrong price.** Strict structured outputs (OpenAI, Anthropic, Gemini) guarantee the *shape* of the output. They do not guarantee that the values are true. Every system that publishes its method relies on code outside the model. Three patterns appear: (a) **slots filled by code**, where the model picks SKUs and wording and the code writes in the numbers; (b) an **output validator** that compares the reply with the tool results and makes the model retry; (c) a **check-and-block** step that hands the conversation to a human when the check fails (DoorDash, Uber, and Daberha's current `/reply` check).
3. **Frameworks.** Pydantic AI, the OpenAI Agents SDK and LangGraph each provide typed outputs, validation hooks, conversation memory and human approval. None is required. A 15-step pipeline works with plain provider SDK calls.
4. **Cost.** Small models in Nov 2026 cost $0.10–$0.75 per 1M input tokens. Estimated per Shopper turn: about $0.0003–0.0015 for a pipeline and about $0.001–0.005 for an agent (assumed token counts, see §5). Latency grows with the number of LLM calls made one after another, not with the price per token.
5. **Evaluation in production** uses three layers: per-step metrics (intent F1, Recall@k, rate of failed reply checks), end-to-end task success judged on the final database state (τ-bench), and trajectory checks on which tools were called, plus pass^k for consistency. Arabic is absent from the public agent benchmarks. Daberha needs its own frozen Egyptian/Franco test set either way.

## Glossary (terms used below)

| Term | Meaning |
|---|---|
| Fixed pipeline / workflow | Code decides the order of steps (classify → route → retrieve → reply). The LLM fills single steps. |
| Tool-calling agent | The LLM decides which function ("tool") to call next and when to stop, in a loop. |
| Hybrid / router + constrained agent | Code routes first (by intent). Inside a route, an LLM may call only a small allowed set of tools and must return a typed output. |
| Structured output / strict mode | The provider constrains generation to a JSON Schema. This guarantees shape, not truth. |
| Output validator / guardrail | Code that inspects the model's output (or tool calls) and accepts it, makes the model retry, or blocks it. |
| Trajectory eval | A test on *which tools were called in which order*, not only on the final text. |
| pass^k | Probability that the agent solves the same task in **all** k repeated trials (a consistency measure from τ-bench). |
| LLM-as-judge | An LLM that grades outputs. It is trustworthy only after its agreement with human labels has been measured. |

## 1. How production systems are structured

| System (domain) | Structure | How data is grounded | Grade | Source |
|---|---|---|---|---|
| 20 interviewed deployments, 86 surveyed (26 domains) | 16/20 structured workflows, not open-ended planning. 17/20 custom orchestration calling model APIs directly. 68% run ≤10 steps before human intervention. 70% prompt off-the-shelf models. 74% rely mainly on human evaluation. | n/a | Verified for the abstract; the 16/20 and 17/20 figures are Secondary (from the SurgeX summary of the paper) | [arXiv 2512.04123](https://arxiv.org/abs/2512.04123); [SurgeX summary](https://surgexlabs.ai/resources/agents-in-production) |
| Shopify Sidekick (merchant admin assistant) | Single-agent "agentic loop" with tools. Over 20 tools the boundaries blur, and over 50 the system becomes "difficult to reason about". Fixes: "Just-in-Time instructions" returned with the tool results, and "avoid multi-agent architectures early". | Tools query store data. Procedural checks (schema, syntax) are combined with LLM judges. | First-party | [Shopify Engineering, Aug 2025](https://shopify.engineering/building-production-ready-agentic-systems) |
| Klarna AI assistant (payments/refunds support) | LangGraph; requests are *routed* to task-specific handlers ("controllable agent architecture"); prompts are tailored per scenario | Not described | First-party (vendor case study) | [LangChain blog, Feb 2025](https://www.langchain.com/blog/customers-klarna) |
| DoorDash Dasher support chatbot | RAG answers with a two-tier guardrail: a cheap similarity check against knowledge-base passages, then an LLM evaluator only on flagged responses. A failed check hands the conversation to a human. Replacing raw tool logs with a structured case summary cut hallucinations by 90% in simulation. | Check-and-block, then human | Secondary (DoorDash blocked by Cloudflare 403; via SurgeX) | [DoorDash 2024](https://careersatdoordash.com/blog/large-language-modules-based-dasher-support-automation/), [DoorDash 2026](https://careersatdoordash.com/blog/doordash-simulation-evaluation-flywheel-to-develop-llm-chatbots-at-scale/) via [SurgeX](https://surgexlabs.ai/resources/agents-in-production) |
| LinkedIn assistant | Router to specialist agents. Small models route and retrieve, larger models write. A repairing parser cut schema errors from ~10% to ~0.01%. | Internal APIs wrapped as "skills" | Secondary (via SurgeX) | [LinkedIn Eng 2024](https://www.linkedin.com/blog/engineering/generative-ai/musings-on-building-a-generative-ai-product) |
| Rasa CALM (vendor framework for customer-service bots) | The LLM only produces *commands* (start flow, set slot). A deterministic dialogue manager runs the business-logic "flows". The framework is designed for small fine-tuned models (e.g. Llama 8B). | "LLMs keep the conversation fluent but don't guess your business logic" | First-party | [Rasa CALM docs](https://rasa.com/docs/learn/concepts/calm) |
| Anthropic guidance | Separates *workflows* (predefined code paths; "routing" sends distinct categories to specialised prompts) from *agents*. Advises "find the simplest solution possible". Customer support is named as a good fit for agents *with* tools and human oversight. | n/a | First-party | [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) |
| Why this matters legally | A tribunal held Air Canada liable for wrong fare-policy information its chatbot gave a customer | n/a | Verified (decision PDF) | [Moffatt v. Air Canada, 2024 BCCRT 149](https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do?format=pdf) |

**What the evidence does *not* show:** I found no published write-up of a *DM-commerce* bot (Instagram/WhatsApp fashion seller) that discloses its architecture. The systems above are support or merchant-admin assistants. The parallel to Daberha is an inference.

## 2. The three options compared

| | A. Fixed pipeline (current contract) | B. Tool-calling agent | C. Hybrid: router + constrained agent |
|---|---|---|---|
| Who decides the next step | n8n/FastAPI code, by intent | The LLM, in a loop | Code chooses the route; inside the route the LLM may call only the allowed tools |
| LLM calls per Shopper turn (sequential) | 1–2 (understand, reply) + embedding | 2–4 (every tool round trip is another LLM call) | 2–3 |
| Multi-turn order drafting (size → colour → address) | Needs explicit slot state in `conversations.state` plus code for each step | Natural for the model. Consistency is the weak point (τ-bench: GPT-4o pass^8 < 25% in retail) | Rasa-CALM style: the LLM extracts slots or commands, code owns the draft |
| Where prices can leak | Only in the reply-writing step | Any free-text turn | Only in the reply step, which is guarded |
| Per-step metrics (intent F1, Recall@3) | Direct: each step is an endpoint | Indirect: intent is implicit, so it must be read from the trajectory | Direct for the router and search; trajectory evals for the agent part |
| Handles off-script messages ("is this the same as the one in the story?", mixed questions) | Poorly: one intent per message | Well | Medium to well |
| Production precedent | DoorDash, Uber Genie (RAG + check), LinkedIn router | Shopify Sidekick | Klarna (routed LangGraph), LinkedIn, Rasa CALM |

## 3. Guardrail patterns that keep prices, stock and totals in code

| Pattern | How it works | Guarantee strength | Framework support | Evidence |
|---|---|---|---|---|
| **Structured reply slots filled by code** | The model returns e.g. `{skus:[…], message_ar:"… {price:SKU1} …", ask_for:[size]}`. Code replaces each placeholder with `variants.price_egp` / `stock_qty`. The model never writes the digits. | By construction (the model cannot emit a price), but placeholders must be validated against the SKUs it was given | Any typed-output feature (Pydantic `output_type`, OpenAI/Anthropic/Gemini strict schemas) | Pattern: Rasa CALM "LLM doesn't guess business logic" (first-party); Daberha rule "totals in SQL" |
| **Output validation against tool results, with retry** | After generation, parse every number and SKU in the text and compare it with the values the tools returned during this run. On mismatch, ask the model to retry; after N failures, hand off. | Strong if the parser is complete (digits, Arabic-Indic digits, words) | Pydantic AI `@agent.output_validator` + `ModelRetry` (retry budget defaults to 1, configurable) — [docs](https://ai.pydantic.dev/output/); OpenAI Agents SDK output guardrails / tool guardrails with tripwires — [docs](https://openai.github.io/openai-agents-python/guardrails/) | Verified (docs) |
| **Post-generation check-and-block** | Same comparison, but no retry: a failed check means "do not send" and "hand off to Staff" | Strong; costs coverage, not correctness | Framework-free; this is today's `/reply` `check.ok` | DoorDash two-tier guardrail + human fallback (secondary) |
| **Citations / provenance** | Each claim carries the id of its source (Uber Genie cites document links). For commerce, every price is tied to a SKU, so a checker can resolve it. | Makes checking mechanical | Any | Uber Genie (secondary via SurgeX) |
| **Totals only in SQL** | The order total is never generated, only read back (`order_totals` view / trigger) | By construction | n/a | Daberha contract |
| **Constrain tool choice** | Limit which tools the model may call per route; force a specific tool | Reduces wrong tool paths; says nothing about the text | OpenAI `tool_choice` `required` / forced / `allowed_tools` ([docs](https://developers.openai.com/api/docs/guides/function-calling)); Anthropic `tool_choice` `any`/`tool` (some models reject forced tool use with thinking — [docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use)) | Verified |
| **Strict schemas** | Grammar-constrained JSON for outputs and tool arguments | **Shape only.** OpenAI: apps must still "validate any business rules that the schema does not express" ([docs](https://developers.openai.com/api/docs/guides/structured-outputs)); Anthropic strict tool use + JSON outputs ([docs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)) | Verified |
| **Human approval before an action** | Pause the run before a sensitive tool call (e.g. creating an order) | Strong for actions | OpenAI Agents SDK `needs_approval` + serialisable `RunState` ([docs](https://openai.github.io/openai-agents-python/human_in_the_loop/)); LangGraph `interrupt()` + checkpointer ([docs](https://docs.langchain.com/oss/python/langgraph/interrupts)); Pydantic AI `requires_approval` deferred tools ([docs](https://ai.pydantic.dev/deferred-tools/)) | Verified |

Practical points for the checker (inference from Egyptian usage, not from a source): prices appear as `350`, `٣٥٠`, `350ج`, `350 geneh/LE` and in words. A checker that only matches ASCII digits will miss some, so normalise Arabic-Indic digits first. Shopify reports that even with procedural validators, models still invent ids and enum values ("schema violations: hallucinating IDs"), which is why SKUs must also be checked against the tool results (first-party).

## 4. Frameworks (Python)

| | Pydantic AI | OpenAI Agents SDK | LangGraph | Plain provider SDK |
|---|---|---|---|---|
| Model | Agent with typed `output_type`, `deps` injection, tools | Agents + handoffs (handoff = tool `transfer_to_<agent>`) | Explicit state graph (nodes/edges). Workflows *and* agents. | Your own loop |
| Output checks | `output_validator` → `ModelRetry`; output functions | Input/output guardrails (tripwire), per-tool guardrails | Write a validation node | Your own code |
| Per-conversation state | `message_history` / `conversation=` carried between runs ([docs](https://ai.pydantic.dev/message-history/)) | Sessions (SQLite, Redis, SQLAlchemy, …) ([docs](https://openai.github.io/openai-agents-python/sessions/)) | Checkpointer keyed by `thread_id` ([docs](https://docs.langchain.com/oss/python/langgraph/interrupts)) | Load from `messages` + `conversations.state` |
| Human-in-the-loop | Deferred tools / `requires_approval` | `needs_approval`, interruptions, resumable `RunState` | `interrupt()` / `Command` resume | Status flag + event |
| Multi-provider | Yes (OpenAI, Anthropic, Google, Groq, OpenRouter …; docs examples use current `gemini-3.8-flash`) | OpenAI-first; other providers via adapters [unverified detail] | Yes, via LangChain models | Per provider |
| Evals | Pydantic Evals: datasets, LLM judge, span-based `HasMatchingSpan` (assert which tools ran) ([docs](https://ai.pydantic.dev/evals/evaluators/span-based/)) | Built-in tracing | LangSmith; open-source `agentevals` trajectory match (strict / unordered / subset / superset) ([repo](https://github.com/langchain-ai/agentevals)) | Your own |
| Production references | — | — | Klarna (vendor case study) | 17/20 teams in the MAP study |

Note on handoffs: the "handoff" in the OpenAI Agents SDK moves the conversation **between agents**, not to a human. Handing off to Staff is a separate mechanism in every framework (a terminal output or approval interrupt that code turns into `conversation.handed_off`).

## 5. Cost and latency (small models, list prices on 2026-11-27)

| Model | Input $/1M | Output $/1M | Cached input $/1M | Source |
|---|---|---|---|---|
| Claude Haiku 5.5 | 0.10 (≤100k prompt) | 0.50 | 0.01 | [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing). Note: Claude 4.7+ tokenizer produces ~30% more tokens for the same text. |
| Gemini 3.5 Flash-Lite | 0.30 | 2.50 | 0.03 | [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) |
| Gemini 3.8 Flash | 0.75 until 31 Dec 2026, then 1.50 | 3.75, then 7.50 | 0.075 | same |
| GPT-6.1 Terra (Flex tier) | 0.50 | 2.50 | 0.025 | [OpenAI pricing](https://developers.openai.com/api/docs/pricing) (standard-tier row not captured; Flex is 50% of standard for the other listed models, so standard is probably ~1.00/5.00 [inference]) |
| GPT-6 Luna (Flex tier) | 0.05 | 0.25 | 0.005 | same |

Per-turn estimate (inference; assumed tokens: pipeline 2 calls ≈ 2,100 in / 190 out; agent ≈ 3 calls ≈ 7,500 in / 300 out, no caching):

| Model | Pipeline / turn | Agent / turn | Agent, 10-turn conversation |
|---|---|---|---|
| Haiku 5.5 | ≈ $0.0003 | ≈ $0.0009 | ≈ $0.009 |
| Gemini 3.5 Flash-Lite | ≈ $0.0011 | ≈ $0.0030 | ≈ $0.03 |
| GPT-6.1 Terra (Flex) | ≈ $0.0015 | ≈ $0.0045 | ≈ $0.045 |

- Cost is small in absolute terms at demo scale. The agent multiplier (~3×) comes from resending the system prompt, tool schemas and history on every tool round trip. Prompt caching cuts that resent input by ~10× on all three providers.
- **Latency** is governed by the number of LLM calls made one after another. LinkedIn: "for a 200-token reasoning step, 10 extra milliseconds per token adds two seconds" (secondary). I could not extract measured time-to-first-token for these models: Artificial Analysis renders its numbers client-side. **Gap: measure it on our own prompts.**
- Shopify reports post-training open models to take over token-heavy work, with serving costs cut 96% ([Shopify, 2026](https://shopify.engineering/sidekicks-continual-learning-loop), first-party). Not relevant at demo scale.

## 6. Arabic / Egyptian dialect / Franco-Arabic quality

| Finding | Grade | Source |
|---|---|---|
| LLMs *understand* dialectal Arabic better than they *produce* it, because they are reluctant to write in dialect. Few-shot examples overcome this. | Verified (abstract) | [AL-QASIDA, ACL Findings 2025](https://aclanthology.org/2025.findings-acl.1137/) |
| Nile-Chat (4B, 3×4B-A6B, 12B) handles Egyptian Arabic in **Arabic and Latin (Franco) script**. It outperforms Llama, Jais and ALLaM on Egyptian benchmarks; the 12B model scores +14.4% over Qwen2.5-14B on Latin-script benchmarks. | Verified (abstract; self-reported benchmark = first-party claim) | [Nile-Chat, ArabicNLP 2025](https://aclanthology.org/2025.arabicnlp-main.25/) |
| 19 open-weight models (1B–13B) vary substantially across dialects, including Egyptian | Verified (abstract) | [DialectalArabicMMLU, LREC 2026](https://aclanthology.org/2026.lrec-1.251/) |
| Grounded six-turn dialogue benchmark with 10k Egyptian conversations, built with frontier LLMs and native-speaker review | Verified (abstract) | [Shawarma Chats, ArabicNLP 2025](https://aclanthology.org/2025.arabicnlp-main.39/) |
| τ²-bench language packs: English, Spanish, Portuguese, Hindi, Chinese, Korean. **No Arabic.** | Verified | [tau2-bench repo](https://github.com/sierra-research/tau2-bench) |

These papers only cover the open models they tested. I found no head-to-head public numbers for Claude Haiku 5.5, Gemini 3.x Flash(-Lite) or GPT-6 small models on Egyptian or Franco *tool calling*. **Unverified; this needs our own test set.**

## 7. How each step is evaluated on frozen test sets

| Level | What is measured | Example metric | Fits option | Evidence |
|---|---|---|---|---|
| Per step | Each component in isolation | Intent macro-F1; search Recall@3; transcription WER; reply-check mismatch rate | A, C (B only via trajectory) | Daberha plan; standard |
| End-to-end, state-based | Did the conversation produce the right **final database state** (e.g. a draft order with correct SKU, qty, address)? | Task success rate | A, B, C | τ-bench compares the final DB state with an annotated goal state, so no human/LLM judging is needed for success ([paper](https://arxiv.org/abs/2406.12045), [Sierra](https://sierra.ai/blog/benchmarking-ai-agents)) |
| Consistency | The same task repeated k times with re-phrased simulated Shoppers | pass^k (GPT-4o: <50% pass^1 overall, pass^8 < 25% in retail) | B, C | τ-bench (verified) |
| Trajectory | Which tools were called, with which arguments, in which order | Strict / unordered / subset / superset match | B, C | `agentevals` ([repo](https://github.com/langchain-ai/agentevals)); Pydantic Evals `HasMatchingSpan` ([docs](https://ai.pydantic.dev/evals/evaluators/span-based/)) |
| Reply quality (tone, dialect) | Narrow binary LLM judges, calibrated against human labels | Cohen's κ judge vs human (Shopify: 0.02 → 0.61 vs human–human 0.69) | all | [Shopify](https://shopify.engineering/building-production-ready-agentic-systems) (first-party) |
| Pre-release regression | LLM-simulated users replay real conversation goals | Pass rate per release | B, C | Shopify merchant simulator; DoorDash >200 simulated conversations in <5 min (secondary) |

## 8. How the current contract maps onto each option

Current endpoints: `/conversations/transcribe {media_url}`, `/understand {text}` → intent/urgency/needs_human/confidence, `/search {query, max_price?, size?, color?, top_k}`, `/reply {conversation_id, skus}` → `{reply_text, check}`.

| Contract piece | A. Fixed pipeline | B. Tool-calling agent | C. Hybrid |
|---|---|---|---|
| `/transcribe` | Pre-step in n8n before `/understand` | Same pre-step (audio → text before the agent) | Same |
| `/understand` | Router: n8n branches on `intent`; `needs_human` or `confidence < policies.handoff_confidence_min` → handoff | Disappears as a separate endpoint (intent becomes implicit), *or* stays as a pre-filter. Per-step intent F1 is then lost or must be read from traces. | Stays as the router and handoff gate; intent F1 is still measured |
| `/search` | Called by n8n. **Gap:** nothing in the contract extracts `max_price/size/color` from the text (`/understand` returns only intent) | Becomes an internal tool wrapping `match_variants`; the model fills the arguments | Internal tool of the constrained agent and still a public endpoint for Recall@3 eval |
| `/reply` | Writes text from the given `skus` and runs the check. **Gap:** it receives no intent or question, only `conversation_id` + `skus` (it must read `messages`) | Replaced by the agent's final typed output plus an output validator (the same check) | The agent's final step: typed reply slots and/or validator; `check` stays in the response |
| Order drafting | **Gap:** no endpoint; event `order.draft_created` exists, and `conversations.state` jsonb could hold the cart | A `draft_order` tool (needs a new endpoint/function + event) | A slot-filling route: LLM extracts size/colour/address, code writes the draft |
| Handoff to Staff | n8n sets `status=handed_off` + `conversation.handed_off` | A `handoff(reason)` tool or terminal output → same event | Same as A |
| `decisions` "one row per AI call" | 1 row per endpoint call | An agent run makes N model calls: either N rows or a rule change (one row per run with the trajectory in `output`) | Router row + 1–N agent rows |
| "Agents never call each other" rule | Holds | Holds if the tools are in-process functions, not other team endpoints | Holds |

## What I could not verify

- Architecture details of any Instagram/WhatsApp *fashion* DM bot (none published that I found).
- Measured latency (time-to-first-token, seconds per turn) for the small models above: Artificial Analysis is client-rendered; DoorDash blocked (Cloudflare 403, two attempts). DoorDash and LinkedIn facts are via SurgeX (secondary).
- OpenAI standard-tier prices for GPT-6.1 Terra / GPT-6 Luna (only the Flex rows were extracted).
- Small-model quality on Egyptian Arabic *and* Franco tool calling; Arabic token inflation for each tokenizer.

## Implications for the decision tickets

For #9 (pipeline vs agent vs hybrid) and related grilling. These are facts that constrain the choice; the choice itself is not made here.

- The golden rule holds in **all three** options only if numbers come from code: slots filled by code, a validator, or check-and-block. Choosing an agent framework does not provide this by itself.
- Per-feature evaluation (intent macro-F1, Recall@3) stays direct in A and C. In B it must be read from trajectories, and `/understand` loses its own metric unless kept as a pre-step.
- Multi-turn order drafting is not covered by the current contract in any option. The candidates are a `conversations.state` cart plus a draft-order function/endpoint plus the existing `order.draft_created` event (contract-change issue).
- The "one `decisions` row per AI call" rule needs an explicit interpretation for multi-call agent runs.
- Cost does not decide between the options at demo volume (cents per conversation). The number of sequential LLM calls and their latency might, and that has to be measured.
- Production precedent favours a small tool set (≤ ~20), a single agent, and a human fallback when checks fail. The current policy-driven handoff already matches the last point.
- None of the three frameworks is required. 17/20 production teams in the MAP study used no framework. Picking one is a team-skill/eval-tooling question (Pydantic Evals vs LangSmith/agentevals vs custom).
- Arabic dialect generation is a known weak spot (AL-QASIDA). Few-shot examples help. Generating numbers through templates also removes the riskiest tokens from generation.

## Parked (out of scope)

ASR quality for Egyptian voice notes (`/transcribe`); fine-tuning or post-training open models; WhatsApp/Instagram API limits; multi-tenant prompt isolation.

## Sources (accessed 2026-11-27)

- Pan et al., *Measuring Agents in Production*, arXiv 2512.04123, Dec 2025 — https://arxiv.org/abs/2512.04123
- SurgeX Labs, *Agents in production: lessons from Uber, LinkedIn, DoorDash, and Shopify*, Oct 2026 — https://surgexlabs.ai/resources/agents-in-production
- Shopify Engineering, *Building production-ready agentic systems: Lessons from Shopify Sidekick*, Aug 2025 — https://shopify.engineering/building-production-ready-agentic-systems
- Shopify Engineering, *Sidekick's continual learning loop*, 2026 — https://shopify.engineering/sidekicks-continual-learning-loop
- LangChain, *How Klarna's AI assistant redefined customer support*, Feb 2025 — https://www.langchain.com/blog/customers-klarna
- DoorDash Engineering 2024 / 2026 (blocked; via SurgeX) — https://careersatdoordash.com/blog/large-language-modules-based-dasher-support-automation/ , https://careersatdoordash.com/blog/doordash-simulation-evaluation-flywheel-to-develop-llm-chatbots-at-scale/
- Anthropic, *Building effective agents*, Dec 2024 — https://www.anthropic.com/engineering/building-effective-agents
- Rasa, *CALM* docs — https://rasa.com/docs/learn/concepts/calm
- Yao et al., *τ-bench*, arXiv 2406.12045 / ICLR 2025 — https://arxiv.org/abs/2406.12045 ; Sierra blog — https://sierra.ai/blog/benchmarking-ai-agents ; τ²-bench repo — https://github.com/sierra-research/tau2-bench
- Moffatt v. Air Canada, 2024 BCCRT 149 — https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do?format=pdf
- Pydantic AI docs: output — https://ai.pydantic.dev/output/ ; message history — https://ai.pydantic.dev/message-history/ ; deferred tools — https://ai.pydantic.dev/deferred-tools/ ; span-based evals — https://ai.pydantic.dev/evals/evaluators/span-based/
- OpenAI Agents SDK docs: guardrails — https://openai.github.io/openai-agents-python/guardrails/ ; handoffs — https://openai.github.io/openai-agents-python/handoffs/ ; sessions — https://openai.github.io/openai-agents-python/sessions/ ; human-in-the-loop — https://openai.github.io/openai-agents-python/human_in_the_loop/
- LangGraph docs: interrupts — https://docs.langchain.com/oss/python/langgraph/interrupts ; workflows & agents — https://docs.langchain.com/oss/python/langgraph/workflows-agents ; agentevals — https://github.com/langchain-ai/agentevals
- OpenAI API: structured outputs — https://developers.openai.com/api/docs/guides/structured-outputs ; function calling — https://developers.openai.com/api/docs/guides/function-calling ; pricing — https://developers.openai.com/api/docs/pricing
- Anthropic API: tool use — https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use ; structured outputs — https://platform.claude.com/docs/en/build-with-claude/structured-outputs ; pricing — https://platform.claude.com/docs/en/about-claude/pricing
- Gemini API: function calling — https://ai.google.dev/gemini-api/docs/function-calling ; pricing — https://ai.google.dev/gemini-api/docs/pricing
- AL-QASIDA (ACL Findings 2025) — https://aclanthology.org/2025.findings-acl.1137/ ; Nile-Chat (ArabicNLP 2025) — https://aclanthology.org/2025.arabicnlp-main.25/ ; DialectalArabicMMLU (LREC 2026) — https://aclanthology.org/2026.lrec-1.251/ ; Shawarma Chats (ArabicNLP 2025) — https://aclanthology.org/2025.arabicnlp-main.39/
