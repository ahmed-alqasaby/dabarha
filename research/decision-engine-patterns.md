# Which prediction + optimization patterns fit SME retail Recommendations?

Ticket: [#7](https://github.com/ahmed-alqasaby/dabarha/issues/7) · Map: [#1](https://github.com/ahmed-alqasaby/dabarha/issues/1) · Researched 2026-11-27

## Short answer

Every domain follows the same two-step pattern: **predict** (a demand forecast with intervals, a refusal probability, an ad-response curve), then **decide** with a small, explainable optimization or expected-cost rule. Each step has mature open-source Python tools.
- **Stock**: weekly SKU forecasts (statsforecast for sparse series, LightGBM pooled across SKUs) → newsvendor / reorder-point rules → one multi-SKU MIP (mixed-integer program) for budget + MOQ (minimum order quantity) + lead time, solved with HiGHS/OR-Tools/PuLP. This works with 1–2 years of data. The evidence is the forecast interval, the critical ratio and the binding constraint's shadow price.
- **Assortment**: sell-through, margin and cover rankings, plus attribute-based demand for new styles. Choice-model optimization (MNL) is the textbook upgrade. It needs a clean product-attribute catalogue more than it needs long history.
- **COD (Cash-on-Delivery) policy**: a calibrated refusal classifier (LightGBM + scikit-learn calibration) → pick the action with the lowest expected cost (confirm / call / deposit / reject). Of the four domains, this one needs the least data: a few hundred refusals, which an SME reaches in weeks.
- **Ad budget / attribution**: MMM (marketing mix modelling: Meridian, PyMC-Marketing, Robyn) needs **≥2 years of weekly data** and enough spend variation. Most SME Merchants fall below that bar, so MMM fits the later platform and only with a few pooled channels and experiment-based priors. Geo tests (GeoLift) need ≥20 geo units, and Egypt has 27 governorates.
- **Software**: forecasts and optimizers run as scheduled batch jobs. COD scoring and what-if re-solves run on demand. Every output is one Recommendation record that carries its evidence and model version. Each model is backtested on rolling time splits before it is promoted.

---

## Glossary (plain words)

| Term | Meaning |
|---|---|
| Newsvendor | One-shot order decision under uncertain demand: order up to the demand quantile = *critical ratio* Cu/(Cu+Co) (Cu = profit lost per unit short, Co = loss per unit left over). |
| (s,S) / (R,Q) | Reorder rules: when stock falls to *s* (or *R*), order up to *S* (or a fixed *Q*). The reorder point covers demand during lead time plus safety stock. |
| LP / MIP | Linear program / mixed-integer program: maximise an objective under linear constraints. MIP adds yes/no and whole-number variables (needed for MOQ). |
| Binding constraint / shadow price | A constraint the optimal plan hits exactly (e.g. the whole budget is spent). Its shadow price is the gain from one more unit of it (e.g. +EGP per extra EGP of budget). |
| Size curve | Share of a style's demand per size (S/M/L/XL), used to split a buy across sizes. |
| MNL | Multinomial logit choice model: the probability a Shopper picks product j from the shown set. It is the standard model for assortment optimization. |
| MMM | Marketing mix model: regression of weekly sales on media spend with carry-over (adstock) and diminishing returns (saturation). |
| Incrementality / lift test | An experiment (holdout users or geographies) that measures the sales caused by ads. |
| Calibration (classifier) | Making a predicted 0.3 mean "30% of such orders are refused", so expected-cost maths is valid. |
| Backtest / rolling-origin CV | Re-run the model as of past dates, forecast the next window, compare with what happened. Repeat for several cut-off dates. |
| RTO | Return-to-origin: a COD parcel the Shopper refuses, which returns to the Merchant. |

---

## 1. Inventory replenishment

### Methods

| Pattern | When it fits | Inputs | Output / evidence |
|---|---|---|---|
| **Newsvendor** | One-shot buy for a season or drop (Eid collection, Black Friday) with no reorder in season | Forecast distribution (quantiles), unit cost, price, markdown/salvage value | Order qty = forecast quantile at critical ratio; expected profit and expected leftover |
| **Base-stock / (s,S) / (R,Q)** | Basics that are re-ordered repeatedly from a supplier | Lead time (mean, variance), demand per period, holding cost, order cost, target service level | Reorder point, order-up-to level, safety stock |
| **Multi-SKU budget/MOQ MIP** | The Owner has one cash budget, suppliers impose MOQ per SKU or per supplier, and lead times differ | Per-SKU expected-profit curve (piecewise linear from forecast quantiles), unit cost, budget, MOQ, capacity, lead time | Qty per SKU; which constraint binds (budget, MOQ, storage); shadow price of the budget |
| **Size-curve allocation** | Fashion: one style bought across sizes | Historical sales by size within a category, corrected for stock-out days | Units per size; Zara's MIP adds the "key size out = article removed from display" rule |

- The newsvendor and base-stock/(R,Q) models are standard teaching material (Columbia IEOR 4000 notes; MIT 15.772 lecture 14 covers EOQ, newsvendor, base stock and (R,Q)). **Verified** (lecture notes read in search results).
- **Zara (Caro & Gallien, *Operations Research* 2010)**: a stochastic per-store sales model by size, embedded as a piecewise-linear MIP, decides weekly shipments. In a controlled pilot sales rose **3–4% (~$275M in 2007)**, and Zara rolled it out to all products. **Verified** (abstract read). This is the reference design for "forecast → piecewise-linear MIP → allocation" in fashion.
- **Rue La La (Ferreira, Lee, Simchi-Levi, *MSOM* 2016)**: demand for *new* fashion products with no sales history was forecast with regression trees on attributes of similar past products, then fed into price optimization. **Secondary** (abstract/listing only; full text not read). This is the pattern for styles that have never sold.

### Forecasting layer

- **M5 competition (Walmart, 42k series)**: the 1st-place Accuracy entry used LightGBM, and so did the 1st-place Uncertainty (quantile) entry. Organizers note tree models handle zeros and outliers and allow custom losses (Tweedie). They also found simple exponential smoothing *still competitive at product level*. **Verified** ([M5 special-issue intro, PMC9232271](https://pmc.ncbi.nlm.nih.gov/articles/PMC9232271/); [IJF results paper](https://doi.org/10.1016/j.ijforecast.2021.11.013)).
- **statsforecast 2.1.1** (Nixtla, Apache-2.0, Jul 2026): AutoETS/AutoARIMA/MSTL with native probabilistic intervals. Intermittent models (CrostonOptimized, CrostonSBA, ADIDA, IMAPA, TSB) give point forecasts only in the README capability table. Intervals for them come from conformal prediction (`prediction_intervals=` argument). Cross-validation (rolling backtest) is built in. **Verified** ([README](https://github.com/Nixtla/statsforecast), [Models API](https://nixtlaverse.nixtla.io/statsforecast/src/core/models.html), [Conformal tutorial](https://nixtlaverse.nixtla.io/statsforecast/docs/tutorials/ConformalPrediction)).
- **mlforecast 1.1.0** runs LightGBM as a pooled ("global") model across many SKUs with lag and calendar features. hierarchicalforecast 1.5.3 reconciles SKU → style → category totals. **Verified** (PyPI / GitHub metadata).
- **stockpyl 1.0.2** (Snyder): EOQ, newsvendor, (s,S), Wagner-Whitin and multi-echelon solvers, e.g. `newsvendor_normal(holding_cost, stockout_cost, demand_mean, demand_sd)`. **Verified** ([README](https://github.com/LarrySnyder/stockpyl)).

### Data and minimum history (SME, 30–300 orders/day)

| Need | Why | Minimum (practical) |
|---|---|---|
| Daily sales per SKU-size (orders with `outcome=delivered` net of refusals) | Demand signal | Weekly buckets. ≥1 year covers one Ramadan/Eid/Black Friday cycle. 2 years are needed to *estimate* yearly seasonality per series. With less, use pooled LightGBM + event flags. **[INFERENCE]** |
| Stock-on-hand history (or stock-out days) | Sales during stock-outs understate demand (censoring) | From day 1 of Daberha. Without it, stock-out weeks must be dropped or treated as censored. **[INFERENCE]** |
| Unit cost, price, markdown value | Critical ratio, profit curve | Current values suffice |
| Supplier lead time, MOQ, Owner budget | Constraints | Current values; lead-time variance from ≥5–10 past POs **[INFERENCE]** |
| Event calendar (Ramadan, Eid al-Fitr/Adha, Black Friday "White Friday", payday) | Seasonality regressors | Static table. Ramadan moves ~11 days earlier each Gregorian year (lunar calendar), so 52-week seasonality alone will misplace it **[INFERENCE]** |

Fashion-specific: most styles live one season, so per-SKU history is short. In the cited fashion work the forecast unit is the *style/category* (pooled) or *attributes of similar items*, not the individual SKU's own past (Ferreira et al.; Caro & Gallien).

### Solvers

| Tool | Version (PyPI, Nov 2026) | License | Notes |
|---|---|---|---|
| HiGHS / `highspy` | 1.16.0 (2026-11-11) | MIT | LP + MIP. Fastest open-source MIP in common use; SciPy's `linprog`/`milp` use HiGHS |
| OR-Tools | 9.15 (2026-01) | Apache-2.0 | MPSolver wrapper (calls HiGHS/SCIP/CBC), CP-SAT for integer/scheduling |
| PuLP | 4.3.1 (2026-11-19) | BSD-like | Simplest modelling syntax; ships CBC, can call HiGHS |
| Pyomo | 6.11.0 (2026-11-19) | BSD | Heavier; good for nonlinear / stochastic programs |

(Versions/licenses: **Verified** via PyPI JSON and GitHub API, 2026-11-27. The SciPy/HiGHS link is **Unverified** here: known from SciPy docs, not re-read.)

---

## 2. Assortment (what to sell / drop)

| Level | Method | Data | Min history | Tools |
|---|---|---|---|---|
| Heuristic ranking (SME baseline) | Sell-through %, gross margin, GMROI, weeks of cover, refusal rate per SKU; flag drop/reorder candidates | Sales, stock, cost, COD outcomes per SKU | One season per SKU | pandas/SQL |
| Attribute demand model | Treat a SKU as attribute levels (colour, fabric, cut, price band). Estimate demand per attribute and substitution, then predict demand for SKUs *not yet carried* | Product attribute catalogue + sales history | Several seasons of attributed SKUs | LightGBM / GLM; custom |
| Choice-model optimization | MNL (or mixed logit) choice model → choose the subset maximizing expected revenue, with shelf/capacity constraints | Purchase + "what was available" per session | Large; needs availability logging | Custom + MIP (HiGHS/OR-Tools) |

- **Fisher & Vaidyanathan (*Management Science* 2014)**: choose K of N SKUs from attribute-level demand + substitution estimated by maximum likelihood. Implemented recommendations raised sales **5.8% (tires) and 3.6% (auto chemicals)**. New-SKU share forecasts had MAPE 16–29%. **Verified** ([working paper abstract](https://faculty.wharton.upenn.edu/wp-content/uploads/2012/07/Demand-estimation---assortment-optimization.pdf)).
- **Talluri & van Ryzin (*Management Science* 2004)**: the foundational result for choice-based assortment under MNL. **Secondary** (bibliographic record only). Survey: [Kök, Fisher & Vaidyanathan, "Assortment Planning: Review of Literature and Industry Practice"](https://mysite.ku.edu.tr/gkok/wp-content/uploads/sites/31/2023/07/AP_chapter_2014.pdf).
- For an Instagram/WhatsApp Merchant there is no "shelf". The binding constraints are **cash for stock** and **catalogue/content slots** (posts, stories, ad creatives). **[INFERENCE]** So the assortment decision folds into the multi-SKU buy MIP (§1) as a yes/no "carry" variable per style.

---

## 3. Ad-budget allocation and campaign attribution

### MMM tools

| Tool | Status (Nov 2026) | Language | Data guidance (from its docs) | Calibration with experiments | Budget optimizer |
|---|---|---|---|---|---|
| **Google Meridian** | `google-meridian` 2.2.2, 2026-11-25, Apache-2.0 | Python 3.11–3.13, TensorFlow Probability NUTS sampler; *recommends ≥1 GPU* | National model: 2 years weekly (104 points) with 12 channels is "too low". Example: 3 channels, 3 years → ~15 points/parameter is "directional". A geo model is preferred if geo data exist. **Campaign-level not recommended** (use MTA for that) | ROI priors from experiments via `CalibrationBuilder`; GeoX integration | Yes |
| **PyMC-Marketing** | 1.5.0, 2026-11-18, Apache-2.0 | Python ≥3.12, PyMC | Bayesian; priors regularise small data | `add_lift_test_measurements()` constrains the saturation curve with lift tests | `BudgetOptimizer` / `BudgetOptimizerWrapper`: per-channel bounds, spend over time |
| **Meta Robyn** | R package v3.12.0 (Dec 2024 release; repo active Nov 2026); Python API is *beta* (plumber wrapper needing R); `robynpy` 0.3.6 (Apr 2025) | R (+ Nevergrad) | "**Minimum of two years of historical weekly data**". Needs spend *variation* and volume per channel | Calibration with lift results | Yes (allocator) |

Sources: [Meridian "amount of data needed"](https://developers.google.com/meridian/docs/pre-modeling/amount-data-needed) (**Verified**), [Meridian README](https://github.com/google/meridian) (**Verified**), [Meridian ROI priors & calibration](https://developers.google.com/meridian/docs/advanced-modeling/roi-priors-and-calibration) (**Verified**), [PyMC-Marketing budget_optimizer](https://www.pymc-marketing.io/en/stable/api/generated/pymc_marketing.mmm.budget_optimizer.html) (**Verified**), [PyMC-Marketing lift-test calibration](https://www.pymc-marketing.io/en/stable/notebooks/mmm/mmm_lift_test.html) (**Verified** via search snippet), [Robyn Analyst's Guide](https://facebookexperimental.github.io/Robyn/docs/analysts-guide-to-MMM/) (**First-party**), [Robyn README](https://github.com/facebookexperimental/Robyn) (**Verified**).

### Incrementality (experiments)

- **GeoLift** (Meta, R, synthetic control) best practices: daily data preferred; ≥4–5× the test duration of stable pre-period; **at minimum 25 pre-treatment periods of 20+ geo units**; ~52 weeks of history advised; tests ≥15 days (daily) or 4–6 weeks (weekly). **Verified** ([BestPractices.md in GeoLift-Legacy repo](https://github.com/facebookincubator/GeoLift-Legacy/blob/main/website/docs/Best%20Practices/BestPractices.md); the current `facebookincubator/GeoLift` repo returned 404 via the API on 2026-11-27, and the Legacy repo's description points to it).
- Egypt has **27 governorates** (**Secondary**, Wikipedia). The scaffold's `orders.governorate` gives a geo unit. Since 27 ≥ 20, GeoLift is feasible in principle. But if a Merchant's orders cluster in Cairo/Giza/Alexandria, most governorates will be too sparse to match. **[INFERENCE]**
- Meridian's calibration guide calls incrementality experiments "perhaps the strongest basis" for ROI priors, and warns about estimand mismatch (MMM counterfactual = zero spend). **Verified**.

### Data and minimum history

| Need | Minimum | Implication for SMEs |
|---|---|---|
| Weekly KPI (delivered COD revenue, not placed orders) + weekly spend/impressions per channel | **≥104 weeks** (Robyn). Meridian: roughly ≥10–15 points per parameter as a directional guide | A Merchant with 1–2 years and 1–3 channels (Instagram/Facebook ads, maybe TikTok, influencers) sits at the bottom edge. Only a heavily pooled, prior-driven model is possible. **[INFERENCE]** |
| Spend *variation* over time | Explicit in both Robyn and Meridian docs | Always-on flat budgets cannot be read by an MMM, however long the history |
| Controls: promotions, price, holidays, Ramadan | Same window | Event table shared with forecasting |
| Lift tests | ≥20 geos × ≥25 pre-periods (GeoLift) or platform lift tools | Run once per quarter per channel to anchor priors **[INFERENCE]** |

Campaign-level attribution (which ad/creative produced which DM and order) is outside MMM by Meridian's own guidance. It comes from platform attribution or click-to-message referral data. That is the scope of the Meta Ads ticket, not repeated here.

---

## 4. COD order policy (confirm / call / deposit / reject)

### Method: predict → expected-cost decision

1. **Predict** p = P(refused | facts known at order time). Typical features: Shopper's past outcomes, order value, governorate/area, item count, sizes in the order, hour/day, conversation signals (reply latency, voice note vs text, address completeness), first-time vs repeat. Model: LightGBM or logistic regression, then **calibrate** (Platt/isotonic, time-ordered split).
2. **Decide** by expected cost per action a, given p (all inputs are Merchant-specific EGP values):
   - E[cost | confirm] = p · (shipping out + return + handling + stock locked) − (1−p) · margin
   - E[cost | call] = call cost + p_call · (refusal costs) − (1−p_call) · margin, where p_call is the refusal rate after a Staff call
   - E[cost | deposit] = conversion loss from asking for a deposit (an unknown share of Shoppers who walk away) + lower refusal
   - E[cost | reject] = margin forgone (+ goodwill)
   - Choose the argmin. With only two actions this reduces to a single probability threshold set by the cost ratio.
3. The *effects* of "call" and "deposit" (p_call, deposit drop-off) are **not** learnable from passive data. They need small randomized trials. **[INFERENCE]**, consistent with Razorpay below.

Evidence:
- **Elkan (IJCAI 2001)**: train the classifier normally, then make decisions explicitly from probability estimates and the cost matrix; the optimal threshold follows from the costs. **Verified** ([PDF](https://cseweb.ucsd.edu/~elkan/rescale.pdf)). scikit-learn 1.9 provides calibration and cost-based threshold tuning ([example](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cost_sensitive_learning.html)). **Verified** (page exists; API not re-read).
- **Razorpay RTO model (engineering blog, Oct 2026)**: **First-party**, but the closest production analogue ([post](https://engineering.razorpay.com/inside-razorpays-rto-model-the-engineering-behind-its-ml-lifecycle-999fe75e66ec)):
  - the *score* and the *policy* are versioned separately, so a threshold change needs no retraining;
  - features are rebuilt point-in-time to avoid leakage;
  - labels exist only for orders that went ahead as COD. Hiding COD removes the label, so later refusal rates are biased by the policy itself (selection bias), and an A/B experiment is needed to learn the effect of a policy;
  - each decision record stores model + policy version, score, action, feature as-of times and fallback reason;
  - deployment goes through shadow → canary → rollback target.
- Flipkart RTO detection with social re-identification (WWW'23 companion): RTO prediction is an established e-commerce ML task. **Secondary** ([ACM](https://dl.acm.org/doi/fullHtml/10.1145/3543873.3587620)).

### Minimum history

- The sample size for a binary prediction model is driven by the **number of events** (refusals), not the number of orders. Riley et al. (*BMJ* 2020) give a formal calculation ([doi:10.1136/bmj.m441](https://doi.org/10.1136/bmj.m441)). **Verified** (title/authors via Crossref; formula not reproduced here).
- At 30–300 orders/day and an *assumed* 10–30% refusal rate (**Unverified** for Egyptian fashion; measure per Merchant), that is ~3–90 refusals/day. A few hundred events, enough for a ~10–20-feature model, accrue in **days to a few weeks**. **[INFERENCE]**
- A Merchant's historical order export with outcomes can warm-start the model. The scaffold already has `orders.outcome` (`delivered|refused`) and `cod_risk_score`.

---

## 5. How a Recommendation carries its evidence

The fields below recur across the cited systems: Zara's MIP inputs/outputs, Razorpay's decision record, the shadow prices that LP solvers return, and Meridian/PyMC posterior intervals. **[INFERENCE]**: a synthesis, not a standard.

| Evidence element | Stock buy | Assortment | Ad budget | COD policy |
|---|---|---|---|---|
| **Inputs (as-of snapshot)** | stock on hand, open POs, cost, price, lead time, MOQ, budget | SKU sales, margin, sell-through, attributes | weekly spend & delivered revenue per channel, event flags | order + Shopper features at decision time |
| **Prediction with interval** | demand P10/P50/P90 over lead time + review period | demand for carried / candidate style | response curve + ROI credible interval per channel | calibrated p(refuse) (+ calibration bin's observed rate) |
| **Decision rule / optimizer** | critical ratio Cu/(Cu+Co); MIP | ranking thresholds / MIP carry variable | budget optimizer over posterior | expected-cost argmin |
| **Binding constraint** | budget fully used (shadow price EGP/EGP), MOQ forcing a larger buy, lead time | cash / content slots | total budget, per-channel bounds | Staff call capacity per day |
| **Expected gain vs counterfactual** | expected profit vs "reorder last season's qty" or "do nothing"; stock-out probability both ways | expected margin with vs without SKU | expected incremental delivered revenue vs current split | expected EGP saved vs "confirm all" |
| **Provenance** | model name + version, data snapshot id, backtest error (e.g. WAPE, interval coverage), solver status/gap | same | MMM version, prior source (which lift test), R-hat/diagnostics | model + policy version, threshold, fallback reason |

Notes:
- LP duals give shadow prices directly. For a MIP, the usual practice is to re-solve with the constraint relaxed (e.g. budget + 10%) and report the gain difference. **[INFERENCE]**
- The counterfactual must be one the Owner recognises ("what you'd do anyway"), not "no stock". **[INFERENCE]**

---

## 6. How such engines are structured in software

| Concern | Common pattern | Evidence |
|---|---|---|
| **Cadence** | Batch: nightly/weekly forecast → optimize → write Recommendations. On demand: COD score per order (seconds); re-solve when the Owner edits budget/constraints (what-if). Historical features are precomputed; online scoring only reads them | Razorpay: "historical joins and aggregates belong outside this request path" (**First-party**). Zara runs weekly allocation (**Verified**) |
| **Scheduler** | Cron-style job in the DB or orchestrator calling the Python service | Supabase Cron = `pg_cron` ([docs](https://supabase.com/docs/guides/cron)) **Verified** |
| **Common record** | One Recommendation row: kind, Merchant, status (proposed/approved/rejected/expired), payload, evidence (§5), model/policy versions, created_at, decided_by; outcomes joined later | Razorpay decision record fields (**First-party**). Scaffold `decisions` table already logs one row per Inference with `model`, `confidence`, `approved_by` |
| **Model registry / versioning** | Immutable model versions plus a mutable alias ("champion"/"challenger"), tied to a data snapshot and evaluation results | MLflow 3.18 registry: versions, aliases, `models:/<name>@<alias>` URIs ([docs](https://mlflow.org/docs/latest/ml/model-registry)) **Verified** (search snippet). Scaffold `forecasts` PK already includes `model` |
| **Backtesting** | Forecasts: rolling-origin CV (statsforecast/mlforecast `cross_validation`), metrics WAPE/MASE + interval coverage. Policies: replay inventory simulation over past weeks (stockpyl or custom). Classifiers: train-earlier / test-later split, calibration curve, cost at the chosen threshold | statsforecast README (**Verified**). Razorpay time-ordered holdout + calibration split (**First-party**) |
| **Rollout safety** | Shadow → canary → full; keep the previous model+policy pair for rollback | Razorpay (**First-party**) |

---

## What I could not verify

- Typical **COD refusal rates** for Egyptian fashion Merchants: no primary source found; the 10–30% band above is an assumption.
- Whether any Egyptian SME has run MMM or GeoLift; whether Meta's own Conversion Lift tool is open to small Egyptian ad accounts (parked to the Meta Ads ticket).
- Current home of the maintained GeoLift repo (the API 404'd; Legacy repo read instead).
- Rue La La and Talluri–van Ryzin details beyond abstracts/metadata.
- Exact per-SKU history needed for seasonal models with lunar-calendar events. There is no published rule; it must be measured by backtest on a real Merchant's data.

## What would change these findings

- A Merchant with **≥2 years of weekly ad spend with real variation across ≥2 channels** → MMM becomes viable for that Merchant earlier.
- No stock-on-hand history → replenishment forecasts are biased low (censored demand) until Daberha logs stock.
- Refusal rate far below ~5% → too few events per Merchant. A model pooled across Merchants (multi-tenant) becomes the only way to train COD risk.
- Suppliers with no MOQ and short lead times → the multi-SKU MIP reduces to per-SKU newsvendor/base-stock rules.

## Implications for the decision tickets

Facts and trade-offs only, no decision taken here.

1. **Demo scope (24 Dec 2026)**: the patterns with the lowest data bar and the most visible evidence are COD expected-cost and stock replenishment (forecast interval + newsvendor/MIP + binding constraint). MMM's documented minimum (≥2 years weekly, spend variation) is generally not met by a single SME. An ad-budget Recommendation in the demo would rest on platform-reported numbers or simulated data, not a fitted MMM.
2. **Data capture starts now**: three demo choices decide what can be learned later — daily stock-on-hand logging (censoring), COD outcome labels with the policy version that acted (selection bias), and weekly spend per channel (MMM). The scaffold already has `orders.outcome`, `cod_risk_score`, and `forecasts.model`. It has no stock-snapshot history, no policy version, and no ad-spend table.
3. **Recommendation record**: the scaffold logs *Inferences* (`decisions` table) but has no *Recommendation* entity with evidence, status and Owner approval. §5 lists the fields the evidence needs.
4. **Python stack fit**: every tool cited except Robyn and GeoLift (R) is a pip-installable Python package that runs inside the planned FastAPI service or a batch worker. Meridian recommends a GPU; PyMC-Marketing runs on CPU. This affects hosting cost if MMM is in the vision scope.
5. **Multi-tenant vision**: COD risk and new-style demand both benefit from pooling across Merchants (more events, more similar items). That raises a tenant data-sharing question for the platform decision.
6. **Scheduling**: batch Recommendations fit a cron trigger (Supabase Cron/pg_cron or n8n schedule) calling the Python service. COD scoring is per-order and on the request path. The orchestration ticket owns which component triggers which.

## Next action (smallest test for the biggest gap)

Get one real Merchant's order export (≥6 months, with delivered/refused outcomes and SKU/size lines) and run, in a notebook:
- a calibrated refusal model with a time-split holdout;
- a statsforecast/mlforecast rolling backtest of weekly style-level demand.

This measures the refusal rate and forecast error that every threshold above depends on.

## Sources (accessed 2026-11-27)

- Google Meridian — Amount of data needed: https://developers.google.com/meridian/docs/pre-modeling/amount-data-needed
- Google Meridian — ROI priors and calibration: https://developers.google.com/meridian/docs/advanced-modeling/roi-priors-and-calibration
- Google Meridian README: https://github.com/google/meridian · PyPI `google-meridian` 2.2.2 (2026-11-25)
- PyMC-Marketing budget_optimizer API: https://www.pymc-marketing.io/en/stable/api/generated/pymc_marketing.mmm.budget_optimizer.html · Lift-test calibration: https://www.pymc-marketing.io/en/stable/notebooks/mmm/mmm_lift_test.html · PyPI 1.5.0 (2026-11-18)
- Robyn — An Analyst's Guide to MMM: https://facebookexperimental.github.io/Robyn/docs/analysts-guide-to-MMM/ · README: https://github.com/facebookexperimental/Robyn
- GeoLift Best Practices: https://github.com/facebookincubator/GeoLift-Legacy/blob/main/website/docs/Best%20Practices/BestPractices.md
- statsforecast README & models: https://github.com/Nixtla/statsforecast · https://nixtlaverse.nixtla.io/statsforecast/src/core/models.html · Conformal: https://nixtlaverse.nixtla.io/statsforecast/docs/tutorials/ConformalPrediction
- M5 special issue intro (Makridakis et al., IJF 2022): https://pmc.ncbi.nlm.nih.gov/articles/PMC9232271/ · Results paper: https://doi.org/10.1016/j.ijforecast.2021.11.013
- Caro & Gallien, Inventory Management of a Fast-Fashion Retail Network, Operations Research 58(2) 2010: https://web.mit.edu/people/jgallien/ZaraOR2010.pdf
- Ferreira, Lee, Simchi-Levi, Analytics for an Online Retailer, MSOM 18(1) 2016: https://doi.org/10.1287/msom.2015.0561
- Fisher & Vaidyanathan, demand estimation for retail assortment optimization (Management Science 2014): https://faculty.wharton.upenn.edu/wp-content/uploads/2012/07/Demand-estimation---assortment-optimization.pdf
- Talluri & van Ryzin, Management Science 50(1) 2004: https://doi.org/10.1287/mnsc.1030.0147
- Kök, Fisher, Vaidyanathan, Assortment Planning review: https://mysite.ku.edu.tr/gkok/wp-content/uploads/sites/31/2023/07/AP_chapter_2014.pdf
- Newsvendor notes (Columbia IEOR 4000): http://www.columbia.edu/~gmg2/4000/pdf/lect_07.pdf · MIT 15.772 Lecture 14: https://ocw.mit.edu/courses/15-772j-d-lab-supply-chains-fall-2014/
- stockpyl: https://github.com/LarrySnyder/stockpyl
- Elkan, The Foundations of Cost-Sensitive Learning (IJCAI 2001): https://cseweb.ucsd.edu/~elkan/rescale.pdf
- scikit-learn cost-sensitive threshold tuning: https://scikit-learn.org/stable/auto_examples/model_selection/plot_cost_sensitive_learning.html
- Riley et al., sample size for clinical prediction models, BMJ 2020: https://doi.org/10.1136/bmj.m441
- Razorpay, Inside Razorpay's RTO Model (2026-10-13): https://engineering.razorpay.com/inside-razorpays-rto-model-the-engineering-behind-its-ml-lifecycle-999fe75e66ec
- Jangra et al., Social Re-Identification Assisted RTO Detection (Flipkart, WWW'23 companion): https://dl.acm.org/doi/fullHtml/10.1145/3543873.3587620
- MLflow Model Registry: https://mlflow.org/docs/latest/ml/model-registry
- Supabase Cron: https://supabase.com/docs/guides/cron
- Package versions: PyPI JSON API and GitHub API, queried 2026-11-27 (highspy 1.16.0, ortools 9.15, PuLP 4.3.1, pyomo 6.11.0, lightgbm 4.7.0, statsforecast 2.1.1, mlforecast 1.1.0, mlflow 3.18.0, robynpy 0.3.6)
- Governorates of Egypt (27): https://en.wikipedia.org/wiki/Governorates_of_Egypt (Secondary)
