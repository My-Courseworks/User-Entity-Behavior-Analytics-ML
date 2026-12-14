# User Entity Behavior Analytics ML: Course Blueprint (v0.2)

**Course title:** User Entity Behavior Analytics ML (UEBA stands for User and Entity Behavior Analytics; the abbreviation appears only in this line, in the owner's verbatim quote below, and nowhere else in prose, where the expanded form is used). \
**Stage:** blueprint (v0.2: anatomy extended with contents, thought chain, spine marker and inline probes). Module status is tracked in section 5.

> **Problem the course must equip the learner to solve** (verbatim from the owner's role description):
> "Develop user and entity behavior analytics (UEBA): baseline normal user, identity, and entity activity and detect anomalous behavior using statistical and ML models. Apply core ML and data science - classification, clustering, anomaly detection, embeddings and retrieval - over large, messy security datasets from dozens of integrations."

---

## 1. Why this course exists

The owner's existing notes (see section 11) are strong on supervised ensembles and on clustering. A gap audit against the problem statement found that they say **nothing** on the parts User and Entity Behavior Analytics is actually made of:

| Gap | What exists today | What is missing |
|---|---|---|
| Anomaly detection as a topic | Isolation Forest is explicitly marked "Out" in the random-forest note (`03-random-forest/README.md`, around line 685). DBSCAN noise is the only related material, and DBSCAN has no predict or score for a new point. | Every detector in M3; score vs label; contamination; thresholds |
| Embeddings and retrieval | One passing mention | Entity and sequence embeddings, reconstruction error, cosine, approximate nearest neighbours, filtered retrieval (M5) |
| Statistical baselining | The k-means go-live note covers baseline window, cold start, drift and retrain for one model | Robust z / MAD, Mahalanobis, EWMA, seasonality, per-entity vs peer baselines (M2, M3) |
| Evaluation under extreme imbalance and time | Imbalanced-classification and ROC notes | PR-AUC, precision@k under an alert budget, time-based splits, evaluating with no ground truth (M6, M7) |
| Schema normalisation and entity resolution across many integrations | Nothing | Events, entities, identifier resolution, time semantics (M1) |

The course also fills a gap the owner's notes cannot: **security telemetry itself**. The learner is ML-literate but new to what a logon event, a process event or a DNS record is, and what an attacker looks like in them. M1 carries that primer.

**What it is not:** a security-operations course, a detection-rule-writing course, or a tour of User and Entity Behavior Analytics vendor products.

---

## 2. Step 1 knobs (frozen)

Every knob has an explicit value, including the deferred ones.

| Knob | Frozen value |
|---|---|
| **Learner** | An ML-literate engineer who has worked through the owner's existing notes (Ensemble Learning, Unsupervised Learning, PCA, feature engineering, imbalanced classification) but is **new to security telemetry**. Self-study. Not a security analyst. |
| **Reference stack** | Four named pieces, each owned by named modules. This **overrides** the skill's "one stack" default (see 2.1). |
| **Backends** | **NONE.** No LLM, no model provider. Embeddings are trained locally from event data. Step 1's `backends: NONE` path applies: no provider-specific blocks anywhere. |
| **Labs** | **DEFERRED.** The owner finds labs too token-expensive for now. Code examples inside modules: yes. |
| **Capstone** | M8, a **design / paper capstone** for now; its lab is deferred. |
| **Assessment** | The per-module paper-based design exercise only. Nothing else. |
| **Depth** | "As broad and deep as the problem statement requires." Recorded explicitly: breadth is set by the five capabilities named in the problem statement (baselining, anomaly detection, clustering, classification, embeddings and retrieval) plus the data-engineering work they need; depth is set by what a practitioner must decide, not by how much the literature contains. |
| **Spine** | One organisation's event stream across several integrations. See section 4. |

### 2.1 The stack override and its reason

The skill's default is one reference stack so that every stack claim has one set of docs. This course deliberately uses **four**, because the problem statement spans four jobs that no single library does well: classical detectors and metrics, deep representations, a persistent filtered vector index, and large event tables. Each piece is owned by specific modules; each must later be grounded in **its own** docs (Step 4, not done in this stage).

| Layer | Pick | Modules | Why this and not the alternatives |
|---|---|---|---|
| Classical ML (detectors, clustering, supervised, metrics) | **scikit-learn** (the reference stack), pinned to **1.9.1** | M2, M3, M4, M6, M7 | The owner's repo already uses it. The pin comes from the owner's `Ensemble Learning/requirements.txt` ("results ... produced with Python 3.13 and scikit-learn 1.9.1") and the Unsupervised Learning README, which cites 1.9.1; the Unsupervised `lab/requirements.txt` floor is `scikit-learn>=1.9`. The pin is read off those files, **not checked against PyPI or the scikit-learn release notes** in this stage. |
| Deep models (autoencoder, entity/sequence embeddings) | **PyTorch** | M5 | JAX is a NumPy-like array library with grad/jit/vmap transforms, not a neural-network framework; PyTorch has the larger ecosystem and ONNX export; the models here are small. Version pinned at Step 4. |
| Vector retrieval, production serving layer | **Qdrant** (HNSW index) | M5 | M5 checked the four properties this row relied on against Qdrant's own docs: filtered search (a filterable HNSW with per-payload-index edges), continuous upsert, persistence, HNSW. The rejections of FAISS, hnswlib, pgvector and OpenSearch k-NN were the blueprint's own reasoning, were not supported by anything fetched, and are not repeated in M5. "Always filtered" is a design choice, not a fact about the domain. The HNSW algorithm itself is literature-owned (Malkov and Yashunin). Versions are recorded in M5's Docs entries. |
| Event data, windows, as-of joins | **DuckDB over Parquet** | M1, M2 | **This row is the assistant's addition, droppable on request.** Reason for proposing it: window aggregation and as-of joins over event tables are the data work of M1 and M2, and the sibling courses show no existing tool for it. If dropped, M1 and M2 fall back to pandas and the as-of join is taught as a concept only. Spark scale-up is a **pointer** to the owner's course `pyspark-coursework` (section 11), not taught here. Version pinned at Step 4. |

M8 (capstone) uses all four **by reference** to the owning modules; it introduces no new stack claim.

**Stack boundary rule.** Anything outside these four pieces is a pointer, not taught. Example: the owner's gradient-boosting notes use XGBoost and LightGBM; this course's examples stay inside scikit-learn (for instance its histogram gradient boosting, to be verified at Step 4), and XGBoost is a pointer.

**Stack-claim status.** Grounded per module, against each piece's own docs, in the run that wrote the module: scikit-learn 1.9.1 (M2, M3, M4, M6, M7: the versioned `/1.9/` path, because the unversioned docs now show 1.10.0), DuckDB 2.0 (M1, M2), PyTorch 2.15 and Qdrant (M5; Qdrant's pages show no version, the newest note says v1.20.0). Each module's Docs entries and Verification note list what was fetched and what could not be confirmed.

### 2.2 Consequence of deferring labs

With labs deferred, **every number in a module must come from one of two places**, and be marked as such:

1. **Cited literature or dataset documentation**: carries a citation key, fetched at Step 7.
2. **A small hand-computed illustration**, labelled `Hand-computed illustration (not measured)` at the point of use. The arithmetic is shown so the reader can redo it.

**Measured numbers wait for the lab phase.** No module may present a figure as a result unless it falls in category 1. Where a module needs a magnitude and neither source exists, it states the magnitude as an *assumption* in the form `ASSUMED:` and moves it to the unsupported bucket (section 8.4).

---

## 3. Learning outcomes

By the end, the learner will be able to:

1. **Model** an organisation's telemetry as events and entities, normalise it across integrations, resolve identifiers into entities, and construct leakage-free entity-window features (M1, M2).
2. **Baseline** per-entity and peer-group behaviour with robust statistics, including cold start and seasonality, and say when a baseline is contaminated (M2, M4).
3. **Choose and justify** an unsupervised detector from the iso-forest / LOF / kNN / one-class SVM / GMM / Mahalanobis family for a given data shape, and turn its score into a thresholded alert without mistaking the score for a verdict (M3).
4. **Build peer groups** by clustering entities with mixed-type features, and use distance to the group as a score (M4).
5. **Learn representations** (entity and sequence embeddings, autoencoder reconstruction error) and serve "find similar entities / incidents" through filtered approximate nearest-neighbour retrieval (M5).
6. **Train supervised triage** under scarce, noisy, biased labels, with the right metrics, splits and calibration, and explain a score to an analyst (M6).
7. **Evaluate without ground truth and operate over time**: precision@k under an alert budget, attack replay, drift monitoring and retraining (M7).
8. **Compose all of it** into one defensible end-to-end design with a stated alert budget (M8).

---

## 4. Domain spine

**One organisation's event stream across several integrations**: authentication, process, network flow, DNS, and email/web. **Entities** are users, hosts and service accounts. Every module's worked example is a slice of this one stream, so the learner meets the same entities, the same messiness and the same questions at every stage.

### 4.1 Candidate datasets (all UNVERIFIED)

Licence, size, availability, schema and label coverage are **to be checked at fetch time, not now**. Nothing below has been fetched in this stage; the descriptions are recalled from memory and are marked accordingly.

| Role | Dataset | Real or simulated | Recalled description (UNVERIFIED) |
|---|---|---|---|
| **Primary** | LANL "Comprehensive, Multi-Source Cyber-Security Events" | **Real** (an operational enterprise network; anonymised) | Several event sources (authentication, process, network flow, DNS) over a period of weeks, plus a red-team label file. Whether red-team labels cover only some sources is to be checked. |
| **Secondary** | CERT Insider Threat dataset family | **SIMULATED. Must never be presented as real**, anywhere, in any module. | Synthetic insider-threat scenarios injected into generated activity (logon, device, email, web, file, and organisational/psychometric context). |

### 4.2 Resolving a tension in the spine

The spine says "one organisation's stream", but the two candidate datasets are **two different organisations, one real and one simulated**, and the recalled contents suggest the real one may **lack email/web** while the simulated one has it. They must **not** be merged into one pretend stream: that would be synthetic data engineered to fit a claim.

Resolution frozen here:

- The **primary spine** is the real dataset: authentication, process, flow, DNS.
- The **email/web integration** is introduced from the simulated dataset only in modules that need it (insider-style behaviour, M6 label discussion, M7 replay), always tagged **[simulated]** at the point of use, and never joined to the real stream.
- If fetch-time inspection shows the real dataset does cover email/web, the secondary role shrinks to "insider-threat labels and scenarios", and this section is updated.
- Whether the real dataset lets the learner **tell users, hosts and service accounts apart** is also unverified. If it does not, M1 treats the distinction as a design decision (proxy by behaviour or by account-naming conventions) and says so.

Each mention of a dataset in any module carries a `[real]` or `[simulated]` tag.

---

## 5. Module map: 8 modules

**Status vocabulary** (text, not emoji; three states only):

| State | Meaning |
|---|---|
| `planned` | Blueprint sketch exists in this file; no module README. |
| `written` | The README exists and follows the anatomy (section 9). **Written is not verified.** |
| `verified` | **Both** gates have run on the module's **final text**: the literature survey (Step 7: bibliography, contradictions, citation graph one-to-one) and the memory-less verifier (Step 8). The module's Verification note records the rounds, the number of sources fetched this pass, and the residual findings. A later edit that changes a claim drops the module back to `written`. |

| # | Module | Status | Stack pieces | Core question |
|---|---|---|---|---|
| M1 | The User and Entity Behavior Analytics problem and its data | written (1 verifier round run; its fixes not re-audited: not verified) | DuckDB | What is an event, an entity and an identity, and what does an attacker look like in them? |
| M2 | Baselines and statistical detection | written (1 verifier round run; its fixes not re-audited: not verified) | DuckDB, scikit-learn | What is "normal" for one entity, and how far from it is too far? |
| M3 | Unsupervised anomaly detectors | written (4 verifier rounds run, final fix not re-audited: not verified) | scikit-learn | Which detector for which data shape, and what is a score worth? |
| M4 | Peer groups | written (1 verifier round run; its fixes not re-audited: not verified) | scikit-learn | Compared with whom is an entity unusual? |
| M5 | Representations: embeddings and retrieval | written (1 verifier round run; its fixes not re-audited: not verified) | PyTorch, Qdrant | Can behaviour be put in a vector so that "similar" is searchable? |
| M6 | Supervised triage with scarce, noisy labels | written (1 verifier round run; its fixes not re-audited: not verified) | scikit-learn | How do you train a classifier when labels are few, biased and late? |
| M7 | Evaluating without ground truth, and drift | written (1 verifier round run; its fixes not re-audited: not verified) | scikit-learn | How do you know it works, and keep knowing it, with no labels? |
| M8 | Capstone: end-to-end design | written (not verified: no verifier round run) | all four, by reference | Do the parts compose into one design that fits an alert budget? |

**M3 is the planned gold-standard module** for the bibliography format (section 8): it is the first claim-dense module.

### 5.1 Changes to the proposed module list

The proposed eight modules are kept, in the same order. The following adjustments were made and are recorded here:

1. **M1 gains a security-telemetry primer and a threat-to-signal map** (what logon, process, flow, DNS, email/web records look like; what lateral movement, credential misuse, exfiltration and insider activity look like in them). Reason: the learner is new to security telemetry, and no other module can introduce it without repeating itself. No new module.
2. **Behavioural feature families** (counts, rarity, novelty, ratios, windows) are placed in **M2**, not M1. Reason: a baseline is defined over features, so the features belong beside the baseline; M1 keeps only the leakage-free data mechanics (as-of join).
3. **The word "contamination" has two meanings** in this course and is split by owner: a **contaminated training window** (attack activity inside the baseline) is owned by M2; the **`contamination` parameter** (the expected outlier fraction used to set a threshold) is owned by M3. A glossary line in each module keeps them apart.
4. **M5 carries the heaviest load** (autoencoder, embeddings, sequence models, cosine, HNSW, Qdrant). It is kept as one module. Split trigger for the writing stage: if the draft is clearly larger than every other module, split into "learned representations" and "retrieval", renumber, and record it here. Not split speculatively.
5. **Graph neural networks and other graph ML are out of scope** (section 10). Reason: not named in the problem statement. M5 may mention user-host co-occurrence as input to embeddings but teaches no graph method.

---

## 6. Module sketches

Each sketch is what the module is written from: **core question · content bullets · domain · exercise**, plus ownership, stack, reuse and the thread entries. Citation keys are not given here: they are decided at Step 7 from fetched pages.

Reuse links are **external to this repo**; section 11 gives their locations. Forward references ("see M6") are **pointers only and carry no claim**.

### M1 · The User and Entity Behavior Analytics problem and its data

- **Core question:** What is an event, an entity and an identity, and what does an attacker look like in them?
- **Content:**
  - What User and Entity Behavior Analytics is for, and its threat model: compromised credential, lateral movement, exfiltration, insider misuse. A **threat-to-signal map** from each threat to the telemetry that would show it (ATT&CK vocabulary, cited, not recalled).
  - **Security telemetry primer** for a reader who has never opened a log: what authentication, process, flow, DNS and email/web records contain, what they omit.
  - The event model: timestamp, actor, target, action, outcome, source integration. The entity model: user, host, service account.
  - **Schema normalisation** across integrations, and why dozens of integrations means dozens of semantic differences, not only field renames.
  - **Entity resolution**: one person with many identifiers, one identifier shared by many people, renames, service accounts; consequences for every later baseline.
  - **Time**: event time vs ingest time, clock skew, time zones, late arrivals; the **as-of join** and look-ahead leakage; the DuckDB-over-Parquet pattern for them.
  - Privacy and governance of person-level monitoring: a constraint on design, not a legal survey.
  - The spine datasets: what they are, what they lack, **real vs simulated**.
- **Domain:** the spine datasets' raw events; first look at entities and identifiers.
- **Owns:** F1 (identity fragmentation), F2 (time leakage), F3 (integration skew); see section 7.
- **Stack at a glance:** DuckDB.
- **Alert budget:** none yet; M1 states the unit and the daily-cost formula (section 7.3) and what an unresolved identity does to a downstream alert count.
- **Reuse:** `Feature-Eng` (generic feature engineering), `handling-outliers.ipynb` (outliers vs errors); pointers `pyspark-coursework`, `bigquery-sql-revision`.
- **Exercise (forces a decision):** write the **normalised event schema** for three integrations and the **entity-resolution rule set** (which identifiers merge, which never merge, what happens on conflict), with the ADR for the one rule you are least sure of.

### M2 · Baselines and statistical detection

- **Core question:** What is "normal" for one entity, and how far from it is too far?
- **Content:**
  - **Behavioural feature families**: counts, distinct counts, rarity, novelty (first time seen), ratios, window choices; entity-window feature tables built with M1's as-of mechanics.
  - Per-entity baseline vs **peer-group** baseline (arithmetic only; construction is M4).
  - Robust location and scale: median, **MAD**, robust z-score, with the equation for each statistic.
  - **EWMA** and level shifts; **seasonality** (hour of day, day of week, working calendar) and the false alarms it causes (F6).
  - **Contaminated baseline window** (F4): attack activity learned as normal; trimmed and robust estimators as the response.
  - **Cold start** (F5): new entity, no history; fall back to peers, to a prior, or to silence, and the alert-count consequence of each.
- **Domain:** authentication counts per user and per host over rolling windows on the spine.
- **Owns:** F4, F5, F6; cold start; the contaminated-window claim.
- **Stack at a glance:** DuckDB (windows), scikit-learn (robust scalers; scope to be confirmed at Step 4).
- **Alert budget:** a z-threshold set against a Gaussian tail implies an alert rate per entity-day; M2 shows the arithmetic across the entity population as a **hand-computed illustration**, then why heavy tails break it.
- **Reuse:** `kmeans_in_production.ipynb` and `first_go_live_scenarios.md` (baseline window, cold start, drift, retrain), `handling-outliers.ipynb`, `dataset_shift` (concept only here; drift is M7).
- **Exercise:** choose, for **one** entity class (say interactive users), the baseline window length, update rule, robust statistic and cold-start policy; state the **daily alert count** each choice implies for a population you define, as a hand computation.

### M3 · Unsupervised anomaly detectors (planned gold-standard module)

- **Core question:** Which detector for which data shape, and what is a score worth?
- **Content:**
  - **Isolation Forest** (path length as score) and the `contamination` parameter (threshold, not truth); the Ensemble notes mark it "Out", so M3 owns it.
  - **LOF**, **kNN distance**, **one-class SVM**, **GMM likelihood**, **robust Mahalanobis** (minimum covariance determinant), **PCA reconstruction error** as a detector.
  - When each fails: density variation, dimensionality, categorical features, scaling, contaminated training data.
  - **Score is not label** (F7): anomalous is not malicious; scores are not comparable across entities or models without normalisation.
  - **Score normalisation and fusion** across detectors (rank, calibrated, max).
  - Contamination parameter: how it sets a threshold and what it assumes.
- **Domain:** a multivariate entity-window feature table from the spine; the same table scored by every detector.
- **Owns:** F7; isolation forest and the contamination parameter; every detector listed; score fusion.
- **Stack at a glance:** scikit-learn.
- **Alert budget:** thresholding by a contamination fraction **is** an alert budget in disguise; M3 states the alerts per day each setting produces by hand computation.
- **Reuse:** `PCA`, `03-random-forest` (the "Out" note; tree ensembles), `03-dbscan` and `04-optics-hdbscan` READMEs (DBSCAN has no score for a new point).
- **Exercise:** given a data-shape table (dimensions, density variation, feature types, size), **pick a detector, a threshold rule and a fusion rule** and write the ADR including what would make you switch.

### M4 · Peer groups

- **Core question:** Compared with whom is an entity unusual?
- **Content:**
  - Why a single global baseline fails for heterogeneous entities (users vs service accounts vs hosts) and how pooling the wrong entities hides or manufactures anomalies (F8).
  - **Clustering entities** to form peer groups: k-means, hierarchical, DBSCAN/HDBSCAN: **reused from the owner's notes, not re-taught**; this module covers what changes when the points are entities and the features are mixed.
  - **Mixed-type features** and distance choice (for example Gower-style), scaling, and how it changes groups.
  - **Distance-to-cluster as a score** and how it relates to M3's detectors.
  - Stability of group membership over time; entities that move groups; groups defined by organisation data (role, department) vs learned groups.
- **Domain:** users and hosts of the spine grouped by behaviour; a service-account group.
- **Owns:** F8; peer-group construction and stability; mixed-type distance; distance-to-cluster.
- **Stack at a glance:** scikit-learn.
- **Alert budget:** group size sets how stable peer statistics are, which sets alert variance; hand-computed illustration of small-group instability.
- **Reuse:** `Unsupervised Learning` (all clustering READMEs and `kmeans_in_production.ipynb`), `PCA`, `Feature-Eng`.
- **Exercise:** design the peer-group scheme for the three entity types: grouping features, algorithm, **minimum group size**, what happens to an entity in a too-small group, and the re-clustering cadence.

### M5 · Representations: embeddings and retrieval

- **Core question:** Can behaviour be put in a vector so that "similar" is searchable?
- **Content:**
  - **Entity embeddings** and **sequence embeddings** from event data (actions as tokens, entities as documents), trained locally; no external model.
  - **Autoencoder reconstruction error** as an anomaly score, as the nonlinear counterpart of PCA reconstruction (M3).
  - **Representation shortcuts** (F9): embeddings that encode volume or identifier rather than behaviour; stale embedding spaces after retraining.
  - **Cosine similarity** and why it is the usual metric here; **approximate nearest neighbours** and the **HNSW** idea (literature-owned).
  - **Filtered, persistent retrieval** (tenant, time window, entity type; continuous upsert) and why that motivates Qdrant (grounded in M5).
  - "Find similar entities" and "find similar incidents" as retrieval problems; what recall means for an approximate index.
- **Domain:** sequences of actions per user on the spine; query: users whose recent behaviour resembles a flagged user.
- **Owns:** F9; autoencoder and embeddings; cosine and ANN; HNSW; filtered retrieval.
- **Stack at a glance:** PyTorch (model), Qdrant (index and serving).
- **Alert budget:** retrieval is analyst-initiated, so the cost is **analyst-minutes per investigation**, not alerts per day; M5 states it that way.
- **Reuse:** one passing mention of embeddings exists in the owner's notes; effectively new material. `PCA` for the linear baseline.
- **Exercise:** specify the **index schema and payload filters** for a retrieval service (what is embedded, what is stored beside it, what each query filters on, how stale vectors are replaced) and the ADR for exact vs approximate search at your entity count.

### M6 · Supervised triage with scarce, noisy labels

- **Core question:** How do you train a classifier when labels are few, biased and late?
- **Content:**
  - Where labels come from (red-team files, analyst verdicts, rules) and how each is **biased** (F10): analysts only label what was alerted; red-team labels are narrow.
  - **Imbalance** (reuse), and why **PR-AUC / average precision** and not ROC-AUC or accuracy (F11); equation for each.
  - **Time-based splits** and the leakage they prevent (mechanism from M1; evaluation use here); group-aware splits by entity.
  - **Detector scores as features** (stacking) and the leakage hazard.
  - **Calibration**: probabilities an analyst can use to rank.
  - **Explanations for analysts** (F12): what an analyst needs to act, not a feature-importance chart.
- **Domain:** a labelled slice of the spine (red-team events for the real dataset; simulated insider scenarios only as a **[simulated]** comparison).
- **Owns:** F10, F11, F12; PR-AUC and imbalance handling; time-based split protocol; calibration; stacking; explanations.
- **Stack at a glance:** scikit-learn.
- **Alert budget:** precision at the operating point converts directly to analyst-minutes wasted per day; hand-computed illustration. (The precision@k **protocol** is M7's.)
- **Reuse:** `imbalanced-classification`, `auc_roc`, `confusion_matrix`, `Ensemble Learning` (`03-random-forest`, `05-gradient-boosting`, `06-xgboost`), `interpret-ml-models`, `dataset_shift`.
- **Exercise:** write the **labelling and split protocol**: which labels you trust and why, how the train/test boundary is placed in time and by entity, which metric gates a release, and the calibration check.

### M7 · Evaluating without ground truth, and drift

- **Core question:** How do you know it works, and keep knowing it, with no labels?
- **Content:**
  - **Precision@k under an alert budget**: the protocol, and how the budget sets k (section 7.3).
  - **Injected-attack replay**: planting known behaviour into real traffic, what it can and cannot show, and why it must not be tuned to flatter the detector.
  - **Red-team labels** as a partial yardstick; coverage and selection bias.
  - **Drift monitors** for inputs, scores and alert volume (F13); **retraining policy** (reuse of the k-means go-live note); the cold-start link to M2.
  - **Alert-budget blow-out** (F14) and graceful degradation.
  - **Adaptive evasion**: low-and-slow activity, mimicry, deliberate baseline poisoning (F15).
- **Domain:** the spine's red-team slice and a replay plan over its quiet periods.
- **Owns:** F13, F14, F15; precision@k and the budget model; injected-attack replay; red-team label use; drift monitors; retraining.
- **Stack at a glance:** scikit-learn (metrics and monitors).
- **Alert budget:** this module **owns the budget model** (section 7.3).
- **Reuse:** `first_go_live_scenarios.md`, `kmeans_in_production.ipynb`, `dataset_shift`, `imbalanced-classification`.
- **Exercise:** given a staffing assumption, **derive k**, choose the replay attacks and the drift thresholds, and write the **retrain-or-hold** decision rule with the cost of being wrong in each direction.

### M8 · Capstone: end-to-end pipeline (paper-based for now)

- **Core question:** Do the parts compose into one design that fits an alert budget?
- **Content:** the design method: threat-to-signal map (M1) → schema and entities (M1) → features and baselines (M2) → detector set and fusion (M3) → peer groups (M4) → representation and retrieval (M5) → triage model (M6) → evaluation, budget, drift (M7) → one **course-level tradeoff ledger** collecting every module's entries and a **failure-mode coverage table** (F1-F15). Introduces no new claim and no new stack piece.
- **Domain:** the spine dataset end to end.
- **Owns:** composition only; the course-level ledger.
- **Stack at a glance:** all four, by reference.
- **Alert budget:** the whole pipeline's daily alert count against the staffing assumption, summed from each stage's stated cost.
- **Exercise (the capstone):** produce the **design document** for the spine dataset: one page per stage, the ledger, the F1-F15 coverage table, the alert-budget sum. The lab version is deferred.

---

## 7. Cross-cutting threads (exactly three)

The skill's "`<Stack>` at a glance" thread is **replaced** by a per-module **Stack at a glance** block naming which of the four pieces the module uses (section 9). The three threads are:

### 7.1 Failure modes: coded taxonomy

Defined here; every module maps back to it with the codes. One owner each; other modules cite the code, not a new description.

| Code | Failure mode | One-line definition | Owner |
|---|---|---|---|
| F1 | Identity fragmentation | One person or machine appears as several entities, or several as one, so baselines describe the wrong thing | M1 |
| F2 | Time leakage | Information from after the prediction time reaches a feature, baseline or split | M1 |
| F3 | Integration skew | Differences in schema, semantics, time zone or missingness across integrations are read as behaviour | M1 |
| F4 | Contaminated baseline | Attack activity inside the training window is learned as normal | M2 |
| F5 | Cold start | A new entity has no history, so it alerts on everything or on nothing | M2 |
| F6 | Seasonality misread | A daily, weekly or calendar rhythm is flagged as anomalous | M2 |
| F7 | Score read as verdict | An anomaly score or a `contamination` setting is treated as a statement that the activity is malicious | M3 |
| F8 | Wrong comparison population | An entity is compared against peers it does not resemble, or a group too small to be stable | M4 |
| F9 | Representation shortcut | An embedding or autoencoder encodes volume or identifier instead of behaviour, or its space goes stale after retraining | M5 |
| F10 | Label bias | Labels exist only where someone looked or where a red team acted, so the classifier learns the labelling process | M6 |
| F11 | Metric mismatch | A metric that ignores class imbalance or the alert budget is used to judge a detector | M6 |
| F12 | Opaque alert | An alert arrives with nothing an analyst can act on | M6 |
| F13 | Drift | Normal behaviour moves and the baseline or model silently decays | M7 |
| F14 | Budget blow-out | Alert volume exceeds analyst capacity, so real alerts are ignored | M7 |
| F15 | Adaptive evasion | An adversary stays inside the baseline, mimics normal, or poisons the training window deliberately | M7 |

Each module's opening scene ends on one of these, written as "treating X as Y (F#)".

### 7.2 Tradeoff ledger

Every module ends each payload section with an entry of the form **"decision costs X; accepted because Y."** M8 collects them into one course-level table. Entries that rest on a number carry the number's source (section 2.2).

### 7.3 Alert budget

Each module states its cost in **alerts per day** or **analyst-minutes per day**. Notation frozen here:

- `N` = alerts per day the component produces.
- `t` = analyst minutes to triage one alert.
- Daily triage cost: `C = N × t` analyst-minutes per day.
- Analyst capacity: `B = (number of analysts) × (triage minutes each per day)`.
- Largest alert list that fits: `k = floor(B / t)`. This `k` is the one used for **precision@k** in M7.

`W` = entity-windows scored per day, pooled across entity classes (adopted from M3, which uses it to write `N = q × W`). `t` and the staffing numbers are **not known here**. Each module either cites a source for them or states them as `ASSUMED:` in the unsupported bucket and computes by hand. M7 owns the model; earlier modules only state their own `N` and `t`.

---

## 8. Ownership map and bibliography format

### 8.1 Ownership map: one owning module per recurring claim

Other modules cite the owner's key; they do not re-survey. A forward use before the owner is written is a pointer only.

| Recurring claim | Owner | Notes |
|---|---|---|
| Event model, entity model, schema normalisation, entity resolution (F1, F3) | **M1** | |
| Event time vs ingest time, clock skew, as-of join, look-ahead leakage (F2) | **M1** | M6 owns only the *evaluation use* (time-based splits) |
| Threat-to-signal map, ATT&CK vocabulary | **M1** | |
| Dataset descriptions, licences, real vs simulated status | **M1** | Every later module cites M1's dataset keys |
| Privacy and governance of person-level monitoring | **M1** | |
| Behavioural feature families (counts, rarity, novelty, ratios, windows) | **M2** | |
| Robust z / MAD, EWMA, seasonal baselines (F6) | **M2** | |
| Contaminated training window (F4) | **M2** | Distinct from M3's `contamination` parameter |
| Cold start (F5) | **M2** | M7 cites it for retrain after reset |
| Per-entity vs peer-group baseline arithmetic | **M2** | Peer-group *construction* is M4 |
| Isolation Forest; the `contamination` parameter and thresholding | **M3** | |
| LOF, kNN distance, one-class SVM, GMM, robust Mahalanobis, PCA reconstruction error | **M3** | |
| Score normalisation and fusion; score is not label (F7) | **M3** | |
| Peer-group construction, stability, minimum size (F8) | **M4** | |
| Mixed-type distance; distance-to-cluster as a score | **M4** | Clustering algorithms themselves: owner's in-repo notes |
| Autoencoder reconstruction error; entity and sequence embeddings (F9) | **M5** | |
| Cosine similarity; approximate nearest neighbours; HNSW; filtered retrieval; Qdrant | **M5** | HNSW is literature-owned; Qdrant is stack-owned |
| Class-imbalance handling; PR-AUC / average precision (F11) | **M6** | |
| Time-based splits and group-aware splits (evaluation use) | **M6** | Mechanism is M1's |
| Calibration | **M6** | |
| Detector scores as supervised features; stacking leakage | **M6** | |
| Label sources, label bias (F10) | **M6** | M7 cites it for red-team labels |
| Explanations for analysts (F12) | **M6** | |
| Precision@k protocol; the alert-budget model (F14) | **M7** | |
| Injected-attack replay; red-team label use for evaluation | **M7** | |
| Drift monitors; retraining policy (F13) | **M7** | |
| Adaptive evasion and deliberate baseline poisoning (F15) | **M7** | Accidental contamination is M2's |
| Composition, course-level ledger, failure-mode coverage | **M8** | No new claims |

Rule: a module that needs an owned claim writes the claim's key inline and lists it under `Owned elsewhere` in its Sources (8.3), instead of re-fetching the paper.

### 8.2 Key style (frozen)

`authorYearTopic`, all lowercase, no separators.

- `author`: first author's surname; for documentation or a dataset page with no personal author, the organisation or project name.
- `year`: the publication year shown on the fetched page; for docs, the year shown on the page, else `nd`.
- `topic`: one word naming the contribution. A collision is resolved by lengthening the topic word, never by a letter suffix.
- Format illustrations only (**not citations, not fetched**): `liu2008isolationforest`, `breunig2000lof`, `malkov2018hnsw`.

Inline citation style: the key in square brackets on the sentence it supports, `[liu2008isolationforest]`; several keys as `[a; b]`.

### 8.3 Sources section order and entry shape (frozen)

Every module's Sources section has these parts **in this order**:

1. **Primary papers**
2. **Datasets**
3. **Docs** (the stack pieces the module uses, each against its own docs)
4. **Owned elsewhere** (key → owning module; counts as an entry in the citation graph)
5. `### Unsupported — this module's own synthesis (no located source)`

Entry shape: one list item, fields in this order:

```markdown
- [<Title>](<abs-page-or-landing-page-url>) — <Full author list>. *<Venue>, <year>.*
  `<key>` · accessed: YYYY-MM-DD · owns: <what this source owns, in one clause>
```

Rules for the fields:

- **title · full author list · venue · link · key · accessed · owns-what**: all seven are mandatory.
- **Full author list**: every author, in the order printed on the page; no "et al.". For a dataset or docs page with no personal authors, the maintaining organisation as printed on the page.
- **Link**: the arXiv **abs** page or the publisher's landing page; **never a bare PDF**. If the published version is paywalled and the preprint is the same paper, link the preprint and tag the venue.
- **Dataset entries** carry two extra tags inside the owns clause: `[real]` or `[simulated]`, and `licence: <as stated on the page>`.
- **accessed**: the date the page was fetched in the run that wrote the entry. An entry not re-fetched on a re-survey keeps its old date and is not claimed verified that pass.
- **Gold standard:** **M3**. Its Sources block, once written and verified, is the shape every later module mirrors. Until then, the shape above is the contract.

### 8.4 Citation rules (frozen)

- **Primary sources.** Cite the paper that introduced the claim, not a survey that repeats it. A survey may point you to the owner.
- **A link that opens the paper.** The abs or landing page, so the reader can check title, authors, year and identifier.
- **Fetch gate.** Every source a module cites must have been **fetched in the run that cites it**. Recalled citations are the failure this gate exists to catch. The Verification note records how many sources the pass fetched.
- **A term the literature may not own.** If the module coins a word, the entry's note says so, and the concept is cited under the field's own name.
- **Your own synthesis.** Anything no fetched page supports goes under `### Unsupported — this module's own synthesis (no located source)`, never attached to a nearest-topic paper. This includes every `ASSUMED:` magnitude (section 2.2) and every hand-computed illustration's premises.
- **Exempt from citation:** the opening scene, the invented worked-example framing, and the design exercise. Payload prose, tables and ledger entries are **not** exempt.
- **Where the literature disagrees** goes immediately before Sources: what the module says, what the sources say (quoted, not paraphrased), what to change. Omit the section only when the literature is unanimous.
- **Per-module bibliographies.** Entries stay local to the module; only the key style is course-wide.
- **Deferral.** Only references that carry no framing may be deferred to the course-wide sweep (Step 11), and the module records how many and which. A module deferring more than a handful is not `verified`.
- **Authoring failure modes to watch:** the near-miss identifier, the merged citation, the borrowed authority, the plausible paraphrase, the orphan entry and the dangling citation.

---

## 9. The module anatomy (frozen)

Every module README is this skeleton, same blocks, same order, same form. Modules are `modules/NN-slug/README.md`.

```markdown
# M# · <Topic>

> **Module question:** <the one question this module answers>
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** <DuckDB | scikit-learn | PyTorch | Qdrant, from section 2.1>
> **Domain spine:** <this module's slice of the spine; every dataset tagged [real] or [simulated]>

## Contents
1. [Opening scene: <title>](#<anchor>)
2. [The thought chain](#the-thought-chain)
3. [<Payload section>](#<anchor>)   <one line per payload section, in order>
...
n. [Worked example: <title>](#<anchor>)
n+1. [Design exercise](#design-exercise)
n+2. [Where the literature disagrees](#where-the-literature-disagrees)   <omit with the section>
n+3. [Sources](#sources)

---

## Opening scene: <a narrative that ends on the failure this module prevents>
<3-6 short paragraphs.>

> **Failure mode (the module in one line):** treating <X> as <Y> (F#), not "the model was wrong".

---

## The thought chain
**Root thought.** <2-4 plain sentences: the question the previous module left open, or the
natural next question, that makes THIS module necessary.>
**The tree.** <One line per payload section: "we now have X, but X breaks when Y, so we need Z
(section name)", each naming its spine beat.>

---

## <Payload section: titled as the plain question it answers, or a plain statement of it>
<Opens with the question in plain words before any notation. Prose + a table + a mermaid
diagram where shape matters. Maths comes from a chain of small motivated steps with a tiny
numeric case before the general form; statistics defined with an equation, no textbook
derivation. Code examples inline or in `code/`; no labs. Every number is cited or a labelled
hand-computed illustration (section 2.2).>

> **Spine:** <1-3 sentences at the end of each concept: where it lives in the spine, which
> number, which decision it changes. Omit where the prose already ties it in clearly.>
> **Interview probe (Derive|Implement|Defend):** <question answerable from this module's own
> text>. *Follow-up:* <escalating probe>.
> **Stack at a glance:** <the piece's primitive here, verified against that piece's own docs (Step 4)>
> **Tradeoff (the ledger entry):** <decision> costs <cost>; accepted because <reason>.
> **Alert budget:** <this component's N and t, and C = N x t, in alerts or analyst-minutes per day>

---

## Worked example: <the spine, made concrete>
<Real data. Dataset tagged [real] or [simulated]. No synthetic data engineered to fit a claim.>

---

## Design exercise
> *Paper-based. Think, then write.*
**Task.** <decision-forcing task: an ADR, a schema, a budget>
1. ... 2. ... 3. ...
**Why this exercise matters.** <one paragraph>

---

## Where the literature disagrees
- **<claim>**: what this module says; what the sources say, quoted; what to change.   <omit when unanimous>

---

## Sources
### Primary papers
### Datasets
### Docs
### Owned elsewhere
### Unsupported — this module's own synthesis (no located source)

---

**Verification note:** <sources fetched this pass + Step 7 and Step 8 rounds + residual findings accepted>

**Next module:** [M## · <title>](../NN-slug/README.md): <one line>
```

The `Stack at a glance` block names only the pieces the module uses; a module on a stack piece it does not own cites the owner's module.

### 9.1 Anatomy rules added with the simplification pass

- **Contents.** A hyperlinked list of every `##` section, directly under the header block. Each link is the GitHub heading anchor of that section (lowercase, punctuation other than `-` removed, spaces to `-`). A check script resolves every link; a module with a dangling anchor is not `written`.
- **Thought chain.** Every module has `## The thought chain` right after the opening scene: the root thought, then one line per payload section. It is narrative (exempt from citation); any factual claim inside it is not.
- **Interview probes live inline**, at the concept that births them, never in a separate section. They are questions, not answers; each must be answerable from the module's own text. A question that belongs to another module (section 8.1) is listed in the hand-back, not added.
- **Spine marker** is `> **Spine:**`.
- **Process order for each module** (decided with the owner on 2026-12-14): draft the module (Steps 4 to 6) -> simplification pass (`coursework-simplify`) -> literature survey (Step 7) -> memory-less verifier rounds (Step 8). The simplification pass rewrites prose, so the survey and the verifier run on the **final** text, which is what makes a `verified` status true.

---

## 10. Out of scope

- Security-operations engineering: SIEM administration, detection-rule writing (signature rules), response automation, threat-intelligence feeds.
- Streaming and ingestion infrastructure; Spark scale-up (pointer to `pyspark-coursework`).
- Graph neural networks and other graph ML (section 5.1, item 5).
- LLM-based analysis or any external model provider (backends: NONE).
- A survey of User and Entity Behavior Analytics vendor products.
- Legal analysis of employee monitoring (M1 treats privacy as a design constraint only).
- Fine-tuning or training large models.
- Labs and measured results (deferred; section 2.2).

---

## 11. External sources the course reuses

Reuse means **link and cite as an in-repo source, do not re-teach**. These live in the owner's **other** repositories, not this one. Each path below was checked to exist locally on 2026-12-14. The GitHub URLs are **derived from each repo's `git remote`, not fetched**; whether the repos are public and the branch name is current is unchecked.

**Machine-Learning-Concepts** (local: `/Users/aprabhak/Documents/my_github/Machine-Learning-Concepts/src/`; GitHub base: `https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/`, remote `akshayDev17/Machine-Learning-Concepts`)

| Topic | Path under `src/` | Used by |
|---|---|---|
| Baseline window, cold start, drift, retrain | [`Unsupervised Learning/lab/01-kmeans/first_go_live_scenarios.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/first_go_live_scenarios.md) | M2, M4, M7 |
| Production k-means | [`Unsupervised Learning/lab/01-kmeans/kmeans_in_production.ipynb`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/kmeans_in_production.ipynb) | M2, M4, M7 |
| DBSCAN (noise; no predict) | [`Unsupervised Learning/lab/03-dbscan/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/03-dbscan/README.md) | M3, M4 |
| OPTICS and HDBSCAN | [`Unsupervised Learning/lab/04-optics-hdbscan/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/04-optics-hdbscan/README.md) | M4 |
| Clustering overview | [`Unsupervised Learning/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/README.md) | M4 |
| Random forest (the "Out" note on isolation forests) | [`Ensemble Learning/03-random-forest/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/03-random-forest/README.md) | M3, M6 |
| Gradient boosting; XGBoost | [`Ensemble Learning/05-gradient-boosting/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/05-gradient-boosting/README.md), [`Ensemble Learning/06-xgboost/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/06-xgboost/README.md) | M6 |
| Imbalanced classification | [`imbalanced-classification/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/imbalanced-classification/README.md) | M6, M7 |
| Dataset shift | [`dataset_shift/main.ipynb`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/dataset_shift/main.ipynb) | M2, M6, M7 |
| Outliers | [`handling-outliers.ipynb`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/handling-outliers.ipynb) | M1, M2 |
| Interpreting models | [`interpret-ml-models/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/interpret-ml-models/README.md) | M6 |
| PCA | [`PCA/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/PCA/README.md) | M3, M5 |
| Feature engineering | [`Feature-Eng/README.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Feature-Eng/README.md) | M1, M2, M4 |
| ROC / AUC | `auc_roc/auc_roc.ipynb` (notebook; link by path) | M6 |

**Sibling courseworks (pointers only, not taught)**

| Course | Local path | GitHub (from `git remote`, not fetched) | Note |
|---|---|---|---|
| `pyspark-coursework` | `/Users/aprabhak/Documents/my_github/pyspark-coursework` | `https://github.com/My-Courseworks/pyspark-coursework` | The brief gave the path as `.../My-Courseworks/pyspark-coursework`; that path does **not** exist. The course is a sibling of `My-Courseworks`, not inside it. Spark scale-up pointer from M1/M2. |
| `bigquery-sql-revision` | `/Users/aprabhak/Documents/my_github/My-Courseworks/bigquery-sql-revision` | `https://github.com/My-Courseworks/bigquery-revision` | The remote's repository name differs from the folder name. SQL window and as-of patterns pointer from M1/M2. |
| `Harness-Engineering` | `/Users/aprabhak/Documents/my_github/My-Courseworks/Harness-Engineering` | not recorded | Format precedent only; not a content source. |

---

## 12. Writing conventions

- **Real data over synthetic** whenever data is used. No synthetic data engineered to fit a claim. The simulated dataset is always labelled `[simulated]`.
- **Argue from intuition plus cited numbers.** Define each statistic with an equation, with no textbook derivation.
- **Flat and plain.** No speculative abstraction, no wrapper layers; one concept per payload section.
- **Vividness:** each module opens with a concrete scene ending on one failure mode (F#), uses tables and Mermaid where shape matters, and ends with a decision-forcing exercise.
- **Code:** Python, only inside the four stack pieces; examples illustrate a concept and are not labs. Examples that need a number from a run show no output (labs deferred).
- **Exercises:** each forces a decision (an ADR, a schema, a budget), never recall.
- **Forward references** are pointers and carry no claim.
- **Authorship:** no AI co-author line appears anywhere in the course or its commits.

---

## 13. Repo structure

```
User-Entity-Behavior-Analytics-ML/
├── syllabus.md                      this blueprint (the map)
├── README.md                        landing page
├── modules/                         one folder per module, created as each is written
│   ├── 01-ueba-problem-and-data/README.md                  (planned; optional code/)
│   ├── 02-baselines-statistical-detection/README.md
│   ├── 03-unsupervised-anomaly-detectors/README.md         (gold-standard bibliography)
│   ├── 04-peer-groups/README.md
│   ├── 05-representations-embeddings-retrieval/README.md
│   ├── 06-supervised-triage/README.md
│   ├── 07-evaluation-and-drift/README.md
│   └── 08-capstone/README.md
├── discussions/                     captured Q&A and deep-dives (Step 9)
└── tmp/                             Step 8 verifier dumps; working space, git-ignored, never a deliverable
```

- `modules/` and `discussions/` exist now as empty placeholders (a `.gitkeep` each). Module folders and READMEs do **not** exist yet.
- The paths in the tree are not hyperlinks on purpose: planned modules have no file, and a link to a missing file would be a dangling cross-reference. Links are added when each module is written.
- Add `tmp/` to `.gitignore` when Step 8 begins.
- A module is a single `README.md`; it may carry a `code/` folder for illustrative code. No `lab/` folders until the lab phase.

---

## 14. Decisions and open items

**Decisions frozen in this stage:** everything in sections 2 to 9.

**Open and unverified (carried forward):**

| Item | Resolved at |
|---|---|
| Every scikit-learn, PyTorch, Qdrant and DuckDB claim (including the Qdrant rationale and the scikit-learn 1.9.1 pin) | Step 4 |
| LANL and CERT: licence, size, availability, schema, label coverage, whether email/web and account types are present | Dataset fetch, Step 7 (datasets part of Sources) |
| Whether the GitHub URLs in section 11 are public and current | First link check, Step 10 or 11 |
| Every literature claim in every module | Step 7, per module |
| Whether M5 must be split | Writing stage (section 5.1, item 4) |
| Whether DuckDB stays (assistant's addition) | Owner's decision, any time |
| Triage-time `t` and staffing assumptions for the alert budget | Cited at Step 7, or `ASSUMED:` |
| Cross-module reconciliation found by M8 (course-wide pass, not done): (1) `W` is 1,000 in M1 and M4's group-size arithmetic but 10,000 in M2, M3, M6, M7, and M1 fixes `q` = 0.01; (2) `N` means a component's flagged count in M2 to M4 but the list length `k` in M7 (with `N_raw` for the pre-cut count) and `N_A` in M6; (3) M6 needs a first-stage alerted set of about 118 windows a day while M3 and M7 calibrate the cut to about `k` = 48; (4) the unit is called entity-day, entity-window or window; (5) M2 counts the scored entity inside its peer group, M4 leaves it out; (6) analyst minutes outside the queue: M5 states 138 a day without a source, M6 staffs extra reads outside `B`, M7 draws its shadow sample from `B`; (7) the same paper is keyed twice (`alahmadi2022alarms` in M7, `alahmadi2022falsepositives` in M6) and `scikitlearn2026robustscaler` is an entry in both M2 and M3; (8) no module defines how M2's per-entity z and M4's group score feed M3's pooled fusion | Course-wide sweep (Step 11), owner's decision |
| Verification depth: M3 four verifier rounds; M1, M2, M4, M5, M6, M7 one round each with its fixes not re-audited; M8 none. No module is `verified`. | Further rounds, owner's decision |

Nothing in this blueprint has been verified against a fetched source.
