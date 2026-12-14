# M8 · Capstone: end-to-end design (paper-based for now)

> **Module question:** Do the parts compose into one design that fits an alert budget?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** none of its own. All four, by reference to the owning modules: DuckDB (M1, M2), scikit-learn (M2, M3, M4, M6, M7), PyTorch and Qdrant (M5).
> **Domain spine:** the primary spine, LANL `[real]`, as a design only; dataset facts are M1's [kent2015lanl]. The CERT family `[simulated]` is not used. M8 owns composition only and makes no claim and adds no source. **Numbers** are of three kinds: copied from a module (which cites or marks its own source), a `Hand-computed illustration (not measured)` with the arithmetic shown and re-run in Python, or `ASSUMED:` and listed in Unsupported. Nothing is measured; nothing is read off LANL.

## Contents

1. [Opening scene: the sum of working parts](#opening-scene-the-sum-of-working-parts)
2. [The thought chain](#the-thought-chain)
3. [What order do the design decisions go in?](#what-order-do-the-design-decisions-go-in)
4. [What did the whole course trade away?](#what-did-the-whole-course-trade-away)
5. [Which failure does each module close, and which does it leave open?](#which-failure-does-each-module-close-and-which-does-it-leave-open)
6. [Does the whole pipeline fit the alert budget?](#does-the-whole-pipeline-fit-the-alert-budget)
7. [Worked example: the spine design on one page](#worked-example-the-spine-design-on-one-page)
8. [Design exercise](#design-exercise)
9. [Where the literature disagrees](#where-the-literature-disagrees)
10. [Sources](#sources)

> **Terms, notation and pointers** (defined in the owning modules; no claim here). **Failure codes:** F1 identity fragmentation, F2 time leakage, F3 integration skew (M1); F4 contaminated baseline, F5 cold start, F6 seasonality misread (M2); F7 score read as verdict (M3); F8 wrong comparison population (M4); F9 representation shortcut (M5); F10 label bias, F11 metric mismatch, F12 opaque alert (M6); F13 drift, F14 budget blow-out, F15 adaptive evasion (M7). **Modules:** M1 data and entities, M2 baselines, M3 detectors and fusion, M4 peer groups, M5 representations and retrieval, M6 supervised triage, M7 evaluation, budget and drift. **Notation (M7's, the budget owner):** `W` windows scored per day, pooled over entity classes; `q` the flagged fraction; `N_raw` windows past the calibrated cut before truncation; `N` alerts the team reads, `N = k`; `t` analyst minutes per alert; `C = N x t`; `B` analyst minutes per day; `k = floor(B / t)`. M8 uses no other symbol. The letters `L`, `r` and `m` carry different meanings in M3, M5 and M7, and M8 avoids them. The **composition failure** (stage by stage correct, whole not) is not an F-code; the taxonomy is not extended here.

---

## Opening scene: the sum of working parts

*An illustrative scene: every number in it is invented.*

The review was held stage by stage, and every stage passed. The identity map merged what it should and kept the shared accounts apart. The baselines were robust and seasonal. The detector pair had a fitted window and a tie-break rule. The peer groups cleared their minimum size, the retrieval box returned sensible neighbours, and the triage model beat the old queue on a time split. Each owner held up a page with one daily alert figure on it, and each figure was under the staffing number.

Nobody added the pages. The baseline stage said 130 a day, the detector stage 50, the peer stage 25. The triage model re-ranked a list that nobody had sized, and the retrieval service asked for analyst hours that were written down nowhere. Two analysts were each given a queue that, read in full, was several times their day, plus a search box they were told to use on every flagged account.

By the second week the queue was read from the top and abandoned at the fold, the search box unused, and the review minutes said the pipeline "worked". The postmortem found no wrong model. It found eight right ones whose costs had never been put in one column.

> **Failure mode (the module in one line):** treating a pipeline whose stages each pass their own test as a design that fits the budget (composition failure; no F-code), not "a stage was wrong".

---

## The thought chain

**Root thought.** M1 to M7 each end by handing on a number or a decision, and M7 owns the one number that bounds them all: how many alerts a team can read. What none of them can show is the parts side by side: in what order the decisions are taken, what each one cost, which failures are closed and which only named, and whether the stage costs sum to something that fits `k`.

**The tree.**
- We have eight decisions in eight modules and need their order and hand-offs (section 3, beat: one entity-window travelling from the identity map to the triage card).
- Each module booked its costs separately; we need them in one table, collected and not derived (section 4, beat: the same "sensitivity for a readable list" cost booked four times).
- Each module owns a failure; we need to see which are closed by a control and what is left over (section 5, beat: a zero failed-logon count, a Sunday alert, a rank-700 compromise).
- Each module stated its own daily cost; we need the sum against `k` (section 6, beat: three stage figures that are each under `k` and together are not).
- Then the spine on one page and the exercise that asks the learner to write it (sections 7 and 8).

---

## What order do the design decisions go in?

*Plain question: if I must design the whole thing on a blank page, which decision comes first, and what does each one hand to the next?*

Each decision needs the output of the one before it. A wrong identity map spoils every baseline; a wrong baseline spoils every detector score; a wrong list length makes every stage's alert count meaningless.

```mermaid
flowchart LR
  T[1 threat to signal] --> S[2 schema and entities] --> F[3 features and baselines] --> D[4 detectors and fusion]
  D --> P[5 peer groups] --> R[6 representation and retrieval] --> M[7 triage model] --> E[8 evaluation, budget, drift]
  E -.->|k and monitors| D
```

Each stage is stated as: the decision it forces, what it hands on, and the sentence in the owning module where it is taken (quoted, located by module and section title).

### 1. Threat to signal (M1)
- **Forces:** which threats the design watches and which integration carries each signal. **Hands on:** the set of integrations the schema must carry.
- **Decided in** M1, "What does an attacker look like in the data?": "almost every signal is a sequence or a ratio over a baseline".

### 2. Schema and entities (M1)
- **Forces:** one normalised event shape, an identity map from identifiers to entities, and the cut rule. **Hands on:** entity-windows built as of a cut, and `W` counted after resolution.
- **Decided in** M1, "What is an event, and what is an entity?": "events carry identifiers, not entities"; and in "When did it happen, and what could we have known then?": "features use `ingest_time`; the identity lookup compares `valid_from` with `event_time` and `known_from` with `cut`".

### 3. Features and baselines (M2)
- **Forces:** feature families, window `L` and gap, robust statistic, partition (entity or entity and weekday), cold-start policy. **Hands on:** a per-entity robust z-score and the policy for entities with no history.
- **Decided in** M2, "What does a z threshold cost in alerts per day?": "stop reading `c` off a normal table and set the cut from the budget".

### 4. Detector set and fusion (M3)
- **Forces:** which detectors by data shape and failure axis, the fit and calibration windows, a threshold rule and a fusion rule. **Hands on:** one percentile-normalised fused list, truncated at `k`.
- **Decided in** M3, "How do scores from several detectors combine?": "the final queue should be the top `k` of the fused score, not a union of three thresholds".

### 5. Peer groups (M4)
- **Forces:** who counts as a peer per entity type, the mixed-type distance, the algorithm, the minimum group size `n_min` with a fall-back, and the refit cadence. **Hands on:** a group id and baseline per entity, and a group-normalised distance usable as another score.
- **Decided in** M4, "How big must a peer group be?": "A small group inflates the flag rate".

### 6. Representation and retrieval (M5)
- **Forces:** what is embedded, the index schema and payload filters, exact or approximate search, and how stale vectors are replaced. **Hands on:** no alerts; an analyst-pulled search whose cost is minutes per investigation.
- **Decided in** M5, "Finding similar entities: what does an investigation cost?": "with latency excluded, `L`, not the number of vectors, sets the cost".

### 7. Triage model (M6)
- **Forces:** which labels are trusted, where the train and test boundary sits in time and by entity, which metric gates release, and the calibration check. **Hands on:** a re-ranking of the alerted list with a calibrated probability and an alert card.
- **Decided in** M6, "Where do labels come from, and what does each one leave out?": "it re-ranks the alerted list, cannot detect what the first stage never flagged".

### 8. Evaluation, budget and drift (M7)
- **Forces:** `k` from staffing, the replay plan, the monitors, the margin, and the retrain-or-hold rule. **Hands on:** the operating rule, and `k` back to stages 3 and 4.
- **Decided in** M7, "How many alerts can the team read, and what does that make k?": "choose `k`, then calibrate the cut so that expected `N_raw` is about `k`".

> **Interview probe (Defend):** Walk me through how you would design a User and Entity Behavior Analytics pipeline from scratch. *Follow-up:* which stage, if wrong, makes every later number wrong, and what does the course say it hands on (use stages 2 and 8)?

> **Interview probe (Defend):** Where in your pipeline do labels first appear, and what population is that model valid for? *Follow-up:* the first six stages train on no labels; which two yardsticks does the course give you for them (M7's replay and red-team file)?

> **Spine:** one entity-window of the spine travels the whole path: an authentication identifier, resolved to an entity as of the cut, scored against its own baseline and its group, ranked in the fused list, re-ranked by the triage model and shown on a card. The decision this changes is the order of work, not a new method.

---

## What did the whole course trade away?

*Plain question: every module said "this decision costs X; accepted because Y"; what do all of those look like in one place?*

The ledger is **collected, not derived**. Each row is the module's own `Tradeoff (the ledger entry)` block, shortened in wording only and with the module's own labels (such as "own reasoning") kept. Every payload section of M1 to M7 has such a block, so there are no gaps and none was filled: 62 rows (M1 9, M2 8, M3 14, M4 7, M5 8, M6 7, M7 9). M3's last row is the entry of its worked example; the decision records in other modules' worked examples are not ledger blocks and are not collected.

| # | Module and decision | Costs | Accepted because |
|---|---|---|---|
| 1 | M1 small threat map | coverage (no cloud, no endpoint-tampering rows) | each row names a spine integration that carries it (DNS and exfiltration rows are not testable on the real data) |
| 2 | M1 real and simulated data kept apart | a unified demonstration | a merged stream would be data engineered to fit a claim |
| 3 | M1 read only the listed fields | richer features the real logs might hold | the course may claim only what the dataset page says is there |
| 4 | M1 one event table with an `attrs` remainder | strict typing of source-specific fields | forcing every field into a column loses provenance and invites false equality |
| 5 | M1 per-integration semantics noted per column | a data dictionary to maintain | an unlisted difference is read as behaviour (F3) |
| 6 | M1 versioned identity map with a review bucket | storage, a queue, a stricter merge threshold | an overwritten or over-eager merge corrupts every baseline built on it |
| 7 | M1 as-of discipline | an identity map with history and two time columns on every event | a feature that sees the future flatters offline evaluation and fails in production (F2) |
| 8 | M1 report `W` after resolution | every alert count depends on the identity map | otherwise the budget is measured in identifiers, not entities |
| 9 | M1 names separated from features | a join and an access path on every investigation | the baseline then never needs to hold who a person is |
| 10 | M2 zero-filled entity-days | table size and mostly-zero columns that break a scale estimate | active-days-only baselines overstate normal |
| 11 | M2 median-and-MAD baseline | efficiency, and a floor on a zero MAD | mean and standard deviation are moved by the very days they should flag |
| 12 | M2 own and peer baselines both run | up to the sum of their alert counts, and a group definition to maintain | each is blind where the other is not (F4 for own, F8 for peer) |
| 13 | M2 slow-learning baseline (EWMA) | more alert days after each legitimate shift | accepted only until learning faster would teach an attacker as normal sooner (F4) |
| 14 | M2 seasonal baseline | data per cell (one seventh of the days) and a longer cold start | the flat baseline alerts every cycle on a regularity |
| 15 | M2 budget-derived cut | sensitivity (an attack below rank `k` is dropped) and a calibration window to maintain | a Gaussian cut on other data yields a queue nobody reads (F14) |
| 16 | M2 robust estimator with a gap | efficiency and freshness | mean and standard deviation measure the attack's own effect |
| 17 | M2 silence for cold-start entities | a blind week for every new entity | accepted only when the queue cannot afford the alternatives |
| 18 | M3 robust scaler | the calm of a bounded range (heavy tails keep extremes far out; a zero-IQR column stays unscaled) | a mean-and-variance scaler fitted on dirty data inflates the standard deviation and shrinks exactly the outliers hunted (own reasoning) |
| 19 | M3 reference mode with a vetted-clean fit window | the labour of vetting (out of scope) and a stale fit window | batch mode lets a widespread attack define normal |
| 20 | M3 Isolation Forest | interpretability and sensitivity to feature transforms | it needs no distance metric, handles many columns, scales to large tables |
| 21 | M3 Local Outlier Factor | a stored fit set, a neighbour search per scored row, a sensitive `m` | the one detector native to varying density |
| 22 | M3 refuse DBSCAN as a scorer | one cheap free "noise" flag | a flag without a rank or a new-row path cannot be sized to an alert budget |
| 23 | M3 one-class SVM | two parameters to tune with no labels and a quadratic fit | accepted only when a clean fit window exists and frontier shape matters more than speed |
| 24 | M3 robust Mahalanobis | a Gaussian-and-unimodal assumption and a row count above `max(p^2, 5p)` | the cheapest detector that sees correlated features, with an interpretable ellipse |
| 25 | M3 Gaussian mixture | a mode count chosen with no labels, and covariance size growing quadratically | accepted when normal is clearly multi-modal and one Gaussian would fit poorly |
| 26 | M3 PCA reconstruction error | linearity and blindness along the sheet | cheap, deterministic for a fixed solver, per-feature residuals an analyst can read |
| 27 | M3 choose detectors per data shape | running several detectors and maintaining their fit windows | one detector cannot cover density variation, correlation and contamination at once, and its failure axis is where the attack hides |
| 28 | M3 budget-derived `contamination` | sensitivity (a real attack ranked below `k` is dropped) | a queue larger than analyst capacity makes the real alerts invisible anyway (F14) |
| 29 | M3 rank and percentile instead of a "score" | the dashboard's sense of precision | a precise-looking number invites exactly the F7 reading |
| 30 | M3 fuse detectors | a calibration window to maintain and a blurred explanation (which detector fired?) | single detectors each miss attack shapes the others catch |
| 31 | M3 the two-detector queue (worked example) | two fitted objects, a frozen calibration window and its re-freeze, and the max rule's own cost (consensus rows below the cut, a noisy detector filling the list) | the alternative, one detector with a fraction-shaped threshold, is the opening scene |
| 32 | M4 peer groups | an extra model to build, validate and refit | a pooled baseline hides some entities and manufactures alerts for others in the same run |
| 33 | M4 cluster each entity type separately | the chance to find a cross-type group | the columns and the notion of "alike" differ by type |
| 34 | M4 Gower dissimilarity | an O(n^2) matrix, a dependence on the whole table through its ranges, a weighting decision easy to forget | the one route that puts a category and a count on the same [0, 1] scale on purpose, not by encoding accident |
| 35 | M4 an algorithm without `predict` | a hand-written placement rule and a daily approximation | accepted when its distance or noise label serves the entity better than a model that can place new points but cannot read the features |
| 36 | M4 a large `n_min` | coarser groups (peers less alike: F8 from the other side) | a small group's cutoff is noisy enough to multiply the flag rate by about 28 at five members (illustration) |
| 37 | M4 slow refit cadence | baseline churn (frequent refits) and staleness (rare refits) | churn lands in the queue directly while staleness shows in drift monitors (M7); placement can still move an entity overnight, which hysteresis guards |
| 38 | M4 per-group normalisation of the distance score | one more estimate per group, noisy when the group is small | without it a diffuse group dominates every top-`k` list |
| 39 | M5 pooled token vectors | word order and rare-token weighting | one vector per entity-window from a small model with no external provider |
| 40 | M5 autoencoder | a training loop, a seed and a score not readable in analyst units | accepted only where M3's PCA error mis-ranks curved normal behaviour (own reasoning) |
| 41 | M5 proportions instead of counts | the information that an entity is simply very active | retrieval asks "who behaves like this one", not "who is large" (own reasoning) |
| 42 | M5 cosine | vector length | for raw counts and pooled sums length is volume, and for a learned vector the scale-up test says whether it is (own reasoning) |
| 43 | M5 approximate search | a silent recall loss and two tunables | accepted when `n x r` per query exceeds the interactive latency budget (a lab measurement not yet taken) |
| 44 | M5 payload index per filter field | memory and disk, and an HNSW rebuild if the index comes late | the docs say to index the fields you filter on |
| 45 | M5 full re-embed per model change | compute and a second collection's storage while both exist | a mixed collection returns plausible, wrong neighbours with no error |
| 46 | M5 longer result list | analyst minutes linearly, for lower-ranked neighbours | accepted at an `L` set by the minutes the team will give per investigation (`ASSUMED:`) |
| 47 | M6 train and evaluate on the labelled subset | any claim about attackers the first stage never flagged, or alerted windows no analyst read | the labels exist nowhere else and claiming more would be F10 |
| 48 | M6 average precision as the release metric | comparability across test sets with different prevalence | ROC-AUC and accuracy rise when quiet windows are added without changing any alert |
| 49 | M6 cut sized to `k` | recall on the attacks ranked below row 48 | alerts beyond capacity are ignored (F14, M7) |
| 50 | M6 time and entity splits | sample size (fewer positives per fold) and higher variance | a random split rewards memorising entities and weeks |
| 51 | M6 detector fitted earlier as the feature source | its fit window as training days | batch and in-sample scores leak the future (F2) or the fit rows |
| 52 | M6 calibration window | positives taken away from training | an uncalibrated "0.91" repeats the F7 error with a supervised label on it |
| 53 | M6 alert card with baseline, peers and context | feature-store work and a join per alert | an alert with only a score is F12 |
| 54 | M7 budget-derived `k` | sensitivity (a real attack ranked below `k` is dropped) | a list longer than the team can read hides the real alerts anyway (F14) |
| 55 | M7 sampled triage for precision at `k` | live-queue minutes and a wide interval | it is the only list-quality estimate without labels |
| 56 | M7 replay of planted behaviour | a planting harness and a held-out set unusable for tuning | the only way to measure recall on a behaviour in no labelled file |
| 57 | M7 switch margin | blindness to drift smaller than the largest campaign you still want to call an attack | a smaller margin switches the detector away on attack days |
| 58 | M7 red-team file kept out of tuning | a labelled set the model could have used | a tuned-on yardstick no longer measures anything |
| 59 | M7 monitor thresholds from quiet days | a quiet period to calibrate on and insensitivity to small shifts | a borrowed threshold fires or sleeps for reasons unrelated to this data |
| 60 | M7 informed retraining | days of a stale baseline and a triage step before every refit | blind retraining is slow to react and skipping triage can teach an attack as normal |
| 61 | M7 rank cut with a visible tail | the alerts below `k` | a queue nobody can finish reads as wallpaper (F14) |
| 62 | M7 robust fitting, delayed eligibility, influence caps | sensitivity to real fast drift | a baseline that follows anything follows the attacker |

Reading the table (these are observations from the rows, not new entries). The same cost, a real attack ranked below `k` is dropped, is accepted five times by four modules (rows 15, 28, 49, 54 and 61), because one decision, a budget-derived cut, is stated in M2, M3, M6 and M7. Rows 18, 40, 41 and 42 carry the module's own label "own reasoning" in their acceptance clause; the others rest on the owning module's cited or computed premise. Rows 24, 36 and 46 carry a number or a sizing rule, and the module marks each as sourced, an illustration or `ASSUMED:`.

> **Interview probe (Defend):** Name the one cost that four different modules accept, and say why it is one decision and not four. *Follow-up:* row 17 accepts its cost only under a condition; what is the condition?

> **Spine:** the ledger is the course's list of what the spine design gave up: rows 1 to 17 are data and baseline decisions, rows 18 to 62 are detection, peers, retrieval, triage and operation. The decision it changes is which cost you write beside each choice in the design document.

> **Tradeoff (M8's own entry, not a row above):** a collected ledger costs a long table that must be re-collected whenever a module changes; accepted because the course's costs are only comparable side by side.

---

## Which failure does each module close, and which does it leave open?

*Plain question: for each of the fifteen failure codes, what does the course teach you to do, and what does its owner admit it does not solve?*

The control is one clause read from the owner; the residual is the owner's own caveat. Nothing is added. **Marked:** no owner is silent (every F-code has a stated control), but the controls for F10 and F12 are scoping or design steps whose effect the module does not test, and are marked "design only".

| F | Owner | Control the course teaches | Residual (what the owner says it does not solve) |
|---|---|---|---|
| F1 | M1 | versioned identity map with typed identifiers, never-merge classes and a review bucket for possible links [fellegi1969linkage]; `W` reported after resolution | a shared account cannot be separated by the map alone (the spine lacks a source address or session); F1 within LANL cannot be tested, there is no directory table [kent2015lanl] |
| F2 | M1 | features filter on `ingest_time`, identity lookup by `valid_from` and `known_from` as of the cut; leakage defined by what should not be available [kaufman2012leakage] | `ingest_time` and the time conventions are assumed stand-ins for a static spine; the as-of rule is checked only by toy queries |
| F3 | M1 | a per-column semantics note; unknown stored as NULL, never as zero or failure | a zero count may mean nothing happened or that the source dropped rows: the page's failure-row rule hides attacked accounts with no success [kent2015lanl]; different vantage points create blind spots the module only names |
| F4 | M2 | median-and-MAD with a floor, a gap, a clipped update [rousseeuw1993alternatives] | past half the window the attack is the baseline (50% breakdown); a slow ramp cannot be told from drift; freezing alerts for ever; deliberate poisoning is F15 |
| F5 | M2 | silence until `n_min`, peer fallback, shrinkage towards a prior, or alert on everything, each priced in alerts | silence leaves a new account unobserved for an attacker to use; peer fallback inherits F8; shrinkage is not priced |
| F6 | M2 | same-weekday baseline (partition by entity and day of week) [hyndman2012forecasting] | eight weeks of cold start and a noisy MAD from eight values; a holiday is in no per-entity history |
| F7 | M3 | show rank, percentile and which detectors fired, never a "score"; threshold from the budget, not from belief [sommer2010closedworld] | scores are not calibrated probabilities [kriegel2011unifying]; contaminated training data is the failure axis no detector choice closes |
| F8 | M4 | per-type groups, mixed-type (Gower) distance, `n_min` with four fall-backs, per-group normalisation | stable is not right: groups can be stable only because the method is inflexible [hennig2007stability]; noise entities have no peers; `n_min` rests on an assumed tolerance |
| F9 | M5 | proportions not counts, no identifier columns, the scale-up and nearest-neighbour checks, one collection per model version behind an alias | the volume check for a learned vector rests on an analogy and an untested test; cosine can mislead [steck2024cosine]; spaces are not comparable across retrains [shen2020backward] |
| F10 | M6 | (design only) treat unread windows as unlabelled, state that the model is valid on the alerted set, second-analyst rule [arp2022dosdonts; lakkaraju2017selective] | the model cannot be checked on the alerted windows no analyst read; recall on never-alerted windows needs an audit that M6 prices at 62 days of `B` and leaves to M7 |
| F11 | M6 | average precision with the prevalence printed beside it, converted to analyst minutes at the cut [arp2022dosdonts] | AP is tied to the evaluation set's prevalence; an AP over the alerted set is not an all-window AP; the noise margin is assumed |
| F12 | M6 | (design only) an alert card: baseline and peer comparison, context, calibrated probability and rank [alahmadi2022falsepositives] | the card claims no model explanation; the effect on `t` is not measured |
| F13 | M7 | three monitors (inputs, scores, `N_raw`) thresholded from quiet days; retrain only on a persistent, triaged, vetted shift [gama2014drift] | a label-free monitor sees changes in the inputs only; the thresholds are unvalidated and the false-fire rate across statistics unpriced; small campaigns are invisible |
| F14 | M7 | `k` from `B` and `t`; cut by rank with `N_raw - k` visible; cap a noisy detector's share [alahmadi2022alarms] | the model is crude (`t` constant, all of `B` on one queue, `W` steady) and cannot price burnout; the lost tail moves the problem to recall |
| F15 | M7 | replay graded by attacker knowledge, a negative control, robust fitting, delayed eligibility, influence caps [rubinstein2009antidote] | monitors are not a defence against an adversary; low and slow needs a longer window; the controls cost sensitivity to real drift |

> **Interview probe (Defend):** A zero failed-logon count, a Sunday alert and a rank-700 compromise: name the failure code of each, the owner and the control. *Follow-up:* which of the three does the owner say a change of detector cannot close?

> **Spine:** one spine, fifteen ways to be misled; the table is the pre-flight list for the design document. The decision it changes is that every stage page must name the F-codes it closes and the residual it carries.

> **Alert budget:** F14 is the code that the next section tests.

---

## Does the whole pipeline fit the alert budget?

*Plain question: each stage stated its own daily cost; added up, how many alerts is that, and how many analyst-minutes?*

**Budget used (M7's, the owner's).** `ASSUMED:` 2 analysts x 240 triage minutes, `t = 10`, `W = 10,000`. Then `B = 480`, `k = floor(480 / 10) = 48`, `q_max = k / W = 0.0048`. M7 reads `N = k`: the list is cut at `k`, and `N_raw` is what was flagged before the cut.

**Stage costs as the modules state them**, restated on `W = 10,000` where a module used another `W`:

| Stage | Stated cost | Restated at `W = 10,000` |
|---|---|---|
| M1 identity | no alerts; unresolved identifiers raise `W`: `s = 3` triples `W` and `N` at fixed `q` | multiplier 3 on every row below |
| M2 baselines | 10 independent features, `z > 3` one-sided, nominal Gaussian: `1 - (1 - 0.00135)^10 = 0.0134` | `N_raw = 134`; cold start by silence adds 0 (210 entity-days blind, `ASSUMED:` 30 arrivals x 7 days) |
| M3 detectors | `contamination = q_max` on each of the two queue detectors; M3's union logic: identical flags give 48, disjoint flags give 96 | 48 to 96 |
| M4 peer groups | peer baseline at `n_min = 39`: flag rate 0.00266 per feature (M4 computed at `W = 1,000`: 2.66) | `10,000 x 0.00266 = 26.6` for one feature |
| M5 retrieval | no alerts; 6 investigations x 23 minutes (`ASSUMED:`) | 138 analyst minutes |
| M6 triage | re-ranks the alerted list, adds no alert; waste in the top `k` is `(1 - P_k) x k x t` | 360 minutes at `P_k = 0.25` (`ASSUMED:`); 410 for the old order (7 attacks in 48, hand) |
| M7 operation | `N = k = 48`, `C = B = 480`; shadow sampling adds `n_s x t` (120 minutes in M7's example) | 48 alerts, 480 minutes |

*Hand-computed illustration (not measured).* Summed over the alert sources (M2, M3, M4), the pre-truncation volume is at least the largest stage and at most the stage sum, because stages may flag the same windows: `N_raw` from 134 (every other flag is also an M2 flag) to `134 + 96 + 26.6 = 256.6` (no overlap). Against `k = 48` that is 2.79 to 5.35 times the list. Read in full it would cost `C = 1,340` to `2,566` minutes, 2.79 to 5.35 times `B`. The list is cut at 48, so `N = 48` and `C = 480 = B`; the dashboard overflow `N_raw - k` is 86 to 208.6 windows and the list shows 48 / 134 = 36 percent to 48 / 256.6 = 19 percent of what was flagged. If every stage applied its own budget rule (M2's cut from the budget, M3's `contamination = q_max`, M4's score threshold set so the list fits `k`), each would emit about 48 and the upper bound is `3 x 48 = 144`, still 3 times `k`. The budget therefore has to be applied once, at the fused list (M3's top `k`; M7's "choose `k`"), not once per stage.

*Hand-computed illustration (not measured), minutes outside the alert list.* M5's retrieval is 138 minutes a day. M7's premise is that all of `B` goes to this one queue, so on the same 480 minutes the demand is `480 + 138 = 618`, 1.29 times `B`. If the 138 come out of `B`, `k = floor((480 - 138) / 10) = 34` and `q_max = 34 / 10,000 = 0.0034`. M6 stages its extra reads outside `B`, and M7 takes its shadow sample from `B`: the three modules do not account for non-queue analyst minutes the same way.

*Sensitivity to M1.* Fragmentation with `s = 3` triples `W`, so `N_raw` becomes `402` to `770`, while `N` stays 48 and the overflow grows to 354 to 722: an F1 error is invisible on the list and visible only in `N_raw - k` (M1 says merging is the quiet direction, hiding in recall).

**Result.** Not as stated. Each stage is under or at `k` alone and the sum is not; the list fits only because it is truncated, which moves the cost to recall (rows 15, 28, 49, 54 and 61 of the ledger). The design fits if the cut is applied once at the fusion point, the retrieval minutes are either inside `B` (`k = 34`) or staffed outside it, and `N_raw - k` is monitored as M7's volume layer.

**Where the modules disagree on numbers or conventions** (reported; M7's value is used above):
- **`N_A` against `q_max`.** M6 assumes a first stage that alerts `N_A = 118` (`q = 0.0118`) windows and needs `N_A > k` for its re-ranking to help. M3 and M7 calibrate the cut so that expected `N_raw` is about `k` (48). Same `W`, `t` and `B`, two operating points (`C = 1,180` against 480).
- **`W`.** M1's budget example and M4's group-size arithmetic use `W = 1,000`; M2, M3, M6 and M7 use 10,000. M1 also fixes `q = 0.01`; M3's opening scene shows that is 100 alerts at 10,000.
- **`N` and the window.** M2, M3, M4 use `N` for what a component flags (`q x W`); M7 uses `N = k` and adds `N_raw`; M6 names the pre-cut set `N_A`. M2 calls the unit an entity-day, M3 an entity-window, M7 a window. M2 counts the scored entity inside its group, M4 leaves it out.
- **Non-queue minutes.** See the paragraph above.

> **Interview probe (Derive):** Three stages report 134, 48 and 26.6 alerts a day on 10,000 windows with `k = 48`. What is the least and the most that reaches the analysts' queue before truncation, and what does the list read? *Follow-up:* the retrieval service needs 138 minutes a day; what are `k` and `q_max` if it comes out of `B`?

> **Interview probe (Defend):** Every stage met its budget; the team still ignored the queue. Why, and where should the budget have been applied? *Follow-up:* what monitor shows the hidden volume, and which module owns it?

> **Interview probe (Derive):** Identities are split three ways per person. What happens to `W`, `N_raw`, `N` and `C`, and which of them does the dashboard show? *Follow-up:* what happens when five people share one identifier?

> **Spine:** the budget is the one number the design document must close against; it changes `k`, and `k` changes which row of the ledger you are paying for.

> **Alert budget:** the pipeline's cost is `N = 48` alerts and `C = 480` minutes a day on the list, `N_raw` 134 to 256.6 before the cut, and 138 further minutes outside it (or `k = 34` inside `B`).

---

## Worked example: the spine design on one page

*The spine, LANL `[real]`, as a design. Every choice is taken from an owning module's own option or example; every number is that module's `ASSUMED:` value. Nothing here is measured.*

| Stage | Design choice (module option) | Number handed on |
|---|---|---|
| 1 Threat map (M1) | watch compromised credential and lateral movement on authentication; DNS and exfiltration rows are not testable on LANL | integrations: authentication, process, flow, DNS |
| 2 Schema (M1) | one event table, `ingest_time` as the cut column, typed identifiers (user, host, service account) with a never-merge class | `W` after resolution (10,000 assumed) |
| 3 Baselines (M2) | same-weekday median-and-MAD with `s_min = 0.5`, a gap, silence for `n < n_min`, cut set from the budget | per-entity robust z; cold entities 210 entity-days blind |
| 4 Detectors (M3) | Isolation Forest and robust Mahalanobis in reference mode, percentile against a frozen calibration window, max-of-percentiles, top `k` | list of `k = 48`; `N_raw` before the cut |
| 5 Peers (M4) | Gower distance and agglomerative clustering per entity type, `n_min = 39` for users, fall-back written per type, slow refit with hysteresis | group baseline and a group-normalised score |
| 6 Retrieval (M5) | proportions into an autoencoder, cosine, exact search provisionally at 600,000 vectors, alias switch on retrain | 138 analyst minutes a day |
| 7 Triage (M6) | second-stage model on the alerted set only, time and entity split with a gap `g`, sigmoid calibration, alert card | `P_k` at `k`, wasted minutes `(1 - P_k) x k x t` |
| 8 Operation (M7) | replay with adaptive variants, three monitors from quiet days, hold-then-retrain with `d* = ceil(L / E)` | `k`, `N_raw - k`, monitors |

**One decision record (M8's own: where the budget is applied).**

| Field | Entry |
|---|---|
| Context | three stages can each emit `N_raw` of about 48 to 134; the list read is `k = 48` (section 6). The retrieval service needs 138 minutes |
| Decision | apply `k` once, at the fused list (M3's top `k` of a fused percentile); have M2's z-score and M4's group score enter that list only as further columns scored by M3's calibration (the fusion of per-entity and pooled scores is not defined by any module: a design choice here); put M5's 138 minutes inside `B`, so `k = 34` |
| Rejected | per-stage cuts (upper bound 144, three times `k`); reading everything (`C` up to 2,566); staffing retrieval outside `B` without saying who |
| How this could be wrong | `k = 34` lowers recall by design (ledger rows 15, 28, 49, 54 and 61); the fusion of M2 and M4 columns into M3's pooled calibration is untested and the percentiles may not transfer |
| Switch if | replay recall at `k` (M7) is lower than the old order's on the same plants, or `N_raw - k` stays above its quiet-day maximum, or staffing grows so that retrieval can be paid outside `B` |

> **Interview probe (Defend):** Which of your stages produces alerts and which produces analyst minutes without alerts? *Follow-up:* what does each do to `k`?

> **Tradeoff (the ledger entry):** the decision record costs recall (`k = 34` instead of 48); accepted because the 618 minutes demanded do not fit in 480 and reading beyond `B` is read as wallpaper (F14).

> **Alert budget:** `N = 34`, `C = 340` on the list plus 138 on retrieval, `= 478` of `B = 480`.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** Produce the **design document for the spine dataset**: one page per stage (eight pages), the ledger, the F1 to F15 coverage table and the alert-budget sum. This is the capstone; the lab version is deferred.

1. **One page per stage.** For each of the eight stages: the decision, the numbers you choose (each marked `ASSUMED:` unless cited), the F-codes the stage closes and the residual it carries, and the one ledger sentence ("costs X; accepted because Y"). Copy the owning module's example, or write your own alternative with a switch rule.
2. **The ledger.** Collect your own stage entries into one table with the same four columns; add a row only for a decision you made that the course does not already cost, and say so.
3. **The coverage table.** F1 to F15: which stage page closes each, the control you use, the residual you accept; mark any F-code you leave with no control.
4. **The alert-budget sum.** State `B`, `t`, `W`, `k`. Sum each alert source's `N_raw`, the least and the most under overlap, truncate at `k`, and add every analyst-minute cost outside the list. Say where each non-queue cost is paid from.
5. **The checklist** (the document is not done until each box is ticked):
   - every stage page cites its owning module by title and names its hand-off;
   - every number is cited, a labelled hand computation, or `ASSUMED:`;
   - the ledger has one row per decision and none is empty;
   - every F-code appears once with a control or an explicit "none";
   - `N_raw`, `N = k`, `N_raw - k` and non-queue minutes are all in the sum;
   - the document says where labels first appear and what population the model is valid for;
   - it states how a fit window is called vetted (M7's status words) and how a retrain is decided.

**Why this exercise matters.** The seven modules each end in a decision that is easy to defend alone. Writing the whole document is the only point at which a cost that two modules both assumed away (the minutes outside the list, the fusion of per-entity and pooled scores) has nowhere to hide.

---

## Where the literature disagrees

M8 makes no literature claim and cites no source of its own; the only disagreements it found are between modules, reported in the alert-budget section and in the Verification note.

---

## Sources

### Primary papers

none: M8 adds no source. Every key below is owned by the module named.

### Datasets

none; dataset facts are owned by M1.

### Docs

none: M8 adds no stack claim.

### Owned elsewhere

- `kent2015lanl` -> owned by M1 (LANL files, their failure-row rule and the missing directory table)
- `fellegi1969linkage` -> owned by M1 (record linkage as link, non-link, possible link)
- `kaufman2012leakage` -> owned by M1 (leakage as information that should not be available)
- `rousseeuw1993alternatives` -> owned by M2 (MAD, its 50% breakdown point)
- `hyndman2012forecasting` -> owned by M2 (the seasonal naive idea)
- `sommer2010closedworld` -> owned by M3 (detectors report what has not been seen, benign or not)
- `kriegel2011unifying` -> owned by M3 (scores differ in meaning and are not probabilities)
- `hennig2007stability` -> owned by M4 (cluster stability need not mean the clusters are right)
- `steck2024cosine` -> owned by M5 (cosine of learned embeddings can be arbitrary)
- `shen2020backward` -> owned by M5 (new embeddings cannot be compared with old ones)
- `lakkaraju2017selective` -> owned by M6 (selective labels)
- `arp2022dosdonts` -> owned by M6 (sampling bias, label inaccuracy, base-rate pitfalls)
- `alahmadi2022falsepositives` -> owned by M6 (actionable alarms: explainable, contextual)
- `gama2014drift` -> owned by M7 (real versus virtual drift; blind versus informed adaptation)
- `alahmadi2022alarms` -> owned by M7 (alarm validation, burnout and desensitisation; the same paper as the M6 key above, entered under two keys by two modules)
- `rubinstein2009antidote` -> owned by M7 (poisoning of an anomaly detector)

The owner's own notes the modules reuse (linked, not re-taught; not fetched in this run; not counted in the citation graph): [first_go_live_scenarios.md](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/first_go_live_scenarios.md) (baseline window, cold start, retrain on evidence: M2, M7); [imbalanced-classification](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/imbalanced-classification/README.md) (M6, M7); [PCA](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/PCA/README.md) (M3, M5).

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes.**
- Budget (M7's, restated): 2 analysts x 240 minutes, `t = 10`, `W = 10,000`, so `B = 480`, `k = 48`, `q_max = 0.0048`; every stage run on the same `W`.
- Stage inputs, each a module's own `ASSUMED:` premise: M1 `s = 3`; M2 10 independent features, `z > 3`, 30 new entities a day, `n_min = 7`; M3 two detectors each at `q_max`; M4 `n_min = 39` from a tolerance of twice the nominal flag rate; M5 6 investigations x 23 minutes; M6 `P_k = 0.25`, 7 attacks in the old order's 48.
- The opening scene's numbers are invented.

**Own reasoning stated without a located source.**
- The union bounds on `N_raw` (at least the largest stage, at most the sum); that the three alert sources (M2, M3, M4) may flag overlapping windows; the per-stage cap of `3 x 48`; that the budget is applied once at the fused list; that M5's minutes are drawn from `B` as a design premise (M7 says all of `B` goes to the queue).
- The composition failure as a name; the observation that four ledger rows state one cost; the reading of "none" for F-code controls (all fifteen owners state one).
- The worked example's decision record, including that M2's z-score and M4's group score enter as further columns of M3's table, a design choice no module defines.
- That M6's `N_A = 118` and M3's and M7's `N_raw = 48` are two operating points.

---

**Verification note:** status written, not verified. Draft, simplification rules and survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: none (M8 adds no stack claim). Sources fetched this pass: 0 and no new key; 16 keys copied from the owning modules' Sources and never re-fetched. Module text read in this pass: M1, M2, M3, M4, M5, M7, then M6 last (M6 at 439 lines when read; re-checked before finishing). Ledger: 62 rows copied from M1 (9), M2 (8), M3 (14), M4 (7), M5 (8), M6 (7), M7 (9); no module lacked a block, so no gap was filled. Disagreements found between modules (M7's values used): `N_A = 118` (M6) against `N_raw` calibrated to `k = 48` (M3, M7); `W = 1,000` (M1 and M4 arithmetic) against 10,000 (M2, M3, M6, M7) and M1's fixed `q = 0.01`; `N` as a component's flagged count against `N = k` plus `N_raw` (M7) and `N_A` (M6), with entity-day, entity-window and window as the unit; the scored entity inside its group (M2) against outside (M4); non-queue analyst minutes accounted three ways (M5 unplaced, M6 outside `B`, M7 from `B`); the same paper keyed twice (`alahmadi2022alarms` in M7, `alahmadi2022falsepositives` in M6); `scikitlearn2026robustscaler` is an owned entry in both M2 and M3; M3 still calls M2 "planned" and M7's pointer titles M8 "end-to-end pipeline" where the syllabus table says "design". The per-entity (M2) and group (M4) z-scores are not defined as inputs to M3's pooled fusion by any module. Step 8: one memory-less verifier round is pending.

**Next module:** none: this is the last module and the course ends here. Return to the course blueprint: [syllabus](../../syllabus.md).
