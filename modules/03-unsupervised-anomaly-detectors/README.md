# M3 · Unsupervised anomaly detectors

> **Module question:** Which detector for which data shape, and what is a score worth?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** scikit-learn (pinned 1.9.1; API claims are read from the 1.9.1 documentation and source, see [Docs](#docs) and the Verification note)
> **Domain spine:** one entity-window feature table (a table design, not a dataset claim) from the primary spine, LANL `[real]`. Dataset facts are a pointer to M1. The CERT insider-threat family `[simulated]` is not used in this module. No number below is read off LANL: each is cited, hand-computed in the text, or marked `ASSUMED:`, except the opening scene's invented numbers and the exercise's invented sizes (both listed in Unsupported).

## Contents

Section numbers cited in the text are the numbers in this list.

1. [Opening scene: the list that looked like a verdict](#opening-scene-the-list-that-looked-like-a-verdict)
2. [The thought chain](#the-thought-chain)
3. [What table do the detectors score, and why must it be scaled?](#what-table-do-the-detectors-score-and-why-must-it-be-scaled)
4. [What does a detector return, and what do its methods mean?](#what-does-a-detector-return-and-what-do-its-methods-mean)
5. [Can random cuts measure abnormality? Isolation Forest](#can-random-cuts-measure-abnormality-isolation-forest)
6. [What if density varies? kNN distance and Local Outlier Factor](#what-if-density-varies-knn-distance-and-local-outlier-factor)
7. [Can DBSCAN noise serve as a score?](#can-dbscan-noise-serve-as-a-score)
8. [What does a one-class SVM draw around the data?](#what-does-a-one-class-svm-draw-around-the-data)
9. [What if features move together? Robust Mahalanobis distance](#what-if-features-move-together-robust-mahalanobis-distance)
10. [What if normal has several modes? Gaussian mixture likelihood](#what-if-normal-has-several-modes-gaussian-mixture-likelihood)
11. [What if normal lives on a flat sheet? PCA reconstruction error](#what-if-normal-lives-on-a-flat-sheet-pca-reconstruction-error)
12. [Which detector for which data shape, and where does each break?](#which-detector-for-which-data-shape-and-where-does-each-break)
13. [What does the contamination parameter set?](#what-does-the-contamination-parameter-set)
14. [Is an anomaly score a verdict?](#is-an-anomaly-score-a-verdict)
15. [How do scores from several detectors combine?](#how-do-scores-from-several-detectors-combine)
16. [Worked example: seven detectors on one day, two in the queue](#worked-example-seven-detectors-on-one-day-two-in-the-queue)
17. [Design exercise](#design-exercise)
18. [Where the literature disagrees](#where-the-literature-disagrees)
19. [Sources](#sources)

> **Terms and codes used before their sections** (forward references, no claim). Batch mode, reference mode, fit window, calibration window: section 4. Exchangeability: section 13. Failure codes (syllabus 7.1): F2 time leakage (information from after the prediction time reaches a feature, baseline or split); F4 contaminated baseline (attack activity in the training window is learned as normal); F6 seasonality misread (a rhythm is flagged); F7 score read as verdict; F8 wrong comparison population; F12 opaque alert (nothing an analyst can act on); F14 budget blow-out (alerts exceed analyst capacity). Modules: M1 data, M2 baselines, M4 peer groups, M5 representations, M6 supervised triage, M7 evaluation and drift.

---

## Opening scene: the list that looked like a verdict

*An illustrative scene: every number in it is invented. Its 10,000 windows are the same assumed `W` that section 13 reuses; the scene is not evidence for it.*

The pilot was three weeks old when the team switched the detector on for real. Every night an Isolation Forest read one row per entity per day, a user, a host or a service account, and wrote the lowest-scoring one percent to a queue. Nobody had labels, so the one percent was a guess that sounded fair. The dashboard column was titled "threat score" and the queue ran lowest score first; the title is the problem, because it called rarity a threat.

Monday morning the top of the queue was a backup service account that moves a great deal of data at 02:00 every night. Second was a laptop in its first week, with no history and a lot of firsts. Third was an administrator running the quarterly patch cycle. The analyst closed forty alerts before lunch, each with the same note: expected activity.

By Wednesday the queue had become wallpaper. A user account whose row was ordinary in every column (it had signed in to four servers, none unusual alone) sat at rank 700 of 10,000 windows, counting from the most abnormal by the forest's score in that night's batch. The cut flagged only the 100 most abnormal, so the account fell 600 places short of the queue; it later turned out to be compromised. The postmortem said "the model was wrong". It was not. The model had done exactly what it was built to do: it ranked rows by how easily random cuts could separate them from the rest. The team had read "easy to separate" as "malicious", read the cut-off as a statement about how many attackers exist, and never asked what an alert costs.

> **Failure mode (the module in one line):** treating an anomaly score as a verdict (F7), not "the model was wrong".

---

## The thought chain

**Root thought.** A detector that scores one column at a time cannot see a *combination*: each column ordinary, the pair impossible. Nor does it hand an analyst one ranked list. So we need detectors that score the whole row. And because the opening scene shows what happens when their output is read as a verdict, we also need to know what that output is worth: what it measures, which threshold it takes, and how many alerts per day the threshold costs. (M2, Baselines and statistical detection, is the planned module before this one in the course order; it is written after this module, so it is a pointer only.)

**The tree.**
- Before any detector, we need the object it scores: one row per entity-window. Column units change which rows look odd, so we need the **table and its scaling** (section 3, beat: logon counts next to a failure ratio).
- Score, sign convention and threshold knob differ by estimator, and a detector is fitted on the day's own batch or on an earlier window, so we need the **contract** and the two modes (section 4, beat: what `predict` means on an entity-day).
- A whole-row score without distances: **Isolation Forest** (section 5, beat: the backup account at rank 1).
- A single global density breaks when groups differ, so we need a **local** score: kNN distance and **LOF** (section 6, beat: dense workstation users beside sparse administrators).
- A tempting free score, DBSCAN's noise label, is not one (section 7).
- A frontier around a vetted-clean fit window: **one-class SVM** (section 8).
- Correlated features, where each column is ordinary and the pair is not: **robust Mahalanobis** (section 9, beat: logons and distinct hosts moving together). Several habits, each its own ellipse: **GMM** (section 10). A flat sheet of normal: **PCA reconstruction** (section 11).
- Every one of these breaks somewhere, so we need a **failure map and a choice by data shape** (section 12).
- Every one needs a threshold, and `contamination` is a threshold in disguise, so we need what it sets and what alerts per day it implies (section 13).
- A score that clears the threshold is still not a verdict (section 14, F7: score read as verdict), and seven scores on seven scales cannot be averaged raw, so we need **normalisation and fusion** (section 15).
- Then one day of the spine: all seven detectors demonstrated on one table, and the decision which of them the queue runs (section 16).

---

## What table do the detectors score, and why must it be scaled?

*Plain question: what exactly is a "row", and why do the units of the columns change which rows look odd?*

One row is one **entity-window**: an entity (user, host, service account), a window (one day throughout this module), and numbers describing what the entity did in it. Feature families belong to M2 and the as-of mechanics of building them to M1 (pointers, no claim about their content); this module only consumes the table. Scope: a row exists only for an entity with activity that day (any logon, process, flow or DNS record), so `W` varies day to day and is held constant as an assumption (section 13); a day is a fixed UTC day; missing values are out of scope.

> **Notation, defined once** (later sections use these and do not redefine them). The fit table has `n` rows (entity-windows; never the rows per tree) and `p` columns; in batch mode it is the day's own table. Alert budget (the syllabus's notation): `W` entity-windows scored per day, pooled across entity classes (users, hosts, service accounts); `N` alerts per day; `t` analyst minutes to triage one alert; `C = N x t` the daily triage cost; `B` the analysts' triage minutes per day; `k = floor(B / t)` the alerts they can triage in a day, which is the length of the day's whole queue; `q_max = k / W` (section 13). One alert is one flagged window: no de-duplication of an entity flagged on consecutive days or by several detectors, so a queue of `k` can hold several rows of one entity (assumed; the effect on `t` and `k` is not modelled). `q` is the fraction of windows a threshold is set to flag (the `contamination` value, or the tail share of a percentile cut), so in batch mode `N = q x W`; in reference mode `N / W` equals `q` only under exchangeability. Scores are continuous with no ties, except where the text says otherwise. `tau_mean` and `tau_max` are the cuts on a fused percentile under the mean and max rules (section 15). Batch mode, reference mode, fit window and calibration window are defined in section 4, exchangeability in section 13. Detector symbols: `m` the number of neighbours in kNN and LOF (the literature's `k`, renamed because `k` is the alert list; scikit-learn's name is `n_neighbors`), `d_m(x)` the kNN distance to the `m`-th neighbour, `r` the kept PCA components, `j` a mixture component with weight `w_j`, `psi` the rows per isolation tree, `h(x)` an isolation path length, `n_core` the rows in the MCD core (the review's `h`), `corr` a correlation, `mah2` a squared Mahalanobis distance.

The design used throughout:

| Column | Role | Example meaning | Detector impact |
|---|---|---|---|
| `entity_id`, `entity_type`, `window_start` | key (never a feature) | which entity, which day | none; keep out of the score |
| `n_logons` | count, heavy-tailed | authentications in the window | scale-sensitive; `log1p` likely |
| `n_distinct_dest_hosts` | distinct count | breadth of reach | assumed to track `n_logons` |
| `frac_failed` | ratio in [0, 1] | failed over total; set to 0 when a window has zero logons (assumed convention) | tiny range next to counts |
| `n_new_dest_hosts` | novelty | hosts never seen for this entity before | construction: M2 (pointer) |
| `log_bytes_out` | transformed count | volume sent | `log1p` of bytes, applied when the table is built |
| `n_distinct_dns_names` | distinct count | DNS breadth | assumed to track volume |
| `dominant_logon_type` | categorical | most frequent logon type | none of the estimators here takes it as-is (section 12) |

Which of these fields LANL supplies is M1's (pointer); the relations marked "assumed" are premises of this table design, not facts about LANL. Counts that can be zero take `log1p` = ln(1 + x), which maps 0 to 0; plain ln is undefined there. Which columns: `log1p` the four count columns (`n_logons`, `n_distinct_dest_hosts`, `n_new_dest_hosts`, `n_distinct_dns_names`; assumed heavy-tailed); `log_bytes_out` is already log1p'd when the table is built and is not transformed again; `frac_failed` is a ratio and stays as it is.

**Assumption: rows are not independent.** One entity contributes one row per day, so the table holds many rows per entity. For kNN and LOF a row's nearest neighbours are then often the same entity's other days, a comparison with itself; percentiles, the contamination percentile and the `n` rules (section 9) also treat rows as independent draws (own reasoning). This module scores the pooled table and keeps the problem visible; per-entity baselines are M2's, peer groups M4's (pointers only).

**Why scale.** A distance (Euclidean in every hand example here) asks how far apart two rows are, by adding up each column's squared difference. A kernel (a similarity that falls off with distance) does the same inside. So a column with a wide numeric range wins the sum, whatever it means.

*Hand-computed illustration (not measured).* Two windows differ by 10 logons and by 0.5 in `frac_failed`. Raw Euclidean distance: sqrt(10^2 + 0.5^2) = sqrt(100.25), and the ratio contributes 0.25 of 100.25, about 0.25 percent of the squared distance. Divide each column by an assumed interquartile range (IQR_logons = 20, IQR_failed = 0.1): the differences become 0.5 and 5, and the squared distance is 0.25 + 25 = 25.25, of which the ratio now carries about 99 percent. Scaling did not remove a bias, it **chose** one: the column units are a modelling decision. (The illustration scales raw counts to show the unit effect; the pipeline applies `log1p` before scaling, section 16.)

The docs support the motive. `StandardScaler` removes the mean and divides by the standard deviation and warns that if a feature "has a variance that is orders of magnitude larger than others, it might dominate the objective function", naming the RBF kernel [scikitlearn2026standardscaler]. `RobustScaler` removes the median and scales by the interquartile range, "statistics that are robust to outliers" [scikitlearn2026robustscaler]. A column whose IQR is zero (a mostly-zero count column) gets scale 1 in the 1.9.1 source, so it is centred on its median but not scaled, and a distance on it then reflects that column's raw units [scikitlearn2026datasource]. `OneClassSVM`'s default `gamma='scale'` is `1 / (n_features * X.var())` [scikitlearn2026ocsvm]: one number computed over the whole array, so one wide column inflates the variance and shrinks `gamma` for every column (section 8 says what `gamma` does).

Rule of thumb: anything built on distances or on raw variance cares about units; anything that cuts one column at a time does not care about a *linear* rescale, and neither does a Mahalanobis distance, *provided* its location and scatter estimator is affine equivariant (assumed for `MinCovDet`, listed under Unsupported; every such statement about MCD in this module carries that condition). A full-covariance mixture divides by its own covariances too, but its fit is not exactly unit-free (table below). PCA fits a covariance but does not divide by it, so it does care. A nonlinear transform such as a log changes what every detector sees.

| Detector | Changes with feature units? | Why |
|---|---|---|
| kNN distance, LOF, one-class SVM (RBF) | yes | built on distances |
| PCA reconstruction | yes | directions of largest raw variance dominate |
| Isolation Forest | per-feature linear rescale: no; monotone nonlinear transform (log): yes | split value is drawn between the feature's min and max, so a linear rescale leaves the split distribution unchanged [scikitlearn2026outlier; liu2008isolationforest]; a log reshapes it (section 5) |
| Mahalanobis | linear rescale: no, given the assumption above | the covariance absorbs the units (section 9; own reasoning, see Unsupported) |
| Full-covariance GMM | the ranking: approximately unchanged, not guaranteed; the log-likelihood value: yes | `reg_covar` is an absolute number added to the diagonal and the default initialisation is k-means (Euclidean) [scikitlearn2026gmm], so a rescale can change the fit and the ranking with it; the density value shifts by the log of the scaling Jacobian (a change-of-variables fact, not cited), so an absolute threshold on it does not survive a rescale (own) |

**The scaler is part of the model.** Its median and IQR are learned from the fit window (section 4). Fitted on a contaminated window it inherits the contamination (F4, contaminated baseline) before any detector sees a row; a linear rescale is a no-op for Isolation Forest, and for MCD under the assumption above (table above), so for them this concern does not arise.

> **Interview probe (Defend):** A colleague says "scaling is just preprocessing, it cannot change which entity is most anomalous". Give a case from the table above where it does, and a case where it provably does not. *Follow-up:* the scaler is fitted on a week that contained an intrusion; where does the damage show up?

> **Spine:** `frac_failed` stays inside [0, 1] while counts are unbounded. Without a scaling decision a kNN, LOF or one-class SVM detector on this table is nearly a logon-count detector.

> **Stack at a glance:** `RobustScaler` (median and IQR, `quantile_range=(25.0, 75.0)` by default) and `StandardScaler` learn their statistics on `fit` and reuse them in `transform` [scikitlearn2026robustscaler; scikitlearn2026standardscaler].

> **Tradeoff (the ledger entry):** a robust scaler costs the calm of a bounded range: scaled by the IQR, a heavy-tailed column keeps its extremes far out, and a zero-IQR column is left unscaled; accepted because a mean-and-variance scaler fitted on dirty data inflates the standard deviation and shrinks exactly the outliers we are hunting (own reasoning).

> **Alert budget:** scaling does not change `W` (windows scored per day) but it changes which windows rank first, so it changes who gets triaged at fixed `N`.

---

## What does a detector return, and what do its methods mean?

*Plain question: when I call `predict`, `score_samples` or `decision_function` on an entity-day, what did I just ask?*

scikit-learn splits unsupervised anomaly detection into two situations [scikitlearn2026outlier]:

| | Outlier detection | Novelty detection |
|---|---|---|
| Training data | contains outliers, "observations that are far from the others" | not polluted by outliers |
| What the estimators assume | outliers sit in low-density regions and "cannot form a dense cluster" | novelties "can form a dense cluster as long as they are in a low density region of the training data" |
| User-facing shape | fit on the batch, label that same batch | fit on a clean earlier window, score new data |

The assumptions row matters for security. A campaign that touches many entities in the same unusual way is a dense cluster of its own. A detector fitted on the day's batch can read it as normal; a detector fitted on a vetted earlier window reads it as new.

> **Terms used from here on (this module's own, used instead of the looser "outlier mode" and "novelty mode").**
> - **Batch mode:** fit on a table and label that same table (`fit_predict`); that table is the fit window. The day's own batch decides what "far from the others" means. The docs' outlier detection is batch mode.
> - **Reference mode:** fit on an earlier **fit window** (the rows the scaler and the detector are trained on), then score later days. The fit window decides what normal is. The docs' novelty detection is reference mode with an unpolluted fit window.
> - **Fit-window status** is a separate question from the mode: the fit window is *vetted-clean* (no attack activity known in it) or *possibly contaminated* (F4, contaminated baseline); unknown counts as possibly contaminated. Reference mode with a possibly contaminated fit window has no docs name; it is the setting of the production queue in section 16. How a window is vetted without labels is out of scope here (the syllabus assigns F4 to M2 and replay evaluation to M7; pointers only). Fit windows go stale; how often to refit is M7's, and the statements below that `N` drifts hold between refits.
> - **Calibration window:** a later, frozen window, assumed vetted-clean, whose scores define the percentiles of section 15. It is not the fit window: for kNN, LOF and the one-class SVM the fit rows are the model, so their scores on fit rows need not distribute like new rows' scores, and percentiles taken on them need not transfer to new days (own reasoning). The module applies the same rule to every detector. Scenario premise (ASSUMED): the fit window may be contaminated; the calibration window is assumed vetted-clean by a process outside this module (M2's F4, M7's replay). Scored days come after the calibration window and nothing refits between; to "re-freeze" is to pick a new calibration window and refit, at the cadence M7 sets.

For any detector you need three facts: which direction means abnormal, where its threshold lives, and whether it can score rows it was not fitted on. The estimators give different answers [scikitlearn2026outlier; scikitlearn2026iforest; scikitlearn2026lof; scikitlearn2026ocsvm; scikitlearn2026ellipticenvelope; scikitlearn2026gmm]:

| Estimator | Raw score method | Direction | Threshold knob | Labels `predict` returns |
|---|---|---|---|---|
| `IsolationForest` | `score_samples` | lower is more abnormal | `contamination`: `'auto'` or float in (0, 0.5], default `'auto'` | +1 / -1 |
| `LocalOutlierFactor`, `novelty=False` (default) | `negative_outlier_factor_` on the training rows; `fit_predict` only | higher is more normal; inliers near -1 | `contamination`, same form | `fit_predict` only |
| `LocalOutlierFactor`, `novelty=True` | `score_samples` on **new** rows only | lower is more abnormal | `contamination` (section 13) | `predict` on new rows only |
| `OneClassSVM` | `score_samples` (unshifted) | raw score above `offset_` is inlier | none: `nu` in (0, 1], default 0.5 | +1 / -1 |
| `EllipticEnvelope` | `score_samples` (negative squared Mahalanobis) | lower is more abnormal | `contamination` float, default **0.1** | +1 / -1 |
| `GaussianMixture` | `score_samples` (log-likelihood) | higher is more normal | none | `predict` returns **component labels**, not inlier or outlier |

Four building blocks have no ready-made abnormality label, so you compute the score yourself: `MinCovDet.mahalanobis(X)` (squared distance, higher is more abnormal; section 9), `PCA` (`transform` then `inverse_transform`, then take the residual; section 11), `NearestNeighbors.kneighbors` (distances; section 6) and `DBSCAN` (labels only, `-1` marks noise, no `predict`; section 7) [scikitlearn2026mcd; scikitlearn2026pca; scikitlearn2026neighbors; scikitlearn2026dbscan].

The `LocalOutlierFactor` rows are the trap. `novelty=False` (default) is batch mode: only `fit_predict`, on the fitted table. `novelty=True` is the only setting that serves reference mode (fit window, then **new** rows), and it carries the docs' unpolluted-training-set assumption, so LOF in reference mode is as sensitive to a dirty fit window as `OneClassSVM` (own reasoning); with a possibly contaminated fit window LOF is a batch-mode detector.

Where the sections below need one orientation, scores are flipped so that higher means more abnormal; scikit-learn's own conventions are the table above.

The docs state `decision_function = score_samples - offset_` for `IsolationForest`, `OneClassSVM` and `EllipticEnvelope`, and `offset_` is where the threshold lives; for the other estimators in the table see that estimator's docs entry. For `OneClassSVM` and `EllipticEnvelope` this module counts `decision_function < 0` as outside and does not restate their rule for exactly 0 (see that estimator's docs entry). For `IsolationForest` with a float `contamination`, `offset_` is "defined in such a way we obtain the expected number of outliers (samples with decision function < 0) in training" [scikitlearn2026iforest]: a decision value below 0 is an outlier, and exactly 0 (a row on the threshold) is not below 0, so an inlier. Section 13 spells out how.

> **Two meanings of "contamination".** A *contaminated window* (M2, F4) is attack or error activity inside the data a baseline was learned from: a property of your *data*. The `contamination` *parameter* (this module) is the expected outlier fraction an estimator uses to set a threshold on its own score: a property of your *threshold rule*. Setting the second does nothing about the first.

> **Interview probe (Defend):** Many entities will show the same unusual behaviour on the same day. Should you use batch mode (that day's table) or reference mode (an earlier fit window), and what does each choice make invisible? *Follow-up:* which of the two does a one-class SVM or `LocalOutlierFactor(novelty=True)` force on you, and what does it assume about the fit window?

> **Spine:** one row is an entity-day. In batch mode today's batch decides what counts as "far from the others"; in reference mode a vetted fit window of the last month does (a contaminated one lets the attack in). That choice changes which attack shapes are visible at all.

> **Stack at a glance:** scikit-learn exposes labels (+1/-1), a raw score (`score_samples`) and a shifted score (`decision_function`), but not on every estimator and not with one sign convention; the table above is read from the 1.9.1 pages.

> **Tradeoff (the ledger entry):** reference mode with a vetted-clean fit window costs the labour of vetting (out of scope here) and a stale fit window; accepted because batch mode lets a widespread attack define normal.

> **Alert budget:** the mode fixes what `N` can mean. Batch mode flags a fixed fraction of the day whatever happened; reference mode flags whatever falls outside the fit window's frontier (section 13).

---

## Can random cuts measure abnormality? Isolation Forest

*Plain question: can a model that never measures distance or density still say which rows are odd?*

**Intuition.** Pick a feature at random, pick a split value at random between that feature's minimum and maximum (among the rows still in the node), and repeat on each side until a row sits alone. A row far from the rest is cut off in a few steps; a row in the crowd takes many [liu2008isolationforest]. The path length, "averaged over a forest of such random trees, is a measure of normality" [scikitlearn2026outlier].

*Hand-computed illustration (not measured).* One feature, five rows: 1, 2, 3, 4, 100. A split drawn uniformly (the column is treated as continuous) between 1 and 100 cuts 100 off on the first try whenever it lands above 4: probability (100 - 4) / (100 - 1) = 96/99, about 0.97. The row with value 1 is isolated at depth one only if the split lands below 2: probability 1/99, about 0.01. At the first cut the extreme row is 96 times as likely to be isolated (a path length needs the whole tree and is not computed here).

**The score.** We want one number per row that is high when its path is short, and that means the same thing whatever the sample size. Path lengths grow with the number of rows in a tree, so divide the row's average path length `E[h(x)]` by a typical path length `c(psi)` for trees built on `psi` rows: the ratio is 1 for a row as hard to isolate as usual, and below 1 for a row isolated early. Then pass the ratio through `2^(-ratio)`, so a usual row gets 0.5 and ever-shorter paths approach 1. That is the original anomaly score, `s(x, psi) = 2^( -E[h(x)] / c(psi) )`, where `h(x)` is the path length and `c(psi)` the average path length of an unsuccessful binary-search-tree lookup on `psi` points [liu2008isolationforest]. In the paper `c(psi) = 2H(psi - 1) - 2(psi - 1)/psi`, where the harmonic number `H(i)` is estimated by `ln(i) + 0.5772156649` (Euler's constant) [liu2008isolationforest]. scikit-learn 1.9.1 computes `c` with that estimate: `c(psi) = 2(ln(psi - 1) + gamma_E) - 2(psi - 1)/psi` for `psi > 2` (`gamma_E` = 0.5772), `c(2) = 1`, `c(psi) = 0` for `psi <= 1`, and when a leaf still holds several rows the average path length of a tree of that many rows is added to the depth [scikitlearn2026iforestsource; scikitlearn2026iforest].

`score_samples` returns the **negative** of `s`: "opposite of the anomaly score defined in the original paper" [scikitlearn2026iforest], so it lies in (-1, 0), inliers near 0 and outliers near -1 [scikitlearn2026iforest].

*Hand-computed illustration (not measured).* The default `max_samples='auto'` is `min(256, n_samples)` [scikitlearn2026iforest]; 256 is also the paper's default sub-sampling size [liu2008isolationforest]. For `psi = 256`: ln 255 = 5.541, plus 0.577 = 6.118, times 2 = 12.237, minus 2 x 255/256 = 1.992 gives `c(256) = 10.245`. Then:

| Average path length `E[h]` | `E[h] / c` | `s = 2^(-E[h]/c)` | `score_samples = -s` |
|---|---|---|---|
| 4 | 0.390 | 0.763 | -0.763 |
| 8 | 0.781 | 0.582 | -0.582 |
| 10.245 | 1.000 | 0.500 | -0.500 |
| 12 | 1.171 | 0.444 | -0.444 |

`c(psi)` stands in for the path length of a typical row: the paper's calibration, an approximation with no error bound (own reasoning). A row at that length has `s = 0.5`: this module's illustration, not a cut (the paper draws none, see Where the literature disagrees). With `contamination='auto'` the docs set `offset_ = -0.5`, "as the scores of inliers are close to 0 and the scores of outliers are close to -1" [scikitlearn2026iforest]. In the table above, a row slower to isolate than typical (`E[h] > c`) scores above -0.5 and is an inlier, and a row quicker (`E[h] < c`) falls below it and is an outlier. An inlier at `E[h] = 12` scores -0.444, so "close to 0" is the docs' description rather than something this table shows. Each tree is an `ExtraTreeRegressor` of maximum depth `ceil(log2(psi))` [scikitlearn2026outlier] (8 for `psi = 256`), the paper's height limit being the same [liu2008isolationforest]. The table's `E[h]` can exceed that depth because the leaf correction is added to the depth: *hand-computed illustration (not measured)*, a leaf at depth 8 holding 4 rows gives `8 + c(4) = 8 + 1.85 = 9.85`, with `c(4) = 2(ln 3 + 0.5772) - 2 x 3/4 = 1.85`. Whether a typical row reaches 10.245 is not computed.

**What `contamination` does here.** With a float, the source fits the forest first and then sets `offset_` to the `100 x contamination` percentile of the training rows' `score_samples` [scikitlearn2026iforestsource]; the docs say it is "used when fitting to define the threshold on the scores" [scikitlearn2026iforest]. So for the same data and `random_state`, `contamination=0.001` and `0.1` give the same trees and the same ranking; only the cut moves (section 13).

**Why a perfectly normal row can score high.** Four reasons, none of them a bug:
1. **A heavy tail is easy to isolate.** *Hand-computed illustration (not measured):* values 1 to 9 and one row at 60 (a nightly backup, say). The first cut isolates 60 with probability (60 - 9)/(60 - 1) = 51/59 = 0.86. Take `log1p` first (the module's transform): log1p 1 = 0.693, log1p 9 = 2.303, log1p 60 = 4.111, so probability (4.111 - 2.303)/(4.111 - 0.693) = 0.53. The same row and data give 0.86 against 0.53; that probability is a proxy for path length, and the split is uniform in value space, so transforms are modelling decisions here too.
2. **A forced fraction.** A float `contamination` always puts about that fraction below zero, quiet day or not.
3. **Legitimately rare is still rare.** An administrator, a build host, the quarterly patch run: isolated quickly, harmless.
4. **Cuts are axis-parallel and random.** Irrelevant columns dilute the useful ones (the paper reports that iForest suffers from the same "curse of dimensionality" as distance methods [liu2008isolationforest]), and the subsample and the seed move scores row by row; `random_state` fixes them [scikitlearn2026iforest].

**And why an attack can score as normal.** Two ways. (1) The attack is a crowd: the docs' outlier assumption is that outliers "cannot form a dense cluster" [scikitlearn2026outlier], so a campaign hitting many entities the same way is not isolated quickly. The paper calls this masking: a large, dense anomaly cluster lengthens the paths of its own members, and sub-sampling lessens the effect [liu2008isolationforest]. (2) Cuts act on one column at a time, so a row that is extreme in no column is harder to isolate than the end rows, even if the combination is impossible (own reasoning; section 9 is built for that case). *Hand-computed illustration (not measured):* rows `(0,0), (1,1), ..., (10,10)` and `(3,7)`. A first cut on either column leaves `(3,7)` sharing a side with another row (`(3,3)` has the same first value, `(7,7)` the same second), so its first-cut isolation probability is 0, against 1/10 for `(0,0)` (a split below 1 on either column); the first cut is a proxy for path length, not the path length.

> **Interview probe (Defend):** Why can an isolation forest score a perfectly normal row as highly anomalous, and an attack as normal? Give two causes of the first that are not bugs, one preprocessing fix, and one cause of the second. *Follow-up:* the same forest runs on log-transformed counts; which of your causes does that remove?

> **Spine:** the backup account is a heavy-tail row on `log_bytes_out` and `n_logons`; the forest was right that it is easy to isolate and silent on whether that matters. The opening scene's rank-700 user, a row ordinary in every column, is the reverse case, the second way above. The decision this section changes is the feature transform you apply before the forest, not the forest.

> **Stack at a glance:** `IsolationForest(n_estimators=100, max_samples='auto', contamination='auto', max_features=1.0, bootstrap=False, random_state=None, ...)`; `score_samples`, `decision_function`, `offset_`;

> **Tradeoff (the ledger entry):** Isolation Forest costs interpretability (a random-cut path length, not a distance in units an analyst knows) and sensitivity to feature transforms; accepted because it needs no distance metric, handles many columns, and scales to large tables.

> **Alert budget:** `N = q x W` in batch mode (fixed by `contamination = q`, `W` windows per day); in reference mode `N` is the number of new windows with `decision_function < 0`. `t` is the triage time per alert, assumed in section 13 (`ASSUMED:` in Unsupported).

---

## What if density varies? kNN distance and Local Outlier Factor

*Plain question: if normal workstation users are packed tightly and normal administrators are spread thin, how can one detector judge both fairly?*

**kNN distance** is the simplest distance-based score: `d_m(x)`, the distance from `x` to its `m`-th nearest fit row, ranked from largest down [ramaswamy2000outliers]. It is built on `NearestNeighbors.kneighbors`, which returns distances and indices [scikitlearn2026neighbors]. One trap, from the docs: with no `X` argument the query row "is not considered its own neighbor", while for `LocalOutlierFactor` a query row that is also a training row counts itself as its own neighbour [scikitlearn2026neighbors; scikitlearn2026lof]. In the 1.9.1 source the self-removal happens only when `X` is omitted [scikitlearn2026nnsource]. So score training rows with `kneighbors()` and no argument, and score *new* rows by passing them in.

**Local Outlier Factor** compares a row's local density with that of its neighbours: "the average local density of its k-nearest neighbors, and its own local density" [scikitlearn2026outlier]. We want "how sparse am I, compared with the rows around me", in three steps. Sparsity at a row is the typical distance to its neighbours, so its density is the inverse of that (`lrd`). Then compare my density with my neighbours' (`LOF`). A raw distance between two close rows is noisy, so the distance from `a` to `b` is floored at `b`'s own `m`-th-neighbour distance (`reach`): nothing counts as closer to `b` than `b`'s own neighbourhood radius. The definition, as in the paper (Definitions 3 to 7) and as implemented in 1.9.1 [breunig2000lof; scikitlearn2026lofsource]:

```
Nbr_m(a)      the m nearest neighbours of a (a itself excluded)
d_m(b)        distance from b to its m-th nearest neighbour
reach(a, b)   = max( d(a, b), d_m(b) )
lrd(a)        = 1 / mean over b in Nbr_m(a) of reach(a, b)
LOF(a)        = mean over b in Nbr_m(a) of  lrd(b) / lrd(a)
```

The paper's neighbourhood keeps every row tied at the `m`-th distance, so it can hold more than `m` rows; the block above is the version with exactly `m`, and it excludes `a` from its own neighbourhood as the paper does [breunig2000lof]. LOF near 1 means "as dense as my neighbours"; much larger than 1 means "much sparser than my neighbours". scikit-learn reports the negative: "inliers tend to have a LOF score close to 1 (`negative_outlier_factor_` close to -1)" [scikitlearn2026lof].

*Hand-computed illustration (not measured).* One feature (distance is the absolute difference), `m = 2`: a toy value, below the docs' default of 20 and the paper's lower bound of 10, chosen so the arithmetic fits in a paragraph. Dense group at 0, 0.1, 0.2, 0.3, 0.4, 0.5; sparse group at 10, 11, 12, 13, 14, 15; one extra row at 1.2.

For the extra row 1.2: its two nearest are 0.5 (distance 0.7) and 0.4 (0.8), so `d_2(1.2) = 0.8`. `d_2(0.5) = 0.2`, `d_2(0.4) = 0.1`. Reach distances: `max(0.7, 0.2) = 0.7` and `max(0.8, 0.1) = 0.8`; mean 0.75; `lrd(1.2) = 1/0.75 = 1.333`. For 0.5: neighbours 0.4 (0.1) and 0.3 (0.2), `d_2(0.3) = 0.1`, reach `max(0.1, 0.1) = 0.1` and `max(0.2, 0.1) = 0.2`, mean 0.15, `lrd = 6.667`. For 0.4: neighbours 0.3 and 0.5 (both 0.1), reach `max(0.1, 0.1) = 0.1` and `max(0.1, 0.2) = 0.2`, `lrd = 6.667`. So `LOF(1.2) = mean(6.667, 6.667) / 1.333 = 5.0`.

For the sparse-group row 12: neighbours 11 and 13 (both 1), `d_2(11) = d_2(13) = 1`, reach 1 and 1, `lrd(12) = 1`. `lrd(11)`: neighbours 10 (1) and 12 (1), `d_2(10) = 2`, `d_2(12) = 1`, reach 2 and 1, mean 1.5, `lrd = 0.667`. `lrd(13)`: neighbours 12, 14, reach 1 and 1, `lrd = 1`. `LOF(12) = mean(0.667, 1) / 1 = 0.833`.

| Row (5 of the 13) | `d_2` (kNN distance) | LOF |
|---|---|---|
| 0.5 (edge of dense group) | 0.2 | 1.25 |
| 0.2 (inside dense group) | 0.1 | 0.83 |
| 12 (inside sparse group) | 1.0 | 0.83 |
| 10 (edge of sparse group) | 2.0 | 1.25 |
| **1.2 (the real oddity)** | **0.8** | **5.0** |

The other eight rows, computed the same way (rechecked in Python), have LOF 1.25 (rows 0, 0.1, 0.4, 11, 14 and 15) or 0.83 (rows 0.3 and 13), so 5.0 is the largest of all 13. Ranked by kNN distance, the oddity (0.8) sits below six rows of the sparse group (`d_2` at least 1.0): seventh of 13. Ranked by LOF it is first, and the sparse group looks normal. A global distance reads "sparse" as "abnormal"; a local ratio asks "sparse compared with what is around me". The paper makes this argument against the global distance-based outlier of Knorr and Ng [breunig2000lof]; applying it to the `m`-th-neighbour ranking above is this module's own step (see Unsupported). The docs make the same claim: LOF "can perform well even in datasets where abnormal samples have different underlying densities" [scikitlearn2026outlier].

LOF loses when sparse *is* the signal (a whole group much thinner than the rest should be flagged, and LOF calls it normal for its neighbourhood), and when `m` is smaller than a small attack cluster (the cluster then looks like a normal dense neighbourhood [breunig2000lof]).

**Operating it.**
- **`m`.** `n_neighbors` defaults to 20. The docs say it should be larger than the smallest cluster that should be able to hold local outliers and smaller than the number of close-by rows that could be local outliers; that 20 "appears to work well in general"; and that with more than 10 percent outliers it should be larger (35 in their example) [scikitlearn2026outlier]. LOF suits "moderately high dimensional" data [scikitlearn2026outlier]. The paper's own advice differs in form: the LOF of one row changes non-monotonically as `m` grows, so it picks a range of `m` (lower bound at least 10) and ranks each row by its maximum LOF over the range [breunig2000lof]; `LocalOutlierFactor` takes one `n_neighbors` (see Where the literature disagrees).
- **Metric.** `minkowski` with its exponent `p=2` by default (not the column count `p`); `metric='precomputed'` takes a distance matrix [scikitlearn2026lof], which is the hook for a mixed-type distance (M4).
- **Duplicates.** The source adds 1e-10 to guard against dividing by zero "when nb of duplicates > n_neighbors_" [scikitlearn2026lofsource].
- **Threshold.** With a float `contamination`, `offset_` is the matching percentile of `negative_outlier_factor_`; with `'auto'` it is -1.5 [scikitlearn2026lof; scikitlearn2026lofsource].
- **Mode.** For tomorrow's data (reference mode) use `novelty=True`: then `score_samples` or `predict` on new rows only; the docs warn that scoring the training rows in that mode gives wrong results [scikitlearn2026lof], and the setting inherits the unpolluted-training-data assumption (section 4). With `novelty=False` there is only `fit_predict` on the fitted batch.

Both kNN and LOF keep the fit rows: the "model" is the data. On entity-days a row's neighbours are often the same entity's other days (section 3), so read `m` against how many days one entity contributes.

> **Interview probe (Defend):** Why is LOF better than kNN distance when density varies? Use the 13-point example above. *Follow-up:* when would kNN distance be the better choice?

> **Spine:** a dense population of workstation users and a thin population of administrators share one table. Raw kNN distance puts the administrators above the real oddity, as all six sparse-group rows are in the 13-point example; LOF compares each with their own kind. Where an explicit group is available (role, department), per-group fits are the alternative (peer groups are M4's topic, a pointer).

> **Stack at a glance:** `NearestNeighbors(n_neighbors=5, ...).kneighbors(X=None, n_neighbors=None, return_distance=True)`; `LocalOutlierFactor(n_neighbors=20, algorithm='auto', metric='minkowski', p=2, contamination='auto', novelty=False)`; attributes `negative_outlier_factor_`, `offset_`, `n_neighbors_` [scikitlearn2026neighbors; scikitlearn2026lof].

> **Tradeoff (the ledger entry):** LOF costs a stored fit set, a neighbour search per scored row, and a sensitive `m`; accepted because it is the one detector in this module that is native to *varying* density.

> **Alert budget:** same `N = q x W` rule as section 5 when `contamination = q`; the neighbour search is a compute cost, not an analyst cost, so `t` is unchanged.

---

## Can DBSCAN noise serve as a score?

*Plain question: DBSCAN already labels points "noise"; why not use that label as the anomaly flag?*

Because it is a label, not a score, and not on new rows. In the paper, noise is the set of points that belong to no cluster [ester1996dbscan]. `DBSCAN` exposes `fit`, `fit_predict`, `labels_` (with `-1` for noisy samples) and `core_sample_indices_`, and no `predict` [scikitlearn2026dbscan]. Three consequences:
- Noise is **binary** as DBSCAN returns it: there is no ranking inside the noise set, so no budget-sized top-`k` (a ranking needs the construction below).
- A **new** entity-day cannot be labelled without refitting.
- One `eps` means one density; clusters of different density are mis-called: the paper uses global values of `Eps` and `MinPts`, and two clusters of different density that sit close together can be merged into one [ester1996dbscan] (the owner's DBSCAN note, under Owned elsewhere, shows a case where a single `eps` cannot suit both a dense and a sparse blob).

If you do want a density-style score from a DBSCAN fit, the docs expose `components_` ("copy of each core sample found by training"), so the distance from a new row to the nearest core sample is a kNN distance with `m = 1` against the core set. That is this module's own construction, not a scikit-learn feature, and clustering entities into peer groups is the use the syllabus plans for DBSCAN (M4, a pointer).

> **Interview probe (Defend):** Why is DBSCAN not an anomaly scorer, and what is the minimum you would build to score a new entity-day from a fitted DBSCAN? *Follow-up:* why would that still fail on a population with two different densities?

> **Spine:** a DBSCAN run over the entity-window table would hand the queue a set of noise rows with no order and no way to score tomorrow. The decision it changes: use DBSCAN to form groups (M4), not to rank alerts.

> **Stack at a glance:** `DBSCAN(eps=0.5, min_samples=5, metric='euclidean', ...)`: `fit`, `fit_predict`, `labels_`, `core_sample_indices_`, `components_`; no `predict` [scikitlearn2026dbscan].

> **Tradeoff (the ledger entry):** refusing DBSCAN as a scorer costs one cheap free "noise" flag; accepted because a flag without a rank or a new-row path cannot be sized to an alert budget.

> **Alert budget:** `N` is whatever DBSCAN calls noise and cannot be set to a budget; that is the point against it.

---

## What does a one-class SVM draw around the data?

*Plain question: can I learn a frontier around "normal" and call everything outside it abnormal?*

A one-class SVM with an RBF kernel learns a flexible boundary around the fit rows [scikitlearn2026outlier; scholkopf1999novelty]. The picture: each fit row that defines the frontier (a *support vector*) casts a bump of similarity around itself, the RBF kernel `K(x, x') = exp(-gamma ||x - x'||^2)`. *Hand-computed illustration (not measured):* the bump is 1 at distance 0, `exp(-1) = 0.37` where `gamma x distance^2 = 1`, and near 0 far away, so `gamma` sets how far a bump reaches. In the picture the decision value for a row is a weighted sum of the bumps it sits in, minus an offset, so a row whose bumps sum to less than the offset is outside the frontier. The paper finds the frontier by separating the mapped rows from the origin in the kernel's feature space with maximum margin, and writes the Gaussian kernel with a width in place of `gamma` (`gamma` is its inverse) [scholkopf1999novelty]. In scikit-learn, `offset_` "is the opposite of `intercept_`" [scikitlearn2026ocsvm]; nothing more is claimed about how it relates to the paper's.

The knob is **`nu`**, not `contamination`: "an upper bound on the fraction of training errors and a lower bound of the fraction of support vectors" (default 0.5) [scikitlearn2026ocsvm]; the paper's wording is that `nu` is an upper bound on the fraction of outliers and a lower bound on the fraction of support vectors [scholkopf1999novelty]. Read "training errors" as fit rows left outside the frontier: `nu = 0.01` allows at most about 1 percent of them. It bounds a fraction; it does not set a percentile like `contamination` does. `gamma` defaults to `'scale'`, which is `1 / (n_features * X.var())` [scikitlearn2026ocsvm]; the docs note "there exists no exact formula or algorithm to set its bandwidth parameter" [scikitlearn2026outlier], and the paper leaves the choice of kernel width open [scholkopf1999novelty].

The docs' own toy shows the raw scale: `X = [[0], [0.44], [0.45], [0.46], [1]]`, `OneClassSVM(gamma='auto')` predicts `[-1, 1, 1, 1, -1]` and `score_samples` returns `[1.7798, 2.0547, 2.0556, 2.0561, 1.7332]` [scikitlearn2026ocsvm]. The two outliers have *positive* raw scores. The sign of `score_samples` means nothing alone; only the comparison with `offset_` does. The printed labels put `offset_` between 1.7798 and 2.0547 (own derivation from the printed labels).

Use and limits, from the docs: the estimator "is known to be sensitive to outliers and thus does not perform very well for outlier detection", needs "fine-tuning of its hyperparameter nu" if used that way, and its complexity is "at best quadratic in the number of samples"; `SGDOneClassSVM` with a kernel approximation (for example `Nystroem`) "scales linearly with the number of samples" [scikitlearn2026outlier; scikitlearn2026sgdocsvm]. The docs' reading is that it is therefore a **novelty** detector, a reference-mode detector for a clean fit window, not a batch-mode outlier detector. The paper's design is more tolerant: its soft margin "allows for the possibility of outliers" and it was applied to a batch that contained them [scholkopf1999novelty] (see Where the literature disagrees).

> **Interview probe (Defend):** Is `nu` the `contamination` of a one-class SVM? *Follow-up:* the docs' toy gives the two outliers positive `score_samples`; what does that tell you about reading the raw score?

> **Spine:** the fit window is a vetted month of entity-days. A one-class SVM draws a frontier around it, and a new day outside the frontier is "novel". Run the same estimator on the live batch with the attack inside, and, depending on `nu` and the kernel width, it may bend the frontier to include it [scholkopf1999novelty].

> **Stack at a glance:** `OneClassSVM(kernel='rbf', gamma='scale', nu=0.5, ...)`; `score_samples`, `decision_function`, `predict`, `offset_`; `SGDOneClassSVM(nu=0.5, ...)` has `partial_fit` for online use [scikitlearn2026ocsvm; scikitlearn2026sgdocsvm].

> **Tradeoff (the ledger entry):** a one-class SVM costs two parameters to tune with no labels (`nu`, `gamma`) and a quadratic fit; accepted only when a clean fit window exists and the frontier shape matters more than speed.

> **Alert budget:** no `contamination`. In batch mode `nu` is an upper bound on the share of the fitted rows left outside the frontier [scikitlearn2026ocsvm], so `N` is at most about `nu` times the rows fitted (an upper bound, not a target). In reference mode `N` is the number of new windows with `decision_function < 0`, determined by `nu`, `gamma` and the fit window, so it must be *observed* on a replay, not read off a parameter.

---

## What if features move together? Robust Mahalanobis distance

*Plain question: each feature looks ordinary; the combination is impossible. How do I score the combination?*

**Mahalanobis distance.** Start with one feature. A z-score `(x - mu) / sigma` says how many standard deviations away a value is; squared, `mah2 = (x - mu)^2 / sigma^2`. Multiply the whole column by 10 and `mah2` does not move: `(10 (x - mu))^2 / (100 sigma^2)` is the same number. With several features, the variance `sigma^2` becomes a covariance matrix `Sigma` (variances on the diagonal, how pairs move together off it) and dividing becomes multiplying by its inverse: for a row `x` with location `mu`, `mah2(x) = (x - mu)^T Sigma^{-1} (x - mu)` [hubert2017mcd]. In words, distance in units of the data's own spread *and* correlation. So a rescale of any column cancels out: multiply every column by a positive number (`x -> D x`, `D` diagonal) and location becomes `D mu` and covariance `D Sigma D`, so `mah2 = (x - mu)^T D (D Sigma D)^{-1} D (x - mu) = (x - mu)^T Sigma^{-1} (x - mu)`, unchanged. That needs an estimator that commutes with a per-column rescale (`D` diagonal is the only case shown): the sample mean and covariance do (the identity above); `MinCovDet` is assumed to (section 3, Unsupported). Given that, the detector does not need scaling to be fair (a log transform for heavy tails is a different matter, below). In scikit-learn, `mahalanobis(X)` returns the **squared** distances [scikitlearn2026mcd; scikitlearn2026ellipticenvelope]. `Sigma`, and the covariance of the MCD core below, must be invertible (assumed, in exact arithmetic; floating-point conditioning is not addressed; two columns that track each other very closely, such as volume and DNS names, make it nearly singular, and a core of mostly-zero or identical rows can be singular).

*Hand-computed illustration (not measured).* Two standardised features (assumed roughly Gaussian) with correlation `corr = 0.9` (a premise of the hand computation, as in section 11), so `Sigma = [[1, corr], [corr, 1]]`. The inverse of a 2x2 matrix swaps the diagonal, negates the off-diagonal and divides by the determinant `1 - corr^2`, so for a row `(z1, z2)`: `mah2 = (z1^2 - 2 corr z1 z2 + z2^2) / (1 - corr^2)`. The row `(2, 2)` moves with the correlation: `(4 - 7.2 + 4)/0.19 = 0.8/0.19 = 4.2`. The row `(2, -2)` fights it: `(4 + 7.2 + 4)/0.19 = 15.2/0.19 = 80`. A per-feature view gives both rows `|z| = 2` on each column, indistinguishable; the combination is 19 times apart in squared distance (about 4.4 times in `mah`). That is the gap a one-column-at-a-time score leaves open.

**Why a contaminated fit breaks it (masking).** The mean and covariance are not robust: a few attack rows inflate the spread and then look ordinary; the MCD literature calls this the masking effect [hubert2017mcd]. *Hand-computed illustration (not measured):* one feature, values 8, 9, 10, 11, 12 and an attack value 40. Fitting on all six rows: mean 15, population standard deviation 11.25 (ddof = 0 throughout this toy), so the attack's `z = 25/11.25 = 2.22`. Fitting on the five clean rows: mean 10, population standard deviation 1.414, `z = 30/1.414 = 21.2`. The attack hid itself by being in the fit. Read 2.22 as the direction of the effect, not its size: a row in its own fit cannot exceed `z = sqrt(n - 1)` (population sd), 2.236 for `n = 6`.

**Minimum covariance determinant (MCD).** The fix is to fit on a core that the attack cannot stretch. The determinant of a covariance matrix measures how large its ellipse is. Instead of all rows, choose the subset of `n_core` rows (the review's `h`, with `n/2 <= n_core <= n`) whose covariance has the **smallest determinant**, and take location and covariance from that tight core (the raw estimator's covariance is then multiplied by a consistency factor) [hubert2017mcd]. For one feature the determinant is just the variance.

scikit-learn's `MinCovDet` implements the "FastMCD algorithm", with re-weighting and a consistency correction (`reweight_covariance`, `correct_covariance`) [scikitlearn2026mcd]. `support_fraction=None` uses the algorithm's minimum, which the docs print as `(n_samples + n_features + 1) / 2 * n_samples`; as printed that is not a fraction, but the 1.9.1 source is unambiguous: `n_support = min(ceil(0.5 * (n_samples + n_features + 1)), n_samples)` rows [scikitlearn2026mcdsource]. That is `n_core = ceil(0.5 x (n + p + 1))` (the review writes it in brackets, `[(n + p + 1)/2]`, whose rounding this module does not rely on; the source's `ceil` is used), about half the rows, which the MCD literature gives as the most robust choice [hubert2017mcd].

*Hand-computed illustration (not measured).* In the masking example take `n_core = 5` of the 6 rows: a toy value, since this rule gives `ceil(0.5 x (6 + 1 + 1)) = 4` for `n = 6`, `p = 1`, and 5 only keeps the arithmetic of that example. The five clean rows have variance 2 (ddof = 0); any five that include 40 have a far larger one, so the core is the clean five and the attack gets `z = 21.2` (the toy omits the consistency factor and the reweighting step that scikit-learn applies).

So MCD protects against a *minority* of stray rows, meaning fewer than about half of the `n` fit rows; a larger `n_core` buys statistical efficiency at the cost of robustness [hubert2017mcd]. If the attack rows are numerous, or form their own tight cluster, the tight core can be the attack (own reasoning). `MinCovDet` "is to be applied on Gaussian-distributed data, but could still be relevant on data drawn from a unimodal, symmetric distribution", and "is not meant to be used with multi-modal data" [scikitlearn2026mcd]; the review states the model as an elliptically symmetric unimodal distribution [hubert2017mcd].

`EllipticEnvelope` wraps `MinCovDet` into a detector: `contamination` (float, default **0.1**, range (0, 0.5]) sets `offset_` as that percentile of `-dist_` on the training rows [scikitlearn2026ellipticenvelope; scikitlearn2026eesource]. Its `score_samples` is `-mahalanobis(X)`, that is, the **negative squared** distance [scikitlearn2026eesource], on a different zero from `decision_function = score_samples - offset_`, so comparing the two mixes zero points. The docs' Notes warn that robust covariance outlier detection "may break or not perform well in high-dimensional settings" and to keep `n_samples > n_features ** 2` [scikitlearn2026ellipticenvelope]: at 10 features, over 100 rows; at 30 features, over 900. The MCD literature asks for less: the estimator is computable only for `n > 2p`, and `n > 5p` is recommended [hubert2017mcd] (see Where the literature disagrees). `p^2` exceeds `5p` only from `p = 6` on (a tie at 5), so this module's working rule is `n > max(p^2, 5p)`. Here `n` is the rows the covariance is fitted on (section 3 notes entity-days are not independent).

Count features are heavy-tailed, not Gaussian, so apply `log1p` (section 3) before fitting; that reduces the tail but does not make zero-inflated counts Gaussian, and the Gaussian assumption is the price of this detector.

> **Interview probe (Derive):** With correlation 0.9 and standardised features, compute `mah2` for `(2, 2)` and `(2, -2)` and say what a per-feature z-score would have reported.

> **Interview probe (Defend):** Why does Mahalanobis fail when the fit data are contaminated, and what exactly does MCD change? *Follow-up:* name a data shape where MCD still fails.

> **Spine:** `n_logons` and `n_distinct_dest_hosts` rise together on busy days. A user with above-usual logons but below-usual distinct destinations (the `(2, -2)` row of the illustration: `|z| = 2` on each column, `mah2 = 80` on the pair) breaks the pair without being more extreme on either column than the `(2, 2)` row. Fit on a window that contains the intruder and the covariance stretches along the very columns the intruder moved: that is masking.

> **Stack at a glance:** `MinCovDet(support_fraction=None, random_state=None, ...)`: `mahalanobis(X)` (squared), `dist_`, `location_`, `covariance_`, `support_`; `EllipticEnvelope(contamination=0.1, ...)`: `score_samples`, `decision_function`, `predict`, `offset_` [scikitlearn2026mcd; scikitlearn2026ellipticenvelope].

> **Tradeoff (the ledger entry):** robust Mahalanobis costs a Gaussian-and-unimodal assumption and a row count above `max(p^2, 5p)`; accepted because it is the cheapest detector that sees correlated features and gives a distance with an interpretable ellipse.

> **Alert budget:** with `EllipticEnvelope(contamination=q)`, `N = q x W` in batch mode; note its default `q = 0.1` would flag 10 percent of every day (section 13 table).

---

## What if normal has several modes? Gaussian mixture likelihood

*Plain question: if normal behaviour is a few distinct habits, how do I score a row against all of them?*

One Mahalanobis ellipse (section 9) around a table with several habits also covers the gaps between them, and calls the gaps normal. A Gaussian mixture fits several ellipses and blends them: `g(x) = sum_j w_j Normal(x | mu_j, Sigma_j)`, where `w_j` is the share of rows in habit `j` (the shares sum to 1), `mu_j` its centre, `Sigma_j` its covariance, and `Normal` the Gaussian density, whose exponent is minus half the squared Mahalanobis distance to habit `j` (the textbook mixture definition, stated here for the score below; no fetched source prints it, see Unsupported). A row far from every ellipse gets a small `g(x)`. The anomaly score is the negative log-likelihood, "surprise": `-log g(x)`. `GaussianMixture.score_samples` returns "the log-likelihood of each sample", so higher is more normal [scikitlearn2026gmm]. `predict` returns the component label, not an inlier/outlier flag, and there is no `contamination` parameter [scikitlearn2026gmm]; you choose the threshold (section 13).

Four choices, all from the 1.9.1 constructor [scikitlearn2026gmm]: `n_components`, `covariance_type` (`'full'` default, `'tied'`, `'diag'`, `'spherical'`), `reg_covar` (default 1e-6, added to the covariance diagonal), `n_init` ("the best results are kept"). With no labels, `bic(X)` and `aic(X)` are the available guides for the number of components, and the parameter count below guides `covariance_type`.

*Hand-computed illustration (not measured).* A log-density is not a probability. A one-dimensional component with standard deviation 0.1 has peak density 1/(0.1 x sqrt(2 x 3.14159)) = 3.989, so its log-density at its mean is ln 3.989 = +1.38, positive (that is one component of weight 1; with weights below 1 a mixture's value at that point is a different number). With standard deviation 1 the same point scores ln 0.399 = -0.92: scores from fits with different spreads are not on a common scale.

*Parameter count.* Take `p = 10` features (a premise of the hand computation) and a full covariance: each component carries `p(p + 1)/2 = 55` covariance entries plus 10 means and one weight, 66 numbers, so ten components carry 660 numbers (659 free, since the weights sum to 1), which a small window cannot pin down (no row-count threshold is claimed). A diagonal covariance (`'diag'`) cuts the 55 to 10 and gives up exactly the feature correlations that section 9 exploits. Few rows per parameter points to `'diag'` or fewer components (own reasoning).

Two ways it misleads: components fitted to a contaminated window can absorb an attack as another habit (a dense cluster is, per the outlier definition above, not an outlier). A component holding only a handful of rows is either a rare habit or an absorbed attack; the data cannot say which, so a person looks at it (own reasoning).

> **Interview probe (Defend):** A colleague says "the GMM score is the probability the row is an outlier". Correct it with a number. *Follow-up:* why can the score be positive?

> **Spine:** interactive users and a handful of shared kiosk accounts may form two habits. One Gaussian is a poor description of the table; two components describe it, and a row between the two is the interesting one.

> **Stack at a glance:** `GaussianMixture(n_components=1, covariance_type='full', reg_covar=1e-06, n_init=1, init_params='kmeans', ...)`; `score_samples` (log-likelihood), `predict` (component), `bic`, `aic` [scikitlearn2026gmm].

> **Tradeoff (the ledger entry):** a mixture costs a mode count that must be chosen with no labels and a covariance size that grows quadratically with features; accepted when normal is clearly multi-modal and a single Gaussian (section 9) would be a poor fit.

> **Alert budget:** no `contamination`; set the cut as a percentile of the calibration scores (section 15), `N = q x W` if the new day matches the calibration distribution, otherwise `N` drifts (section 13).

---

## What if normal lives on a flat sheet? PCA reconstruction error

*Plain question: if normal rows lie close to a low-dimensional flat sheet, can distance from the sheet be the score?*

PCA finds the directions along which the fit rows vary most; the first `r` of them span the sheet. Fit it on the scaled fit rows. Project a row onto the first `r` components (`transform`) and map it back (`inverse_transform`); the residual is what the sheet cannot describe: `e(x) = || x - inverse_transform(transform(x)) ||^2`. `PCA` projects onto "the first principal components previously extracted from a training set", and `inverse_transform` returns "an input `X_original` whose transform would be `X`" [scikitlearn2026pca]. The class has no reconstruction-error method; you compute the residual yourself. The owner's PCA note ([PCA](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/PCA/README.md)) covers why this works. The docs say the input is "centered but not scaled" [scikitlearn2026pca], so scale first (section 3).

*Hand-computed illustration (not measured).* Normal rows lie on the line `x2 = x1` through the origin, so `PC1 = (1, 1)/sqrt(2)`. The row `(2, 0)`: its projection on `PC1` is `(1, 1)`, residual `(1, -1)`, `e = 2`. The row `(2, 2)`: projection `(2, 2)`, residual 0, `e = 0`, even though it is far from the centre. The residual sees "off the sheet" and is blind to "far along the sheet".

*Hand-computed illustration (not measured), PCA error against Mahalanobis.* Take `corr = 0.9`. The matrix `[[1, 0.9], [0.9, 1]]` maps `(1, 1)` to `(1.9, 1.9)` and `(1, -1)` to `(0.1, -0.1)`, so the directions `(1, 1)/sqrt(2)` and `(1, -1)/sqrt(2)` carry variances 1.9 and 0.1. Keep `r = 1`. A row's coordinate along the sheet is `u = (x1 + x2)/sqrt(2)` and across it `v = (x1 - x2)/sqrt(2)`; the PCA error is `v^2` and Mahalanobis is `u^2/1.9 + v^2/0.1`. Row `(3, 3)`: `u^2 = 18`, `v = 0`, PCA error 0, Mahalanobis `18/1.9 = 9.5`. Row `(1, 0)`: `u^2 = v^2 = 0.5`, PCA error 0.5, Mahalanobis `0.5/1.9 + 0.5/0.1 = 0.26 + 5 = 5.3`. PCA ranks `(1, 0)` above `(3, 3)`; Mahalanobis ranks `(3, 3)` above `(1, 0)`. So they disagree in ranking when a row is far along the sheet (PCA sees nothing) and another is a little off it. Across the sheet Mahalanobis weights a step by 1/0.1 = 10 against PCA's 1; along it 1/1.9 against 0.

**Two limits.** (1) A row extreme *along* the sheet needs a second score inside the kept subspace (Mahalanobis on the `r` scores is the usual companion); this module does not claim a scikit-learn primitive for it. (2) PCA is not robust: a few outliers can swing the leading direction (the owner's PCA note has an example), so fit it on a clean window or on a robust covariance. The nonlinear counterpart, an autoencoder, is M5's.

The docs' `n_components` accepts an integer, a fraction of variance to keep (`0 < n_components < 1` with `svd_solver='full'`) or `'mle'` [scikitlearn2026pca]; choosing `r` has no label to lean on, so pick it from the explained-variance curve (see the PCA note) and re-check at each refit.

> **Interview probe (Defend):** A row has zero reconstruction error but is wildly abnormal. How, and what covers that blind spot? *Follow-up:* PCA reconstruction error against Mahalanobis on the same table: when do they disagree?

> **Spine:** `n_logons`, `n_distinct_dest_hosts`, `log_bytes_out` and `n_distinct_dns_names` are assumed (section 3) to grow with how busy an entity is. They live close to a low-dimensional sheet; an entity that moves lots of bytes without the matching logons and DNS names leaves it.

> **Stack at a glance:** `PCA(n_components=None, whiten=False, svd_solver='auto', ...)`: `fit`, `transform`, `inverse_transform`, `score_samples` (log-likelihood under the fitted probabilistic model, a different quantity from reconstruction error) [scikitlearn2026pca].

> **Tradeoff (the ledger entry):** PCA reconstruction costs linearity and blindness along the sheet; accepted because it is cheap, deterministic for a fixed solver, and gives per-feature residuals an analyst can read.

> **Alert budget:** no `contamination`; threshold at a percentile of calibration errors, `N = q x W` if the new day matches the calibration window.

---

## Which detector for which data shape, and where does each break?

*Plain question: given what my table looks like, which detector do I start with, where will it break, and what makes me switch?*

Every detector has a blind axis. The table covers five: density variation, dimensionality, categorical features, scaling and contaminated training data. A cell with a citation is read from that source; a cell without one is this module's own reasoning, listed in Unsupported.

| Detector | Density variation | Dimensionality | Categorical features | Scaling | Contaminated training data |
|---|---|---|---|---|---|
| kNN distance | fails: flags sparse-but-normal groups (section 6) | no claim | needs a numeric distance | sensitive | no documented defence (own) |
| LOF | designed for it [scikitlearn2026outlier] | "moderately high" [scikitlearn2026outlier] | `metric='precomputed'` takes a custom distance [scikitlearn2026lof] | sensitive | batch mode (`novelty=False`) is the native use [scikitlearn2026lof]; reference mode (`novelty=True`) assumes an unpolluted fit window (own, from the docs' novelty assumption [scikitlearn2026outlier]) |
| Isolation Forest | no explicit density model | "high-dimensional datasets" [scikitlearn2026outlier]; irrelevant columns dilute [liu2008isolationforest] | numeric array only (own) | linear: no; log: yes (section 5) | batch mode is the native use [scikitlearn2026outlier]; an attack that forms a crowd is not isolated [scikitlearn2026outlier] |
| One-class SVM | one `gamma` for the whole space (section 3) | "very challenging" without tuning [scikitlearn2026outlier] | numeric array only (own) | sensitive | "sensitive to outliers" [scikitlearn2026outlier] |
| Robust Mahalanobis | no: one ellipse | `n_samples > n_features ** 2` [scikitlearn2026ellipticenvelope] | numeric only (own) | linear rescale: no, given affine equivariance (section 3; own) | the point of MCD, for a minority of bad rows [hubert2017mcd] |
| GMM | modes absorb density differences | covariance grows with `p^2` (section 10) | numeric only (own) | the ranking is approximately unchanged by a linear rescale, not guaranteed; the value shifts (section 3; own) | an attack can become a component (own) |
| PCA reconstruction | linear sheet only | designed for it, as the sheet is low-dimensional | numeric only (own) | sensitive: centres but does not scale [scikitlearn2026pca] | not robust (owner's PCA note) |

**Categorical features.** The estimators above take numeric arrays: encode them (one-hot columns, or rates such as "fraction of logons of type X") or hand LOF a custom distance; mixed-type distances are M4's (pointer).

**Choosing.** The data-shape table below is the rule; the diagram is a short picture of it. Ask in order: (1) mode and fit-window status: batch, reference with a vetted-clean fit window, or reference with a possibly contaminated one (unknown counts as possibly contaminated); (2) does density vary between groups, asked only where LOF is valid (batch, or vetted-clean reference); (3) the shape of normal, where PCA and GMM are offered only for a vetted-clean fit window because they inherit contamination (last column above). If two shapes fit, take the first of blob, sheet, habits. kNN distance is section 6's contrast case, not a start, and the one-class SVM is a table row only.

```mermaid
flowchart TD
    A{"Mode and fit-window status?"} -->|"batch"| B{"Density varies between groups?"}
    A -->|"reference, vetted-clean"| C{"Density varies between groups?"}
    A -->|"reference, possibly contaminated"| E{"Shape of normal, fit rows may hold attack?"}
    B -->|"yes"| L1["LOF, novelty=False, or per-group fits (M4)"]
    B -->|"no"| E
    C -->|"yes"| L2["LOF, novelty=True, or per-group fits (M4)"]
    C -->|"no"| S{"Shape of normal, fit window vetted-clean?"}
    E -->|"one blob, n above max of p squared and 5p"| M["MCD Mahalanobis"]
    E -->|"anything else"| I["Isolation Forest"]
    S -->|"one blob, n above max of p squared and 5p"| M
    S -->|"low dimensional sheet"| P["PCA reconstruction error"]
    S -->|"several habits"| G["GMM likelihood"]
    S -->|"none of these"| I
```
Isolation Forest and MCD are the two with a documented partial defence against contamination, sub-sampling lessening masking [liu2008isolationforest] and a breakdown value for a minority [hubert2017mcd]; neither is a guarantee (own reading).

| Data shape | Mode and fit window | Start with | Switch when |
|---|---|---|---|
| Many columns, mixed relevance, large `n` | any | Isolation Forest | scores track feature transforms rather than behaviour |
| Groups with different density | batch, or reference with a vetted-clean fit window | LOF (`novelty=False` in batch mode, `True` in reference mode), or per-group fits | `m` cannot be chosen stably; duplicates dominate |
| Correlated, roughly Gaussian features, `n > max(p^2, 5p)` | any | MCD or `EllipticEnvelope` | features multi-modal or heavy-tailed after transforms |
| Features on a low-dimensional sheet | reference, vetted-clean | PCA reconstruction | extreme-along-sheet rows matter; add an in-subspace score |
| Several clear habits | reference, vetted-clean | GMM | mode count is unstable |
| Small fit window, frontier shape matters | reference, vetted-clean | One-class SVM | fit window grows large or dirty |
| Any shape, fit rows may hold attack | batch, or reference with a possibly contaminated fit window | batch: IF, LOF (if density varies), MCD; reference: IF, MCD | dirt is a large dense group (then it is a mode, not an outlier) |

With no labels there is no accuracy to rank detectors by. Choose by shape and failure axis, run the shortlist on the same table, and look at what each flags that the others do not. No last-column entry above is clean, so contaminated training data is the axis that changing the detector cannot close; vetting or cleaning the fit window is the fix (out of scope, section 4). Whether any detector finds known behaviour is a replay test (M7).

> **Interview probe (Defend):** You have a week of history that may contain an intrusion. Which detector and which mode (batch or reference), and what do you do to the scaler and the covariance fit? *Follow-up:* which of the five failure axes can you not fix by changing the detector at all?

> **Spine:** on the entity-window table, density variation (users vs administrators vs service accounts), duplicated rows (service accounts) and a possibly contaminated fit window are all present at once. There is no detector without a failure axis, only a choice of which axis you can live with. The choice is made per entity class (peer groups are M4's topic, a pointer).

> **Stack at a glance:** failure statements are cited to the estimator docs and the outlier-detection guide [scikitlearn2026outlier]; "own" entries are not docs claims. Every pick maps to one scikit-learn class in sections 5 to 11; none is verified by data here (M7).

> **Tradeoff (the ledger entry):** choosing per data shape costs running several detectors and maintaining their fit windows; accepted because one detector cannot cover density variation, correlation and contamination at once, and a single detector's failure axis is exactly where the attack hides.

> **Alert budget:** a detector mismatched to its data shape fails by *volume*, not silence: a global-density method on varied density sends whole peer groups to the queue (`N` blow-out, F14: budget blow-out; M7's). Each detector in the set adds its own `N`; fusing and truncating at `k` bounds the sum (section 15).

---

## What does the contamination parameter set?

*Plain question: what does `contamination=0.01` change in the model, and how many alerts per day does it imply?*

**What it sets.** For `IsolationForest`, `LocalOutlierFactor` and `EllipticEnvelope` it is the expected proportion of outliers, used "to define the threshold on the scores of the samples" [scikitlearn2026iforest; scikitlearn2026lof; scikitlearn2026ellipticenvelope]: `offset_` becomes the `100 x contamination` percentile of the training scores [scikitlearn2026iforestsource; scikitlearn2026lofsource; scikitlearn2026eesource]. In plain words: sort the training scores from most abnormal; the cut goes where a fraction `q` of the training rows lie beyond it.

`'auto'` (the default for `IsolationForest` and `LocalOutlierFactor`) is not a fraction: it fixes `offset_` at -0.5 (isolation forest) or -1.5 (LOF) [scikitlearn2026iforest; scikitlearn2026lof], so the alert count is *whatever the score distribution gives*, unknown until measured. `OneClassSVM`, `GaussianMixture`, `MinCovDet` and `PCA` have no `contamination`; the quantile is yours to choose.

**What it does not set.** The fitted trees, neighbours, covariance and ranking. Change `q` and only the cut moves. This is the sense in which it is a threshold, not truth.

**What it assumes.** That about `q` of the fitted rows are "true outliers" *and* that the score ranks them first. Neither is known. It also assumes the training rows and the rows you will alert on look alike: the percentile is computed on **training** scores (in-sample, section 4), and the docs call the result "the expected number of outliers ... in training" [scikitlearn2026iforest]. Two deployments follow:

| Deployment | Alerts per day `N` | Failure |
|---|---|---|
| Batch mode: fit and label the same day | about `q x W` every day, quiet or not (the percentile is over the day's rows) | the same number on a quiet day and on an attack day (F7, F14) |
| Reference mode: fit once, score new days | the share of new windows below `offset_`; equals `q` only under exchangeability (next paragraph; for kNN, LOF and the one-class SVM the in-sample bias of section 4 breaks it too) | when behaviour moves, `N` rises or falls with no change in risk (drift: M7) |

**Exchangeability** (ASSUMED, used from here on): a scored day's scores are distributed like those of the days in the window it is compared with (the fit window here, the calibration window in section 15): no weekday or seasonal rhythm (F6: seasonality misread, M2's) and no drift (M7's). A 30-day fit window is not a whole number of weeks; this assumption sets that aside.

**Alert budget, by hand.** Assumptions (all `ASSUMED:` in Unsupported): `W = 10,000` entity-windows scored per day, pooled across entity classes and the same every day; `t = 10` minutes per alert, constant whatever the queue length or alert type and covering triage only, not investigating true positives; 2 analysts each giving 240 minutes of triage per day, all of it to this one queue with no slack. Then `B = 2 x 240 = 480` minutes and `k = floor(B / t) = 48` alerts.

*Hand-computed illustration (not measured).* `N = q x W`, `C = N x t`:

| `q` | `N = q x 10,000` | `C = N x 10` (min/day) | Fits `B = 480`? |
|---|---|---|---|
| 0.001 | 10 | 100 | yes |
| 0.0048 | 48 | 480 | exactly at capacity |
| 0.01 | 100 | 1,000 | no |
| 0.1 (`EllipticEnvelope` default) | 1,000 | 10,000 | no |

Inverting it: the largest `contamination` the budget allows is `q_max = k / W = 48 / 10,000 = 0.0048`. **Thresholding by `contamination` is an alert budget in disguise**: set it from the budget, not from a belief about how many attackers exist.

**Threshold with no labels.** Two options, neither of which uses ground truth and none of which is validated in this module (evaluation is M7's):
1. **Budget-derived:** take the top `k` windows of the day, or `q = k / W`. Cost is bounded; recall is unknown.
2. **Calibration-quantile:** set the cut at a percentile of calibration-window scores (section 15) and monitor the share of new windows beyond it; drift shows up as the share moving.

> **Interview probe (Defend):** What does `contamination` actually do in an isolation forest or LOF? *Follow-up:* the real fraction of attacked entity-days is far below the 0.01 you set. What does the system do on a quiet day, and on an attack day?

> **Interview probe (Derive):** From `B = 480`, `t = 10`, `W = 10,000`, derive `k` and the largest `contamination`. *Follow-up:* the analysts' triage time per alert doubles; what happens to `q_max`?

> **Spine:** the opening scene's `q = 0.01` is 100 alerts a day on that scene's 10,000 windows (section 13's assumed `W`), about twice the 48 that section 13's assumed staffing can read. The setting that changes the decision is `q`, and it should have been derived from `k`.

> **Stack at a glance:** `contamination` on `IsolationForest`, `LocalOutlierFactor`, `EllipticEnvelope`; `offset_` as the stored threshold; `decision_function = score_samples - offset_` where section 4 states it (`IsolationForest`, `OneClassSVM`, `EllipticEnvelope`) [scikitlearn2026iforest; scikitlearn2026lof; scikitlearn2026ellipticenvelope; scikitlearn2026iforestsource].

> **Tradeoff (the ledger entry):** a budget-derived threshold costs sensitivity (a real attack ranked below `k` is dropped); accepted because a queue larger than analyst capacity makes the real alerts invisible anyway (F14).

> **Alert budget:** this section is the module's budget model: `N = q x W`, `C = N x t`, `B = analysts x minutes`, `k = floor(B / t)`, `q_max = k / W`. M7 owns the general model; this is M3's statement of it.

---

## Is an anomaly score a verdict?

*Plain question: the model said 0.93; what is that number a statement about?*

**No.** Three separate gaps (F7):

1. **Anomalous is not malicious.** Rare and unusual are properties of the distribution the detector was fitted on. Anomaly detectors "just report what has not been seen before, whether benign or not" [sommer2010closedworld]. The backup account, the new laptop and the quarterly administrator in the opening scene are rare and benign; the compromised user is the opposite: no column of its row is rare, only the combination, which the forest ranked 700th of 10,000 (percentile 0.93). The score ranks rarity.
2. **Scores are not comparable across models.** The raw scales differ by construction, and the literature on unifying outlier scores starts from the same observation: scores differ widely in meaning, range and contrast [kriegel2011unifying]. The scales here:

| Detector | Typical raw scale |
|---|---|
| Isolation Forest | `score_samples` in (-1, 0); inliers near 0, outliers near -1 [scikitlearn2026iforest] |
| kNN distance | non-negative, in scaled feature units (section 6) |
| LOF | `negative_outlier_factor_`: inliers near -1, outliers more negative, unbounded [scikitlearn2026lof] |
| One-class SVM | `score_samples` positive even for the docs' toy outliers (1.73 to 1.78); meaningful only against `offset_` [scikitlearn2026ocsvm] |
| `MinCovDet` Mahalanobis | `mahalanobis(X)`, a non-negative squared distance [scikitlearn2026mcd]; `EllipticEnvelope.score_samples` is its negative [scikitlearn2026eesource] |
| GMM | `score_samples`, a log-likelihood of either sign [scikitlearn2026gmm] |
| PCA residual | `e(x)`, non-negative, in squared feature units (section 11) |

3. **Scores are not probabilities of an attack.** None of these has been calibrated against labels. Turning a score into such a probability needs labels and a calibration step (M6, pointer). Methods exist that rescale scores to [0, 1] values "interpretable as values describing the probability of a data object of being an outlier" [kriegel2011unifying]; that is a probability of being an outlier, which is gap 1 again, not of being malicious.

Nor are scores comparable across *entities* unless the comparison population is the same: an entity with naturally wide behaviour sits high on a pooled score every day. That is a comparison-population problem (F8: wrong comparison population; M4).

What an alert should carry instead of "threat score 0.93": the rank (`#3 of W`), each detector's percentile against the calibration window, the detector(s) that fired, and the features that deviate. The last part is M6's subject (F12: opaque alert); this module only insists the number is never presented as a verdict. The missing interpretation step is what Sommer and Paxson call the semantic gap: the question "What does it mean?" asked from the operator's point of view [sommer2010closedworld].

> **Interview probe (Defend):** The dashboard shows 0.93. Is that a 93 percent chance of malicious activity? *Follow-up:* what would you need before you could say so?

> **Spine:** the opening scene's rank-700 compromise and rank-1 backup account are the same F7 error seen from both sides: the score ordered rarity, and nobody had asked what rarity costs or hides.

> **Stack at a glance:** nothing in scikit-learn's unsupervised detectors returns a calibrated probability; the raw scores are on the scales above [scikitlearn2026outlier].

> **Tradeoff (the ledger entry):** presenting a rank and a percentile instead of a "score" costs the dashboard's sense of precision; accepted because a precise-looking number invites exactly the F7 reading.

> **Alert budget:** relabelling does not change `N`, but it changes `t`: an alert that says what deviated shortens triage, and an alert that says only "0.93" lengthens it (size of the effect `ASSUMED:` not measured).

---

## How do scores from several detectors combine?

*Plain question: I have an isolation forest, an LOF and a Mahalanobis score; how do I get one queue?*

**Why combine.** Each detector looks for a different shape: isolation (cheap cuts), local density, correlation, a sheet. Different shapes miss different attacks. **Why not average raw scores.** They sit on different scales (section 14) [kriegel2011unifying]; averaging them lets the widest scale win. *Hand-computed illustration (not measured):* flip the isolation forest to higher-is-abnormal (`-0.71` becomes `0.71`) and take a second detector already higher-is-abnormal, `4.8`. Row 1 is `(0.71, 4.8)` and row 2 is `(0.45, 30)` (spreads chosen for the arithmetic). The means are `(0.71 + 4.8)/2 = 2.755` and `(0.45 + 30)/2 = 15.225`, a gap of 12.47 of which the first detector contributes `0.26/2 = 0.13`: the order is the second detector's order.

**Step 1, normalise.** Convert each detector's score to a **percentile against the calibration window** (section 4): the fraction of calibration scores at or below it, a rank-based score in [0, 1] with no units, taken over scores pooled across entity classes, after orienting every score as in section 4 (negate one whose direction there is "lower is more abnormal" or "higher is more normal"). (The literature's route to a common [0, 1] scale is a translation of the scores [kriegel2011unifying]; the percentile against a calibration window is this module's own choice, see Unsupported.) It needs a detector that scores new rows after one fit, so percentile fusion is a reference-mode device: a batch-mode fit is remade every day and its scores do not carry over. In batch mode the module's advice is one detector, or in-day ranks computed per detector and fused by the max of ranks, with the caveat that in-batch ranks always have the same distribution (a fixed number in the top 1 percent, attack or no attack; the module's own reading, in Unsupported); the exercise's fusion rule applies to its reference-mode shapes. *Hand-computed illustration (not measured):* calibration scores `1, 3, 5, 7`. A new score of 4 has 2 of 4 at or below it, percentile 0.5. New scores of 8 and 80 both have 4 of 4 at or below them, percentile 1.0 (a score equal to the calibration maximum also gets 1.0, so 1.0 means at or beyond everything seen). The calibration window (a week after a fit window of a month, both ASSUMED lengths) must be frozen (not rolling), later than the fit window for every detector (the in-sample reason is in section 4; for IF, MCD and PCA this is the module's uniform rule), assumed vetted-clean (attack-like rows in it would raise the scores that define the top percentiles and so lower the percentiles of new attack rows; own reasoning), and exchangeable with the scored days (section 13); otherwise "the same score today gives the same percentile next week" fails.

**Step 2, combine.** Three rules:

| Rule | Alert if | Strength | Weakness |
|---|---|---|---|
| Mean of percentiles | average is high | consensus; fewer one-detector flukes | misses an attack only one detector can see |
| Max of percentiles | any detector is high | catches what any single detector sees | as a threshold, `N` grows with the number of detectors; under top-`k` truncation one detector can fill the whole list |
| Calibrated combination | a model trained on labels says so | weights each detector by evidence | needs labels (M6, pointer) |

*Hand-computed illustration (not measured), the union.* Three detectors each flag their top 1 percent of `W = 10,000`, 100 windows each. The union (max rule) ranges from 100 (identical flags) to 300 (disjoint flags); at `t = 10` that is `C = 1,000` to `3,000` minutes against `B = 480`. Even the best case exceeds the budget, so the final queue should be **the top `k` of the fused score**, not a union of three thresholds. The general argument for outlier ensembles is that members must err on different cases, which needs diverse, uncorrelated members [zimek2013subsampling]; this module has no measure of detector correlation, so it says only: prefer few, differently shaped detectors. Under top-`k` truncation `N = k` for either rule, up to ties at the cut, so the choice is which rows fill the list. For a queue whose second detector exists to see what the first cannot (section 16) this module uses **max of percentiles** (own reasoning).

*Hand-computed illustration (not measured), how the two rules treat one row.* Assume `W = 10,000`, `k = 48`, ordinary rows with independent, uniform percentiles on two detectors (ASSUMED, as is exchangeability; independence sits at odds with section 3's non-independent rows and is an arithmetic simplification), and a row at percentile 0.93 on the first detector (the opening scene's rank 700 of 10,000, read as `1 - 700/10,000`, which equals a calibration percentile only under exchangeability) and 1.0 on the second. That 1.0 is an assumed input, not evidence that any detector catches such a row. Mean: the share of rows with a mean of at least `tau_mean` is `2(1 - tau_mean)^2` (the area above the line `u1 + u2 = 2 tau_mean` in the unit square, a triangle with legs `2(1 - tau_mean)`; valid for `tau_mean >= 0.5`), so the 48th-best mean solves `10,000 x 2(1 - tau_mean)^2 = 48`, `tau_mean = 0.951` (thresholds are roots of the expected count; sampling error is ignored); the row's `(0.93 + 1.0)/2 = 0.965` clears it narrowly (with 0.85 on the first detector it would not: 0.925). Max: the share with a max of at least `tau_max` is `1 - tau_max^2` (both percentiles below `tau_max` has probability `tau_max^2`), so `10,000 x (1 - tau_max^2) = 48` gives `tau_max = sqrt(1 - 0.0048) = 0.9976`; the row's max is 1.0 whatever its first percentile, so it clears. So under the mean the row's fate depends on its first percentile; under the max it clears whenever either percentile is at the top. What max costs: a row both detectors put at 0.995 has max 0.995, below 0.9976, and is dropped although its mean would clear; and ties at 1.0 pile up on an attack day (their frequency on a quiet day is not computed; tie-break below).

**What rank fusion loses.** Size. A row far beyond everything in the calibration window gets the same percentile 1.0 as one just past it (8 and 80 above), so on an attack day the most extreme rows tie at the top. Ties at the maximum percentile are broken by one deterministic rule fixed in advance, consistent with section 14's ban on comparing raw scores across detectors: a detector order is chosen before scoring (this module's own choice: Mahalanobis, then Isolation Forest, then the others in the pipeline's order; a squared distance is unbounded, while the forest's `score_samples` lies in (-1, 0)). The sort key is the fused percentile, then the position in that order of the first detector that attains the row's maximum (earlier ranks higher), then that detector's raw score, so a raw score is only ever compared with raw scores of the same detector. The `np.argsort` below leaves ties in arbitrary order, so it would need this key. The snippet fuses three of the seven detectors (Isolation Forest, Mahalanobis, PCA) as an illustration; the ADR's queue runs two (section 16).

```python
import numpy as np

def pct(cal_scores, new_scores):   # fraction of calibration scores at or below each new score
    return np.searchsorted(np.sort(cal_scores), new_scores, side="right") / len(cal_scores)

# all scores oriented higher = more abnormal; ties: see the key above
fused = np.vstack([pct(cal_if, new_if), pct(cal_mah, new_mah), pct(cal_pca, new_pca)]).max(axis=0)  # or .mean(axis=0)
alerts = np.argsort(fused)[::-1][:k]   # k = alert-list length from the budget
```

> **Interview probe (Defend):** Rank average or max for combining an isolation forest, LOF and Mahalanobis? *Follow-up:* what happens to `N` and `C` with each rule used as a threshold rather than a top-`k`, in the worst case?

> **Spine:** the same entity-window table scored seven ways (the demonstration of section 16) yields seven columns; the fused column is what the analyst sees, and the budget `k = 48` sets the length of the list. A percentile reads "this day's score is beyond most of the calibration window's", which is a statement about that window, not about attackers.

> **Stack at a glance:** scikit-learn offers no detector-fusion class in the pages used here; normalisation and fusion in this module are plain array code (the block above).

> **Tradeoff (the ledger entry):** fusing detectors costs a calibration window to maintain and a blurred explanation (which detector fired?); accepted because single detectors each miss attack shapes the others catch.

> **Alert budget:** fusion changes `N` only through the combination rule; fixing the list to the top `k` makes `N = k` (up to ties, above) and moves the problem to recall (M7).

---

## Worked example: seven detectors on one day, two in the queue

*Dataset: LANL `[real]`, primary spine. What it contains and lacks is M1's; this example is a table design plus hand-computed numbers already shown above, and no number in it is read off LANL.*

**Two layers.** The daily pipeline below demonstrates all seven detectors on one table, so their scores can be put side by side; there the fit window is ASSUMED vetted-clean (how a window gets vetted is out of scope, section 4), which is what lets the one-class SVM and `LocalOutlierFactor(novelty=True)` run. The ADR after it decides what the production queue runs when that cleanliness is NOT assumed: two detectors, not seven. Both take the calibration window as vetted-clean (the scenario premise of section 4).

**The table.** One row per entity-day with the columns of section 3. For the entity classes of the spine (users, hosts, service accounts) the table is built separately, because each has a different shape (section 12). The ADR below is the detector choice for one class, interactive users, inside the pooled queue: `W = 10,000` and `k = 48` are the pooled day's figures (section 13), and the exercise is where `k` is split across classes.

**The pipeline, in order.**
1. **Fit window.** For the demonstration, a vetted-clean month of history (assumed; F4, contaminated baseline); the scaler (`RobustScaler`) and every detector are fitted on it only (F2, time leakage: nothing from the scored day or later is in the fit).
2. **Transform.** `log1p` the four count columns, not `log_bytes_out` again; scale with `RobustScaler` (section 3). For Isolation Forest, and for MCD under section 3's assumption, the scaler is a no-op, which is why the ADR omits it.
3. **Fit.** `IsolationForest`, `LocalOutlierFactor(novelty=True)`, `NearestNeighbors`, `OneClassSVM`, `GaussianMixture`, `MinCovDet` and `PCA`. `code/detectors.py` is illustrative: it was not executed and it breaks ties with `argsort`.
4. **Score a new day.** Seven abnormality scores, all oriented "higher is more abnormal".
5. **Normalise.** Percentile against a frozen calibration window, later than the fit window (section 15).
6. **Fuse and truncate.** Mean and max of percentiles are both computed so they can be compared; take the top `k = 48` of the max, the ADR's choice (below) (section 13's assumptions).
7. **Present.** Each alert shows rank, percentile, which detectors fired and which columns deviate; not "threat score". A quiet day and an attack day both give 48 alerts, so what differs is the percentiles shown.

**One decision, written as an ADR** (the interactive-user class's detector choice inside the pooled queue; the exercise below asks for four other shapes).

| Field | Entry |
|---|---|
| Context | The detector choice for one class, interactive users, inside the pooled queue (`W = 10,000` windows a day over all classes, `k = 48` for the whole queue, section 13). The six numeric columns of section 3 after `log1p` on the four counts. ASSUMED: one dense mode (administrators and kiosk accounts are other classes, scored separately), and at least 100 windows of this class a day, so `n >= 30 x 100 = 3,000` fit rows, far above the MCD rule `max(p^2, 5p) = 36` for `p = 6`. The fit window (a month) may contain an intrusion, so reference mode with a possibly contaminated fit window; the calibration window is the vetted week of section 4's scenario premise |
| Decision | Chosen by data shape and failure axis (section 12), not by any one row: of the seven demonstrated detectors the queue runs two, both fitted on the fit window: Isolation Forest as the base score (no shape assumption) and MCD Mahalanobis as the correlation score (one dense mode); no scaler (a no-op for the forest; for MCD that rests on the affine-equivariance assumption of section 3); percentile against the calibration window; max-of-percentiles fusion; top-`k` truncation; ties broken by section 15's fixed order |
| Rejected | One-class SVM and `LocalOutlierFactor(novelty=True)` (both assume an unpolluted fit window [scikitlearn2026outlier]); GMM and PCA (a contaminated fit can absorb the attack or tilt the sheet, section 12); kNN distance (no documented defence against contamination, while IF and MCD have partial ones, section 12); mean-of-percentiles (the second detector is there for rows high on only one score; section 15) |
| How this could be wrong | The choice is not shown to work on this table: whether the pair catches known behaviour is a replay question (verify by replay, M7). It is wrong if a replay of known behaviour is missed by both detectors, or if MCD cannot be fitted on the table's zero-inflated columns (a singular core, section 9) |
| Switch if | the day's share of windows at percentile 1.0 on either detector (at or beyond the calibration window's highest score) leaves a margin set from a replay of earlier weeks (M7 owns replay and sets the margin; a min-to-max range over seven exchangeable days would be left by a new day with probability 2/8, so it is not used), meaning a detector is drifting or noisy and may be filling the list (own rule); or the replay check above fails |

> **Interview probe (Defend):** Walk through why this table needs both a base score and a correlation score, and what each misses alone. *Follow-up:* under section 5's reading of the opening scene's rank-700 user (ordinary in every column), which of the two is built to see it and why, and what would you check by replay?

> **Spine:** this is the module's thread: one table from the spine, scored by every detector in the demonstration, fused, cut at the budget, and presented without a verdict; the ADR then narrows the queue to two.

> **Tradeoff (the ledger entry):** the demonstration costs a vetted fit window and seven fitted objects; the ADR's queue costs two fitted objects, a frozen calibration window and its re-freeze (section 4), and the max rule's own cost (consensus rows below the cut, a noisy detector filling the list, section 15); accepted because the alternative, one detector with a fraction-shaped threshold, is the opening scene.

> **Alert budget:** `N = k = 48` for the whole queue (section 15; this ADR sets no class share), `t = 10` (`ASSUMED:`), `C = 480` minutes per day, equal to `B`.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** For each of the four data shapes below, **pick a detector, a threshold rule and a fusion rule**, and write the ADR, including what would make you switch. All four are reference-mode shapes (a month-long fit window, status in the last column), so section 15's percentile fusion applies. This is a different site from the worked example: its four classes are not the example's interactive users. All four share one queue with `B = 480` minutes and `t = 10` minutes, so `k = 48`; you decide how to split `k` across the four classes by a rule you state, so that the shares sum to 48. At this site `W` is the table's total, 8,000 + 800 + 1,000 + 200 = 10,000 windows a day. In the `n` rules `n` is the number of rows in the fit window: 30 times the daily size.

| Shape | Entity class | Dimensions | Density | Feature types | Size per day | Mode and fit-window status |
|---|---|---|---|---|---|---|
| A | remote-access accounts | 5 numeric (session count, session minutes, distinct source networks, bytes, failed-authentication ratio) | two modes (office and travelling) | numeric | 8,000 windows | reference, vetted month |
| B | servers | 6 numeric | three role groups of very different density | numeric plus a `role` label | 800 windows | reference, vetted month |
| C | service accounts | 40 numeric, mostly zeros | many near-identical rows | numeric | 1,000 windows | reference, vetted month |
| D | hosts | 6 numeric plus OS, subnet and role | five distinct habits | 3 categorical | 200 windows | reference, status unknown (counts as possibly contaminated) |

1. For each shape, the detector, the transforms and the scaler, and the single failure axis from section 12 you are accepting.
2. For each shape, the threshold rule (`contamination` value, budget share or calibration quantile) with the daily alert count it implies as a hand computation, and the sum across the four against `k = 48`.
3. One fusion rule for the combined queue and the one reason it beats the alternatives here.
4. For one shape, the form of the switch rule: the quantity you compute from the day's scores and the comparison you make (the margin is set by replay, M7, not here).

**Why this exercise matters.** The decisions that sink an unsupervised detector are rarely about the algorithm: they are the fit window, the threshold that was never tied to a budget, and the moment a score is read as a verdict. The exercise forces all three into one page.

---

## Where the literature disagrees

Each entry gives what this module says, what the source says (copied from the fetched text; a symbol the PDF text layer garbled is in square brackets) and what changed; the changes are made in the module.

- **Isolation Forest: is 0.5 the cut?**
  - *This module said:* a typical row has `s = 0.5`, "that is why the default offset is -0.5", so a row above 0.5 is on the outlier side under `contamination='auto'`.
  - *The source says:* the paper reads 0.5 as the absence of a signal, not as a cut: "(c) if all the instances return s ≈ 0.5, then the entire sample does not really have any distinct anomaly." It also says "(a) if instances return s very close to 1, then they are definitely anomalies", and its own figure marks "Potential anomalies can be identified as points where s≥ 0.6." [liu2008isolationforest]. The paper's algorithm has no `contamination` parameter and no offset; the -0.5 offset is scikit-learn's choice [scikitlearn2026iforest]. ("Anomaly" in the paper means few and different; it is not a claim about malice.)
  - *Change:* the -0.5 offset is scikit-learn's default and the paper draws no cut at 0.5; the causal clause was removed, the docs' stated reason is quoted, and `s = 0.5` is labelled the module's own illustration.
- **Isolation Forest and many irrelevant columns.**
  - *This module said:* the docs list isolation forest for "high-dimensional datasets" [scikitlearn2026outlier]; "irrelevant columns dilute the useful ones" was own reasoning.
  - *The source says:* "For iForest, it also suffers from the same ‘curse of dimensionality’." Its remedy was an extra step: "iForest can achieve high detection performance quickly with an additional attribute selector" [liu2008isolationforest].
  - *Change:* the dilution claim is cited to the paper; the table cell reads "high-dimensional datasets" with the paper beside it.
- **Isolation Forest and an attack that forms a crowd.**
  - *This module said:* a campaign that hits many entities the same way is "not isolated quickly" (from the docs' assumption that outliers "cannot form a dense cluster").
  - *The source says:* "When an anomaly cluster is large and dense, it also increases the number of partitions to isolate each anomaly." and also "The unique characteristic of isolation trees allows iForest to build a partial model by sub-sampling which incidentally alleviates the effects of swamping and masking." [liu2008isolationforest].
  - *Change:* the failure stays and the paper's name for it (masking) and its sub-sampling remark are added; the second is the paper's claim about its own synthetic example, not a guarantee.
- **One-class SVM and a dirty fit window.**
  - *This module said:* the docs call the estimator "sensitive to outliers", so it is "therefore a novelty detector for a clean reference, not a batch outlier detector", and run on a live batch with an attack inside "it bends the frontier to include it" [scikitlearn2026outlier].
  - *The source says:* the paper built the method to tolerate outliers: "The second modification allows for the possibility of outliers." It applied it to a batch that contained them: "We trained the algorithm ... on the test set and used it to identify outliers". Whether a cluster of dirty rows is ignored or modelled depends on its parameters: "The large value of [nu] causes the additional data points in the upper left corner to have almost no influence on the decision function. For smaller values of [nu], such as [0.1] (third picture), the points cannot be ignored anymore. Alternatively, one can force the algorithm to take these ‘outliers’ into account by changing the kernel width" [scholkopf1999novelty].
  - *Change:* the docs' reading is stated as the docs' reading, the paper's tolerant design is added, and the frontier "may" bend depending on `nu` and the kernel width. The clean-fit-window advice stays, because `nu` bounds a fraction and does not say which rows.
- **LOF: one neighbour count, and what the paper's argument covers.**
  - *This module said:* `n_neighbors` is one number (default 20), and that a global distance "reads sparse as abnormal" so kNN distance fails when density varies.
  - *The source says:* the paper does not use one neighbour count: "Unfortunately, the reality is that LOF neither decreases nor increases monotonically." "We propose the heuristic of ranking all objects with respect to the maximum LOF value within the specified range." and "the first guideline we provide for picking MinPtsLB is that it should be at least 10 to remove unwanted statistical fluctuations" [breunig2000lof]. On kNN distance, the paper's worked argument is about the Knorr and Ng outlier ("only o1 is a reasonable DB(pct,dmin)-outlier"), and it mentions the ranking by `m`-th neighbour only as related work: "In [17] the notion of distance based outliers is extended by using the distance to the k-nearest neighbor to rank the outliers." [breunig2000lof].
  - *Change:* the paper's range-and-maximum advice sits beside the single `n_neighbors`, and the extension of its `DB(pct, dmin)` argument to the `m`-th-neighbour ranking is labelled the module's own step.
- **MCD: how many rows are enough.**
  - *This module said:* keep `n_samples > n_features ** 2` (the `EllipticEnvelope` note), so 100 rows at 10 features, and called it the stricter rule.
  - *The source says:* "so we need at least n> 2p. To avoid excessive noise it is however recommended that n > 5p" [hubert2017mcd].
  - *Change:* both numbers are stated and the stricter-rule claim is corrected: `p^2` exceeds `5p` only from `p = 6` on, so the working rule is `n > max(p^2, 5p)`. The review is about when the MCD is computable and stable, the docs note about the detector in high dimension.
- **Scores as probabilities.**
  - *This module said:* scores are not probabilities.
  - *The source says:* the abstract proposes "a translation of the arbitrary “outlier factors” to values in the range [0, 1] interpretable as values describing the probability of a data object of being an outlier" [kriegel2011unifying]. Only the abstract was read.
  - *Change:* "not probabilities of an attack"; such a rescaling gives a probability of being an outlier, which is gap 1 of section 14, not of being malicious.

---

## Sources

### Primary papers

Every entry below was read in the Step 7 pass: seven in full text and two (`ramaswamy2000outliers`, `kriegel2011unifying`) as abstract only. The verifier rounds fetched nothing. Bibliographic fields come from the Crossref record, the NIPS proceedings page, the arXiv abstract page or the AAAI page; links go to the landing page, never a bare PDF.

- [Isolation Forest](https://doi.org/10.1109/ICDM.2008.17) — Fei Tony Liu, Kai Ming Ting, Zhi-Hua Zhou. *2008 Eighth IEEE International Conference on Data Mining, 2008.*
  `liu2008isolationforest` · accessed: 2026-12-14 · owns: isolation by random cuts, the score `s(x, psi)` and its `c` (the paper's `n` is this module's `psi`), the reading of `s` near 1 and near 0.5, sub-sampling size 256 and height limit `ceil(log2 psi)`, masking and swamping, the curse of dimensionality for iForest
- [LOF: Identifying Density-Based Local Outliers](https://doi.org/10.1145/335191.335388) — Markus M. Breunig, Hans-Peter Kriegel, Raymond T. Ng, Jörg Sander. *ACM SIGMOD Record, 2000.*
  `breunig2000lof` · accessed: 2026-12-14 · owns: k-distance, reachability distance, local reachability density and LOF (Definitions 3 to 7), the argument against global `DB(pct, dmin)` outliers when densities differ, the non-monotone dependence on `MinPts` and the range-and-maximum heuristic (the text read is the SIGMOD 2000 conference version; the Crossref record is the SIGMOD Record issue)
- [Efficient algorithms for mining outliers from large data sets](https://doi.org/10.1145/342009.335437) — Sridhar Ramaswamy, Rajeev Rastogi, Kyuseok Shim. *Proceedings of the 2000 ACM SIGMOD International Conference on Management of Data, 2000.*
  `ramaswamy2000outliers` · accessed: 2026-12-14 · owns: ranking rows by the distance to the k-th nearest neighbour and calling the top n outliers (abstract read only)
- [Support Vector Method for Novelty Detection](https://papers.nips.cc/paper/1723-support-vector-method-for-novelty-detection) — Bernhard Schölkopf, Robert C. Williamson, Alex J. Smola, John Shawe-Taylor, John C. Platt. *Advances in Neural Information Processing Systems 12 (NIPS 1999), 1999.*
  `scholkopf1999novelty` · accessed: 2026-12-14 · owns: the one-class SVM as separation from the origin with maximum margin, `nu` as an upper bound on the fraction of outliers and a lower bound on the fraction of support vectors; this is the conference version of the Neural Computation article of 2001, which was not readable in this pass
- [Minimum Covariance Determinant and Extensions](https://arxiv.org/abs/1709.07045) — Mia Hubert, Michiel Debruyne, Peter J. Rousseeuw. *WIREs Computational Statistics (arXiv preprint), 2017.*
  `hubert2017mcd` · accessed: 2026-12-14 · owns: the MCD definition, the choice of `h` and the `n > 2p` and `n > 5p` conditions, the masking effect, the breakdown value, the unimodal elliptical model, the Mahalanobis distance; a review by an author of the MCD that points to the original papers, which were not readable here
- [A Density-Based Algorithm for Discovering Clusters in Large Spatial Databases with Noise](https://aaai.org/papers/kdd96-037-a-density-based-algorithm-for-discovering-clusters-in-large-spatial-databases-with-noise/) — Martin Ester, Hans-Peter Kriegel, Jörg Sander, Xiaowei Xu. *Proceedings of the Second International Conference on Knowledge Discovery and Data Mining (KDD-96), 1996.*
  `ester1996dbscan` · accessed: 2026-12-14 · owns: DBSCAN, the definition of noise as the points in no cluster, the use of global `Eps` and `MinPts`
- [Interpreting and Unifying Outlier Scores](https://doi.org/10.1137/1.9781611972818.2) — Hans-Peter Kriegel, Peer Kröger, Erich Schubert, Arthur Zimek. *Proceedings of the 2011 SIAM International Conference on Data Mining, 2011.*
  `kriegel2011unifying` · accessed: 2026-12-14 · owns: scores of different outlier models differ in meaning, range and contrast; the translation to [0, 1] values (abstract read only)
- [Subsampling for efficient and effective unsupervised outlier detection ensembles](https://doi.org/10.1145/2487575.2487676) — Arthur Zimek, Matthew Gaudet, Ricardo J. G. B. Campello, Jörg Sander. *Proceedings of the 19th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 2013.*
  `zimek2013subsampling` · accessed: 2026-12-14 · owns: the general argument for outlier ensembles (members that err on different cases, diverse and uncorrelated)
- [Outside the Closed World: On Using Machine Learning for Network Intrusion Detection](https://doi.org/10.1109/SP.2010.25) — Robin Sommer, Vern Paxson. *2010 IEEE Symposium on Security and Privacy, 2010.*
  `sommer2010closedworld` · accessed: 2026-12-14 · owns: the semantic gap between detection results and their operational meaning; anomaly detectors report what has not been seen before, benign or not

### Datasets

none; dataset facts are owned by M1 (not yet written)

### Docs

All pages are scikit-learn **1.9.1** documentation (the pinned version), fetched from the versioned path `/1.9/`. The unversioned "stable" path showed **1.10.0** on the same date, so it was not used for any claim.

- [2.7. Novelty and Outlier Detection](https://scikit-learn.org/1.9/modules/outlier_detection.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, User Guide, 2026.*
  `scikitlearn2026outlier` · accessed: 2026-12-14 · owns: outlier vs novelty, the method-support table, each detector's description, LOF `n_neighbors` guidance
- [IsolationForest](https://scikit-learn.org/1.9/modules/generated/sklearn.ensemble.IsolationForest.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026iforest` · accessed: 2026-12-14 · owns: parameters, `contamination`, `offset_`, `score_samples`, `decision_function`
- [LocalOutlierFactor](https://scikit-learn.org/1.9/modules/generated/sklearn.neighbors.LocalOutlierFactor.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026lof` · accessed: 2026-12-14 · owns: `novelty`, `negative_outlier_factor_`, `offset_`, which methods exist in which mode
- [OneClassSVM](https://scikit-learn.org/1.9/modules/generated/sklearn.svm.OneClassSVM.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026ocsvm` · accessed: 2026-12-14 · owns: `nu`, `gamma='scale'`, `offset_`, `score_samples`, the docs example
- [SGDOneClassSVM](https://scikit-learn.org/1.9/modules/generated/sklearn.linear_model.SGDOneClassSVM.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026sgdocsvm` · accessed: 2026-12-14 · owns: linear one-class SVM by SGD, kernel-approximation use, `partial_fit`
- [GaussianMixture](https://scikit-learn.org/1.9/modules/generated/sklearn.mixture.GaussianMixture.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026gmm` · accessed: 2026-12-14 · owns: parameters, `score_samples` as log-likelihood, `predict` as component label, `bic` and `aic`
- [MinCovDet](https://scikit-learn.org/1.9/modules/generated/sklearn.covariance.MinCovDet.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026mcd` · accessed: 2026-12-14 · owns: FastMCD, unimodal assumption, `support_fraction`, `mahalanobis` (squared)
- [EllipticEnvelope](https://scikit-learn.org/1.9/modules/generated/sklearn.covariance.EllipticEnvelope.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026ellipticenvelope` · accessed: 2026-12-14 · owns: `contamination` (default 0.1), `offset_`, `decision_function`, the `n_samples > n_features ** 2` note
- [PCA](https://scikit-learn.org/1.9/modules/generated/sklearn.decomposition.PCA.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026pca` · accessed: 2026-12-14 · owns: centred-not-scaled, `transform`, `inverse_transform`, `n_components` forms
- [NearestNeighbors](https://scikit-learn.org/1.9/modules/generated/sklearn.neighbors.NearestNeighbors.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026neighbors` · accessed: 2026-12-14 · owns: `kneighbors`, including the `X=None` self-exclusion rule
- [DBSCAN](https://scikit-learn.org/1.9/modules/generated/sklearn.cluster.DBSCAN.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026dbscan` · accessed: 2026-12-14 · owns: DBSCAN's methods (no `predict`), `labels_`, `components_`
- [RobustScaler](https://scikit-learn.org/1.9/modules/generated/sklearn.preprocessing.RobustScaler.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026robustscaler` · accessed: 2026-12-14 · owns: median-and-IQR scaling, `quantile_range` default
- [StandardScaler](https://scikit-learn.org/1.9/modules/generated/sklearn.preprocessing.StandardScaler.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026standardscaler` · accessed: 2026-12-14 · owns: mean-and-standard-deviation scaling, sensitivity to outliers, the RBF-kernel motive
- [sklearn/ensemble/_iforest.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/ensemble/_iforest.py) — The scikit-learn developers (file header "Authors: The scikit-learn developers"). *scikit-learn source code, tag 1.9.1, fetched from raw.githubusercontent.com, 2026.*
  `scikitlearn2026iforestsource` · accessed: 2026-12-14 · owns: the implemented score, `c(n)`, and the `offset_` percentile rule (source code)
- [sklearn/neighbors/_lof.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/neighbors/_lof.py) — The scikit-learn developers (file header). *scikit-learn source code, tag 1.9.1, 2026.*
  `scikitlearn2026lofsource` · accessed: 2026-12-14 · owns: reachability distance, local reachability density, LOF as implemented, the duplicate guard, the `offset_` rule
- [sklearn/covariance/_elliptic_envelope.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/covariance/_elliptic_envelope.py) — The scikit-learn developers (file header). *scikit-learn source code, tag 1.9.1, 2026.*
  `scikitlearn2026eesource` · accessed: 2026-12-14 · owns: `offset_` as a percentile of `-dist_`, `score_samples = -mahalanobis(X)`
- [sklearn/preprocessing/_data.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/preprocessing/_data.py) — The scikit-learn developers (file header "Authors: The scikit-learn developers"). *scikit-learn source code, tag 1.9.1, fetched from raw.githubusercontent.com, 2026.*
  `scikitlearn2026datasource` · accessed: 2026-12-14 · owns: `RobustScaler.fit` sets a zero IQR scale to 1 through `_handle_zeros_in_scale`
- [sklearn/neighbors/_base.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/neighbors/_base.py) — The scikit-learn developers. *scikit-learn source code, tag 1.9.1, fetched from raw.githubusercontent.com, 2026.*
  `scikitlearn2026nnsource` · accessed: 2026-12-14 · owns: `kneighbors` removes the query row only when `X` is omitted
- [sklearn/covariance/_robust_covariance.py at tag 1.9.1](https://github.com/scikit-learn/scikit-learn/blob/1.9.1/sklearn/covariance/_robust_covariance.py) — The scikit-learn developers. *scikit-learn source code, tag 1.9.1, fetched from raw.githubusercontent.com, 2026.*
  `scikitlearn2026mcdsource` · accessed: 2026-12-14 · owns: the `support_fraction=None` default as `n_support = min(ceil(0.5 * (n_samples + n_features + 1)), n_samples)`

### Owned elsewhere

No module keys yet: M1 and M2 are written after this module, so forward uses are pointers only and carry no claim. Pointers used in the text: M1 (dataset), M2 (baselines, planned), M4 (peer groups), M5 (autoencoder), M6 (calibration, explanations), M7 (budget model, drift, evaluation).

The owner's own notes this module links to (in-repo sources from another repository; linked, not re-taught; not fetched in this run):
- [DBSCAN](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/03-dbscan/README.md), `Unsupervised Learning/lab/03-dbscan/README.md`: noise label, single-`eps` limit.
- [PCA](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/PCA/README.md), `PCA/README.md`: reconstruction error, outliers, choosing `k`.
- [Random forest](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/03-random-forest/README.md), `Ensemble Learning/03-random-forest/README.md`: the appendix lists isolation forests as out of scope there (around line 685), which is why M3 owns them.

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes (alert budget).**
- `ASSUMED:` `W = 10,000` entity-windows scored per day; `t = 10` analyst minutes to triage one alert; 2 analysts, each giving 240 minutes of triage per day, so `B = 480`, `k = floor(480 / 10) = 48` and `q_max = 48 / 10,000 = 0.0048`; the effect of an informative alert on `t` (section 14) is "shorter", no size claimed.
- `ASSUMED:` structure of the budget model (section 13): `t` is constant whatever the queue length or alert type and covers triage only; the two analysts give all 480 minutes to this one queue with no slack; `W` is the same every day and pooled across entity classes; exchangeability as defined in section 13.
- `ASSUMED:` convention `frac_failed = 0` when a window has zero logons (feature construction is M2's).
- `ASSUMED:` window lengths and cleanliness (sections 4, 15 and 16): fit window one month (30 days), calibration window the following week; the calibration window assumed vetted-clean by a process outside this module, the fit window vetted-clean in the demonstration but possibly contaminated in the ADR (a scenario premise, no claim that it holds in practice); percentiles pooled across entity classes; scored days after the calibration window with no refit between; the ADR's class has one dense mode and at least 100 windows a day; one alert is one flagged window; the four count columns are heavy-tailed; in section 15's illustration, ordinary rows have independent uniform percentiles and the row sits at 0.93 and 1.0 (the 1.0 an input, not evidence). Premises of hand computations, not estimates: `p = 10`, `corr = 0.9`. The opening scene's numbers are invented illustration.
- Exercise sizes (8,000, 800, 1,000, 200 windows; column counts) are invented framing, not facts about any dataset; the section 3 relations marked "assumed" are premises of the table design.

**Own reasoning stated without a located source.**
- Rescaling: a linear rescale of a feature leaves the isolation-forest split distribution unchanged (an inference from the docs' "split value between the maximum and minimum"). Mahalanobis distance does not depend on per-column units, given an estimator that commutes with a per-column rescale (a standard matrix identity, shown for a diagonal `D`, not cited); affine equivariance of `MinCovDet` is assumed, no fetched source states it, and every rescale statement about MCD rests on it. The ranking of a full-covariance GMM is approximately, not exactly, unchanged (`reg_covar` and the k-means initialisation are not unit-free). An IQR scaler leaves a heavy-tailed column's extremes far out, while a mean-and-variance scaler fitted on dirty data inflates the standard deviation. A row in its own fit has `z` at most `sqrt(n - 1)` (a standard fact, not cited).
- Entity-days are not independent rows (a row's neighbours are often the same entity's other days), which also breaks the independence behind percentiles and the `n` rules (section 3). Fit-row scores of kNN, LOF and the one-class SVM need not distribute like new rows' scores, hence a separate calibration window for every detector. `LocalOutlierFactor(novelty=True)` is as sensitive to a dirty fit window as the one-class SVM (from the docs' novelty assumption). `Sigma` and the MCD core's covariance are assumed invertible. Treating `c(psi)` as a typical path length is an approximation. IF and MCD as the two detectors with a partial defence against contamination, and kNN with none documented, is a reading of the sources. The `offset_` range for the docs' toy is derived from its printed labels. A row extreme in no column is harder to isolate than the end rows even if the combination is impossible (illustrated by hand for the first cut only, section 5).
- LOF loses when sparse is the signal; the `m`-th-neighbour ranking failing under varying density extends the paper's argument about `DB(pct, dmin)` outliers (section 6). Duplicated entity-windows stress LOF; the source comment guards the zero-division only.
- The estimators take numeric arrays; categorical features must be encoded, and custom distances enter only through `metric='precomputed'` (the docs state the latter for LOF only).
- MCD does not protect against numerous or tightly clustered attack rows (the review states the breakdown value for a minority of replaced rows, not this case).
- The Gaussian-mixture density `g(x) = sum_j w_j Normal(x | mu_j, Sigma_j)` and the Gaussian exponent as minus half the squared Mahalanobis distance (textbook definitions; the scikit-learn mixture guide prints no formula). A GMM can absorb a contaminated cluster as a component; a component holding a handful of rows needs a human look; GMM log-density can be positive.
- The distance from a new row to the nearest DBSCAN core sample as a score (section 7).
- PCA reconstruction error is blind to rows extreme along the kept sheet; it differs from Mahalanobis by not dividing each direction by its variance (shown by hand for `corr = 0.9`).
- Fusion semantics: percentile against the calibration window as the normalisation, mean versus max of percentiles, the union bound on `N`, top-`k` truncation, and batch mode giving the same `N` on quiet and attack days. Also: one detector can fill a top-`k` list and ties at percentile 1.0 accumulate; the calibration window must be frozen, later than the fit window, assumed clean and exchangeable with the scored days; a within-day rank equals a calibration percentile only under that exchangeability; the tie-break rule and its detector order; in batch mode, one detector or in-day ranks fused by the max of ranks (their distribution is fixed by construction); max of percentiles for a second detector that exists to see what the first cannot, with the cut values and costs of section 15 (independence assumed). No fetched source reads on mean versus max or on rank fusion. How a window is vetted without labels is out of scope (M2's F4, M7's replay).

**scikit-learn behaviour not confirmed in the 1.9.1 docs or source.** - `OneClassSVM` time and memory scaling beyond the docs' "at best quadratic".
- The probabilistic-PCA reading of `PCA.score_samples` (the docs cite Bishop and Tipping; not followed up).
- Whether `IsolationForest` handles heavily duplicated rows beyond the `n_left` leaf correction.
- Code in `code/detectors.py` was syntax-checked but not executed (scikit-learn is not installed in the authoring environment); every call was read from the 1.9.1 docs.

---

**Verification note:** status `written`, not `verified`. The Step 8 memory-less verifier has run four times (rounds 1 to 4, below); round 5 is pending.

*Step 7 pass (2026-12-14).* Sources fetched and cited in this pass: 12 (9 papers and 3 source files).
- Papers read in full text from the PDF behind the landing page, with the record from Crossref unless noted: `liu2008isolationforest`, `breunig2000lof` (the SIGMOD 2000 version), `scholkopf1999novelty` (record from papers.nips.cc, which dates it NIPS 1999; the PDF header says MIT Press 2000), `hubert2017mcd`, `ester1996dbscan` (AAAI page), `sommer2010closedworld`, `zimek2013subsampling`. Abstract only, read from the OpenAlex record and checked against Crossref: `ramaswamy2000outliers` and `kriegel2011unifying`; every claim attached to those two is limited to what the abstract says.
- Source files at tag 1.9.1, fetched from raw.githubusercontent.com: `scikitlearn2026datasource`, `scikitlearn2026nnsource`, `scikitlearn2026mcdsource`. Statements about them come from reading the code, not from running it.
- Fetched and not cited: the scikit-learn 1.9 mixture user guide (it prints no formula); Crossref records of the 1999 FastMCD and 2001 Neural Computation papers (full texts unobtainable); the Springer page of Angiulli and Pizzuti 2002 (login redirect). The claims that would have used them stay unsourced or rest on `hubert2017mcd` and `scholkopf1999novelty`.
- Carried from the draft, not re-fetched: the 13 documentation entries and the 3 source entries (`_iforest.py`, `_lof.py`, `_elliptic_envelope.py`), access date 2026-12-14; not claimed verified by this pass.

*Flags resolved (the 7 `[VERIFY AT STEP 7]` occurrences).* The isolation-forest score and `c(n)`, the LOF definitions and the MCD definition match the fetched papers, and the one-class SVM decision function matched its paper (round 3 later dropped its printed formula, keeping what the docs state), so those flags were removed; the Gaussian-mixture density stays in Unsupported (no fetched source prints it).

*Draft Unsupported items settled from the 1.9.1 source:* `kneighbors(X)` removes the query row only when `X` is omitted; `MinCovDet(support_fraction=None)` uses `min(ceil(0.5 * (n_samples + n_features + 1)), n_samples)` rows; `RobustScaler` sets a zero IQR scale to 1. The unresolved items are in Unsupported.

*Sentences changed because of the survey:* the one-class SVM, 0.5-offset, LOF, `support_fraction`, MCD and probability passages, plus added sentences on `RobustScaler` with a zero IQR, the `kneighbors` source check, DBSCAN noise, masking and the semantic gap.

*Contradictions recorded:* 7 entries in Where the literature disagrees.

*Deferred to the course-wide sweep (none carries framing):* Rousseeuw's original MCD papers and the 1999 FastMCD paper; the 2001 Neural Computation version of the one-class SVM paper; a primary source on mean, max and rank combination of detector scores (the fusion rules stay in Unsupported).

*Step 8 round 1 (2026-12-14).* A memory-less verifier read the Step 7 text with no sources and no code: 46 tagged findings (7 high, 23 medium, 16 low) and 11 ambiguities. Fixed: mode terms, the worked example, arithmetic, notation. Stated as assumptions: the budget model, vetting, affine equivariance, window properties. Rejected: "every administrator is unsupported" (recomputed), the F7 wording in the opening scene, the "unverifiable from the file alone" list. No source fetched. Detail: `tmp/m3-round1-dispositions.md`.

*Step 8 round 2.* 25 tagged findings (1 high, 15 medium, 9 low), 12 unstated-assumption items, 9 ambiguities and an ordering note. Fixed: the ADR's fusion rule (max of percentiles), two named windows (fit and calibration), the flowchart leaves, the sign rule, several derivations and the notation. Rejected: the note and the disagreements describing earlier drafts (the audit trail is by design). No source fetched. Detail: `tmp/m3-round2-dispositions.md`.

*Step 8 round 3.* 50 findings in four parts: 9 skipped or unsupported derivations, 11 unstated assumptions, 21 inconsistencies, 9 ambiguities; all hand-computed arithmetic reproduced. The round consolidated instead of adding: `W`, `k`, `t`, `B` and `q` are defined once in the notation block (`tau` and `dM^2` renamed to stop collisions); exchangeability and the tie-break are each defined once; section 15's illustration, the ADR and the flowchart were rewritten to agree (the row's 1.0 on the Mahalanobis score is an assumed input, and the ADR chooses by data shape and says how it could be wrong); the sign rule is stated only where the docs state it. Deleted: the owner-note numbers, the kNN-and-LOF correlation claim, the one-class SVM paper formula, the kNN-mean variant, the code claims and one probe follow-up; the Verification note and Unsupported were shortened. Dispositions: 40 fixed, 7 stated as assumptions, 3 rejected or left (C21 rejected, the audit trail is by design; Part 1 item 8 and D8 already stated). No source fetched. Detail: `tmp/m3-round3-dispositions.md`.

Step 8 round 3 run on the round-2 text; fixes applied; round 4 pending.

*Step 8 round 4.* 52 findings in four parts (all arithmetic reproduced): 20 unstated assumptions, 12 skipped or unreproducible steps, 13 inconsistencies, 7 ambiguities; 42 fixed, 9 stated as assumptions, 1 rejected (numbering the headings: the Contents list fixes the numbers and the anchors are frozen). The round consolidated: the data-shape table is now the selection rule and the flowchart a five-leaf picture of it; percentile fusion is stated once as a reference-mode device and the exercise shapes are marked reference mode; the "cheap to review" premise became a bare scenario premise; symbols were made unique; a glossary of F-codes and module pointers follows the Contents. Deleted: 12 probes (28 to 16), the PCA eigenvalue identity, two unsourced claims and duplicated Unsupported text. No source fetched. Detail: `tmp/m3-round4-dispositions.md`.

Step 8 round 4 run on the round-3 text; fixes applied; round 5 pending.

**Next module:** [M4 · Peer groups](../04-peer-groups/README.md): compared with whom is an entity unusual? Density variation and pooled entities showed up in sections 6, 12 and 14; M4 builds the groups that fix them.
