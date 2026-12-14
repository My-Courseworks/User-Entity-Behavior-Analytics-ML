# M6 · Supervised triage with scarce, noisy labels

> **Module question:** How do you train a classifier when labels are few, biased and late?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** scikit-learn (pinned 1.9.1; every API page was fetched at the `/1.9/` path and showed 1.9.1, see [Docs](#docs)). XGBoost is a pointer to the owner's notes.
> **Domain spine:** the alerted set and its labelled subset on the primary spine, LANL `[real]`, as a labelling and split design. The CERT insider-threat family `[simulated]` appears only as a contrast. Dataset facts are M1's (pointers); this module makes none of its own. Every number is cited, a `Hand-computed illustration (not measured)` with the arithmetic shown, or `ASSUMED:` and listed under Unsupported; the opening scene's numbers are invented and say so.

## Contents

1. [Opening scene: the model that learned the queue](#opening-scene-the-model-that-learned-the-queue)
2. [The thought chain](#the-thought-chain)
3. [Where do labels come from, and what does each one leave out?](#where-do-labels-come-from-and-what-does-each-one-leave-out)
4. [Why average precision, and not accuracy or ROC-AUC?](#why-average-precision-and-not-accuracy-or-roc-auc)
5. [What does a precision cost in analyst-minutes?](#what-does-a-precision-cost-in-analyst-minutes)
6. [How do you split the data so the test score predicts next month?](#how-do-you-split-the-data-so-the-test-score-predicts-next-month)
7. [Can detector scores be features, and what leaks?](#can-detector-scores-be-features-and-what-leaks)
8. [How do you train on rare positives and still trust the probability?](#how-do-you-train-on-rare-positives-and-still-trust-the-probability)
9. [What must an alert say beyond a score?](#what-must-an-alert-say-beyond-a-score)
10. [Worked example: a labelling and split protocol on the spine](#worked-example-a-labelling-and-split-protocol-on-the-spine)
11. [Design exercise](#design-exercise)
12. [Where the literature disagrees](#where-the-literature-disagrees)
13. [Sources](#sources)

> **Terms and codes used before their sections** (forward references, no claim). Failure codes (syllabus 7.1): F2 time leakage; F5 cold start; F7 score read as verdict; F10 label bias; F11 metric mismatch; F12 opaque alert; F14 budget blow-out. Modules: M1 data (as-of join, dataset facts), M2 baselines, M3 detectors (batch mode fits on the day's own table, reference mode on an earlier fixed window), M4 peer groups, M5 retrieval, M7 evaluation (precision@k, audits, drift, replay).
>
> **Notation, defined once.** Three populations. *All windows*: `W` a day, attack share `pi_W`. The *alerted set* `A`: the windows the first-stage detector flags, `N_A = q x W` a day (`q` the flagged fraction) with `N_A > k`, a share `pi_A` of them attacks. The *labelled subset* `L`: the windows an analyst read and gave a verdict, at most `k` a day, chosen by the **old queue's order** (the top `k` of `A`); `y = 1` (malicious) or `0` exists only on `L`. The second-stage model re-ranks `A` and the analyst reads the top `k` of its order; its benefit exists only because `N_A > k` (if `N_A <= k` everything is read and order changes nothing). Other symbols: score `s`, threshold `tau`, counts `TP`, `FP`, `FN`, `TN`; `P`, `R`, `tpr`, `fpr` are defined in section 4 and `P_k` is the precision of the `k` windows read. Alert budget (syllabus 7.3): `t` analyst minutes per alert, `C = N_A x t`, `B` triage minutes a day, `k = floor(B / t)`. `W`, the attacks a day and `t` are `ASSUMED:` constant. `T0` to `T4` are stage boundary days and `g` a gap in days (section 10).

---

## Opening scene: the model that learned the queue

*An illustrative scene: every number in it is invented.*

The team had three months of analyst verdicts from the nightly queue of the unsupervised detectors (M3): about 4,000 closed alerts, a few dozen marked malicious. They trained a random forest on entity-window features plus the detector scores, split the rows at random into five folds, and reported 99.8 percent accuracy and a ROC-AUC of 0.98. The release review took ten minutes.

In production the model's top alerts were the same entities the old queue had always shown: the backup account, the administrator on patch night, the new laptop. The quarter's few real incidents had been found by other means, and none sat in the labelled set, because none had ever been alerted. Each alert carried one number, "risk 0.91", and the analyst could not tell whether it meant 91 percent likely or top 9 percent. By Friday the queue was ignored again.

Nobody had made an arithmetic mistake. The labels were the verdicts of a process that only looks where the old detector pointed; the split put the same entities and weeks on both sides; the metric rewarded ranking the quiet majority; the probability had never been checked; and the alert said nothing an analyst could act on. The model had learned the labelling process.

> **Failure mode (the module in one line):** treating who got labelled as who is malicious (F10), not "the classifier overfit".

---

## The thought chain

**Root thought.** M3 ends with scores that rank rarity and say nothing about malice (F7). The only verdicts we have are the ones analysts wrote and a red team planted, so the natural next step is to learn a verdict function from them. But those labels are few, come from a process that chose what to look at, and arrive days after the event. Every later step (metric, split, probability, explanation) has to be chosen knowing that.

**The tree.**
- Before any model, we need to know what a label is: **who wrote it, over which windows, and when it arrived** (section 3, beat: 48 verdicts a day in 10,000 windows).
- With about 20 attack windows a day in 10,000, accuracy looks good for any model and ROC-AUC rises when quiet windows are added, so we need a metric that sees the imbalance: **average precision** (section 4, beat: a 90 percent hit rate that is 15 percent precise).
- A metric is not a cost: **precision at the operating point converts to analyst-minutes**, and a re-ranking helps only because the alerted list is longer than the reading capacity (section 5, beat: 118 alerts against a 48-alert day).
- A random split lets the same entity and the same week sit on both sides, so we need **time and entity splits** (section 6, beat: a compromised account on day 8).
- M3's scores are tempting features, but the old queue's selection restricts which rows have labels, so we need to know **what stacking leaks** (section 7).
- Reweighting for imbalance shifts the probabilities, and an uncalibrated "0.91" invites F7 again, so we need **calibration** (section 8).
- A calibrated number is still not enough to act on, so we need **what the alert says** (section 9, F12).
- Then one protocol on the spine, as a design (section 10).

---

## Where do labels come from, and what does each one leave out?

*Plain question: someone wrote "malicious" next to a window; who was that, what did they look at, and when did we learn it?*

Four label sources reach a security team: analyst verdicts on alerts, red-team events, rule hits and (CERT `[simulated]`) an answer key. Each covers and misses something different; section 10 gives each its trust level and the reason.

**Selective labels.** The observed outcomes are a consequence of earlier choices of human decision-makers, so the labelled instances are not a random sample [lakkaraju2017selective]. Here the decision-maker is the queue: only a window the old queue ranked in its top `k` gets a verdict, so a model trained on those rows learns what the old queue ranks high, and its held-out score on more verdicts measures that.

*Hand-computed illustration (not measured).* `W = 10,000` windows a day, `N_A = 118` (section 4's detector), `k = 48` (`ASSUMED:`, section 5; `ASSUMED:` analysts read exactly `k` a day, one correct verdict each, none carried over). `L` is at most 48 / 10,000 = 0.0048 of all windows (99.52 percent get no verdict) and 48 / 118 = 0.41 of `A`. Reading "no verdict" as `y = 0` makes the 9,952 unread windows (9,882 unalerted, 70 alerted) negatives by default, wrong wherever an attack went unalerted or ranked low. The literature names this pair of problems sampling bias and label inaccuracy (labels "inaccurate, unstable, or erroneous") [arp2022dosdonts].

**Labels are late.** A window from day 10 judged on day 13 had no label on day 10; a model fitted on day 12 must not use it. Each row therefore carries the event day and the `verdict_day` it became known, and a model fitted on a given day uses only rows with `verdict_day` on or before it (M1's as-of join; section 6 places the boundary). Rows whose verdict is pending are dropped from training, not read as negative; this keeps the fast verdicts, which biases the set if slow verdicts are more often malicious. The drift of the attack mix is M7's [arp2022dosdonts].

**What to do about it.** Two moves, in order of cost:
1. **Say what population the model is valid for.** A model trained on `L` is a second-stage triage of `A`: it re-ranks the alerted list, cannot detect what the first stage never flagged, and has labels only for windows the old order put on top. Its evaluation is on `L` only (own reasoning).
2. **Verify labels, and sample the unread.** The security-ML literature recommends verifying labels, for instance "by manually investigating false positives or a random sample" [arp2022dosdonts]. Sampling unalerted windows to estimate the missed rate cannot work at this scale: the detector misses 2 attacks among 9,882 unalerted windows (rate 0.0002), so 20 sampled windows expect 20 x 2 / 9,882 = 0.004 attacks. By the rule of three (finding none in `n` windows bounds the rate below about 3 / `n` at 95 percent; own reasoning), a bound of 0.001 needs 3,000 windows, 30,000 minutes, 62 days of the 480-minute budget; audit sizing is M7's. The cheap step is inside `A`: read a random 20 of the 70 unread alerted windows; if their attack share were near `pi_A` = 0.153 (`ASSUMED:`) about 20 x 0.153 = 3 are attacks, and these are the windows the model must re-rank. Such reads reduce `k` only if you subtract their minutes from `B`; here they are staffed separately (`ASSUMED:`) and `k` stays 48.

> **Interview probe (Defend):** A classifier trained on analyst verdicts reaches 0.97 average precision on held-out verdicts. Why does that say almost nothing about attackers the old queue never showed? *Follow-up:* name one cheap data-collection step that gives the missing denominator, and say why it beats sampling unalerted windows.

> **Interview probe (Implement):** Write the rule for which rows a model fitted on day `d` may train on, given event day and `verdict_day`. *Follow-up:* what happens to a window from day `d - 1` whose verdict is pending?

> **Spine:** `L` is 0.0048 of windows and 0.41 of `A`; it is why the model is a second-stage triage and fixes the population every later number is computed on.

> **Stack at a glance:** none: labelling is data design. The label-time rule is an as-of condition (M1).

> **Tradeoff (the ledger entry):** training and evaluating on `L` costs any claim about attackers the first stage never flagged or alerted windows no analyst read; accepted because the labels exist nowhere else and claiming more would be F10.

> **Alert budget:** labelling adds no alerts: the `k` verdicts a day are the triage the budget already pays for (`k x t = B`); extra reads cost `t` each.

---

## Why average precision, and not accuracy or ROC-AUC?

*Plain question: with about 20 attack windows a day in 10,000, which number tells me a detector is good?*

**The counts.** At a threshold `tau`, flag every window with `s >= tau`. Then:
- accuracy = (TP + TN) / (TP + FP + FN + TN)
- recall `R` = `tpr` = TP / (TP + FN): the share of attack windows caught
- precision `P` = TP / (TP + FP): the share of alerts that are real
- `fpr` = FP / (FP + TN): the share of quiet windows flagged

Sweeping `tau` traces two curves: ROC is `tpr` against `fpr`; the precision-recall (PR) curve is `P` against `R`. ROC-AUC is the area under the first. Average precision (AP) summarises the second as "the weighted mean of precisions achieved at each threshold, with the increase in recall from the previous threshold used as the weight": AP = sum over thresholds of (`R_n` - `R_(n-1)`) x `P_n`, not interpolated [scikitlearn2026avgprecision]. A random ranking has AP equal to the fraction of positives in the evaluated set [scikitlearn2026modeleval].

*Hand-computed illustration (not measured).* `W = 10,000` windows a day, 20 attack windows (`pi_W = 0.002`, `ASSUMED:`) and 9,980 quiet ones. A detector (`ASSUMED:` operating point) catches 90 percent of attacks, `TP = 18`, at `FP = 100` false alarms, so `fpr = 100 / 9,980 = 0.010`. On the ROC plot that is the point (0.010, 0.90), near the top-left corner. Its 118 alerts are the alerted set `A`. But:
- precision = 18 / (18 + 100) = 0.153 = `pi_A`: 100 of 118 alerts (about five in six) are wrong;
- accuracy = (18 + 9,880) / 10,000 = 0.9898, *below* the 0.998 of the model that flags nothing (9,980 / 10,000);
- AP of a random ranking is 0.002.

The base-rate fallacy in one picture: a low false-positive rate can still mean many more false alarms than true ones when the quiet class dominates. The pitfalls paper says the same ("100 false positives for every 99 true positives" at 1:100, which reproduces only if 1:100 is positives to negatives) [arp2022dosdonts]; for intrusion detection the false alarm rate was shown earlier to be the limiting factor [axelsson2000baserate].

**Why ROC-AUC flatters.** `fpr` divides by the number of quiet windows, so adding easy quiet windows lowers `fpr` without changing how the alerts look to the analyst. The PR view keeps the alert list as the unit: on skewed data PR curves give "a more informative picture", yet on one fixed test set a curve dominates in ROC space if and only if it dominates in PR space, so the two agree whenever one model beats another everywhere [davis2006relationship].

*Hand-computed illustration (not measured).* Six windows ranked by score, labels `1 0 1 0 0 0`. AP: the positives sit at ranks 1 and 3, recall steps by 0.5 each time, precision at rank 1 is 1 and at rank 3 is 2/3, so AP = 0.5 x 1 + 0.5 x 0.667 = 0.833. ROC-AUC: 2 positives x 4 negatives = 8 pairs; the first positive beats all 4 negatives, the second beats the 3 ranked below it: 7/8 = 0.875 (the pair count, ties counting half and none here, is this module's reading of the area). Now append 1,000 more negatives, `ASSUMED:` ranked *below* every positive. AP is still 0.833, because every positive keeps its rank and precision. ROC-AUC becomes 1 - 1/(2 x 1,004) = 0.9995. Both were computed by hand and recomputed in Python without scikit-learn.

Two cautions: (1) AP is tied to the prevalence of the evaluation set: precision and recall "can be misleading if the prevalence of the minority class is inflated, for example, due to sampling bias"[arp2022dosdonts]; `roc_auc_score(..., max_fpr=...)` returns the standardised partial AUC over `[0, max_fpr]` [scikitlearn2026rocauc]. (2) Do not interpolate PR points: AP "is not interpolated" and is not the trapezoidal area [scikitlearn2026avgprecision]. So report AP with its prevalence beside it, and the PR curve from `precision_recall_curve` [scikitlearn2026prcurve].

> **Interview probe (Derive):** 20 attacks in 10,000 windows, a detector with `TP = 18` and `FP = 100`. What are its `tpr`, `fpr` and precision, and what `FP` would give precision 0.5? *Follow-up:* at the same `fpr` and `tpr`, what is the precision if the attacks halve to 10?

> **Interview probe (Defend):** A model has ROC-AUC 0.99 and AP 0.05. Is that possible, and which number should gate a release? *Follow-up:* how do you change the six-window toy so that ROC-AUC rises and AP stays put?

> **Spine:** on `A` the prevalence is `pi_A` = 0.153 against `pi_W` = 0.002 on all windows, so an AP over `A` or `L` is not an AP over all windows; each is reported with its prevalence.

> **Stack at a glance:** `average_precision_score(y_true, y_score)`, `precision_recall_curve`, `roc_auc_score(..., max_fpr=None)` [scikitlearn2026avgprecision; scikitlearn2026prcurve; scikitlearn2026rocauc].

> **Tradeoff (the ledger entry):** AP as the release metric costs comparability across test sets with different prevalence; accepted because ROC-AUC and accuracy rise when quiet windows are added without changing any alert.

> **Alert budget:** AP does not give `N_A`; it ranks. Section 5 turns a point on the curve into `N_A`, `C` and wasted minutes.

---

## What does a precision cost in analyst-minutes?

*Plain question: the detector alerts more windows than analysts can read; what does re-ordering the list buy?*

The first-stage detector alerts the set `A`: `N_A = q x W` windows a day, a share `pi_A` of them real, so `TP_A = pi_A x N_A`. Reading all of `A` would cost `C = N_A x t` minutes, of which `(1 - pi_A) x N_A x t` are wasted. Analysts read only `k`. The second-stage model re-orders `A` and the analyst reads its top `k`; if those `k` have precision `P_k`, then `TP = P_k x k`, the wasted time is `(1 - P_k) x k x t`, and recall is `R_all = P_k x k / (pi_W x W)` against all attacks and `R_A = P_k x k / (pi_A x N_A)` against the attacks inside `A`. `TP` cannot exceed the attacks in `A`, so `P_k <= pi_A x N_A / k` (own reasoning from the definitions).

*Hand-computed illustration (not measured).* Continue section 4's point: `N_A = 118`, `q = 0.0118`, `pi_A = 18 / 118 = 0.153`. With `t = 10` minutes and two analysts of 240 minutes (`ASSUMED:`), `B = 480` and `k = 48`. Reading all of `A` costs `C = 1,180` minutes, 2.46 times capacity, and `100 x 10 = 1,000` are wasted. The old order's top 48 held, `ASSUMED:`, 7 attacks a day (`P_k = 7 / 48 = 0.146`, `R_all = 7 / 20 = 0.35`). If the model's top 48 held `P_k = 0.25` (`ASSUMED:`): `TP = 12`, wasted = `36 x 10 = 360` minutes, `R_all = 12 / 20 = 0.6` (also `0.25 x 48 / (0.002 x 10,000)`), `R_A = 12 / 18 = 0.667`. The ceiling is `P_k <= 18 / 48 = 0.375`, because only 18 of the 20 attacks are in `A`. Without `N_A > k` there is nothing to gain: if `N_A = 48`, every order shows the analyst the same 48 windows. How good the top of the list must be depends on `k`; the metric and protocol at `k` are M7's (precision@k), while AP summarises the whole curve.

> **Interview probe (Derive):** With 20 attacks a day, `A` holding 18 of them, `t = 10` and `B = 480`, what is the highest `R_all` a queue of `k = 48` can reach, and what `P_k` gives `R_all = 0.6`? *Follow-up:* what does that say about adding analysts versus improving precision?

> **Spine:** `k = 48` and 20 attacks a day are the numbers the rest of the module uses; they change the cut, not the model.

> **Stack at a glance:** `precision_recall_curve` lists `P` and `R` at every threshold [scikitlearn2026prcurve]; the alerts at a row number `R x (positives) / P`, so choosing the row with at most `k` alerts is a lookup.

> **Tradeoff (the ledger entry):** sizing the cut to `k` costs recall on the attacks ranked below row 48; accepted because alerts beyond capacity are ignored (F14, M7).

> **Alert budget:** this section is the conversion: `C = N_A x t` for all of `A`; for the top `k`, wasted = `(1 - P_k) x k x t`.

---

## How do you split the data so the test score predicts next month?

*Plain question: which rows may the model see when I score it, so that the score is honest about the day after deployment, and about an entity it has never met?*

*Hand-computed illustration (not measured).* A random K-fold split can put day 8 of an entity in the training fold and day 9 in the test fold. Ten days, an entity E1 compromised on days 8 and 9, 50 other entities: random folds put day 8 of E1 in train and day 9 in test: the model learns E1's fingerprint and "finds" day 9. A time split trains on days 1 to 7 and tests on days 8 to 10: the model has seen no positive for E1 and must score day 8 cold. The random split measures memory; the time split measures the deployment case.

**Time.** The literature's rule: every training object is strictly earlier than every test object; violating it "inflates the results by including future knowledge in the classifier" [pendlebury2019tesseract]; the security-ML pitfalls call this *temporal snooping* [arp2022dosdonts]. Positives and negatives in a test slot should come from the same time window, and the test set should keep a realistic ratio [pendlebury2019tesseract]. For us, label time adds a **gap**: each window's labels are those that have arrived `g` days after the window ends (`verdict_day <= window end + g`), where `g` is the 95th percentile of verdict latency (7 days in the exercise, `ASSUMED:`) and the slowest 5 percent of verdicts are ignored. The model is fitted after the training window's gap, and test labels are the verdicts that arrived after the test window's own gap. `TimeSeriesSplit` trains on earlier folds and tests on the next, with `gap` excluding samples before the test set; its `gap` is a *count of samples*, not days, and it asks that samples be "equally spaced" [scikitlearn2026timeseriessplit]; entity-windows are many per day with `W` varying, so the day-boundary mask of section 10 is clearer (own reasoning).

**Entity.** If a feature proxies the entity (its usual volume, its role), a split that shares entities rewards memorising them, and a new entity has no history (F5, M2). `GroupKFold` guarantees that each group "will appear exactly once in the test set across all folds" [scikitlearn2026groupkfold]. The group can be the **incident** (all windows of one campaign) so one attack never straddles the boundary (own reasoning).

| Question | Split | What a good score means |
|---|---|---|
| Next month, same entities | time only | the model generalises forward on entities it has history for |
| A new entity | entity groups only | the model works without per-entity memory (cold start) |
| New month and new entities | both (a manual mask: training-window rows whose entities are in `E_train`; test rows after the gaps whose entities are outside `E_train`) | the harshest case; report it beside the others |

The combined mask is built by hand (own reasoning). Look-ahead inside *features* is M1's mechanism [kaufman2012leakage]; here we guard the *rows*.

> **Interview probe (Defend):** Your five-fold random CV gives AP 0.62 and the first month in production gives 0.20. List three reasons the split inflated it. *Follow-up:* which of them does `GroupKFold` fix and which does only a time split fix?

> **Interview probe (Implement):** Write the train, gap and test mask for entity-windows with columns `day`, `entity`, `verdict_day`. *Follow-up:* why is `TimeSeriesSplit(gap=7)` not "a seven-day gap" here?

> **Spine:** the compromised account on day 8 is the red-team or insider case in miniature; a random split would have told us the model finds it.

> **Stack at a glance:** `TimeSeriesSplit(n_splits, gap, test_size)` and `GroupKFold(n_splits)` [scikitlearn2026timeseriessplit; scikitlearn2026groupkfold].

> **Tradeoff (the ledger entry):** time and entity splits cost sample size (fewer positives per fold) and higher variance; accepted because a random split rewards memorising entities and weeks.

> **Alert budget:** an honest split sets the AP, hence the `P_k` you promise (section 5); an inflated one promises a wasted-minutes figure the queue cannot deliver.

---

## Can detector scores be features, and what leaks?

*Plain question: M3's detectors already score every window; why not feed their scores to the classifier as features?*

That is **stacking**: a second-level model whose inputs are the outputs of first-level models, which Wolpert (as read in the 1990 preprint) trains on the guesses of the first-level generalizers "when taught with part of the learning set and trying to guess the rest of it" [wolpert1992stacked]. scikit-learn's `StackingClassifier` trains the final estimator on "cross-validated predictions of the base estimators", and warns of "a very high risk of overfitting" with `cv="prefit"` if the models were trained on the same data [scikitlearn2026stacking]. Both describe supervised first-level learners; for unsupervised detectors the principle is applied by analogy (own reasoning): the score the classifier trains on must be produced the way it will be in production.

The **feature detector** here is an M3 detector in reference mode (fitted on `[T0, T1)`, frozen, applied forward). `ASSUMED:` it is not the queue's detector, which runs nightly and chose the rows in `L`, and its fit window is free of attack activity (F4; nothing here checks it). Two leaks specific to detector scores:
1. **Batch-mode or in-sample score.** A percentile computed on the day's own table (batch mode) uses the whole day, including rows after the prediction time (F2); and M3 notes that for kNN, LOF and one-class SVM the fit rows are the model, so scores on fit rows need not distribute like new rows' (M3's claim). Use a detector fitted earlier than the rows it scores (own reasoning).
2. **The old queue selected the rows.** Verdicts exist only for windows the queue ranked in its top `k` (section 3), so within `L` the queue's score has a narrow, high range. A model that gets that score, or a feature correlated with it, learns its link to the label over that restricted range (range restriction, own reasoning), then must rank the 70 unread alerted windows a day that sit outside it. The check is the baseline of ranking by the old queue's percentile alone on the same test rows: if the model does not beat it, the extra features added nothing.

A detector score is also not a probability (M3's F7 argument [kriegel2011unifying]); in a stack it is one more number the final model has to calibrate (section 8).

> **Interview probe (Defend):** You add the Isolation Forest percentile, computed over the full month's table, as a feature and AP jumps. What leaked, and how do you rebuild the feature? *Follow-up:* the labelled rows are the old queue's top `k`; what does that do to the score's apparent link with the label, and to its use on the unread windows?

> **Stack at a glance:** `StackingClassifier(estimators, final_estimator, cv)` fits the final estimator on `cross_val_predict` outputs [scikitlearn2026stacking]. Time-ordered folds need your own mask (section 6).

> **Tradeoff (the ledger entry):** a detector fitted earlier costs its fit window as training days; accepted because batch and in-sample scores leak the future (F2) or the fit rows.

> **Alert budget:** stacking changes `P_k` at a given `k`, not `W`; each extra detector adds scoring cost but no analyst time.

---

## How do you train on rare positives and still trust the probability?

*Plain question: reweighting helps the model see the rare class, but what does its output number then mean?*

**Handling imbalance (reuse).** Resampling and weighting are covered in the owner's imbalanced-classification note. `class_weight="balanced"` sets weights "inversely proportional to class frequencies in the input data as n_samples / (n_classes * np.bincount(y))" in `RandomForestClassifier` and `HistGradientBoostingClassifier` [scikitlearn2026rf; scikitlearn2026hgb]. They train on `L`, not on all windows. *Hand-computed illustration (not measured):* section 5 assumed 7 attacks a day among the 48 read, so a labelled day has 7 positives and 41 negatives: the positive weight is 48 / (2 x 7) = 3.43, the negative weight 48 / (2 x 41) = 0.585, a ratio of 41 / 7 = 5.86. The learners are the owner's notes (Ensemble Learning); XGBoost is a pointer.

**What it does to the number.** Undersampling "modifies the priors of the training set and consequently biases the posterior probabilities of a classifier"; the bias "does not affect the ranking order" but "significantly impacts the classification accuracy and probability calibration" [dalpozzolo2015calibrating]. Weighting changes the priors in another form (own reasoning), and also changes the fitted trees, so unlike a post-hoc correction it can change the ranking. *Hand-computed illustration (not measured; idealised, the model learns the weighted posterior exactly):* weighting counts each positive 5.86 times as much as a negative, so at a given input the model sees odds 5.86 x the true odds. A window whose true attack probability is 0.10 has odds 1/9 = 0.111; the model's odds are 0.651, a probability of 0.394. The repair divides the odds by 5.86.

**Calibration** asks that among windows scored `p`, about a fraction `p` are malicious. The check is a reliability table: bin the predictions and compare the mean prediction with the observed rate per bin [scikitlearn2026calibrationcurve]. In Niculescu-Mizil and Caruana's study, boosted trees and SVMs push probability mass away from 0 and 1 and naive Bayes toward them [niculescumizil2005predicting]; that this holds for `HistGradientBoostingClassifier` is assumed by analogy, so the reliability table decides.

Two correction methods, fitted on the **calibration window**, a block of days after the training window and its gap and before the test window (section 10). **Sigmoid (Platt):** fit `p = 1 / (1 + exp(a f + b))` on the raw output `f` by maximum likelihood, with `a < 0` when a larger `f` means more malicious [platt1999probabilistic; scikitlearn2026calibration]. **Isotonic:** a non-decreasing step function minimising the squared error `sum (y_i - f_i_hat)^2` [scikitlearn2026calibration]. The docs say isotonic "tends to overfit" when samples are few and is not recommended when calibration samples are "≪1000" [scikitlearn2026calibratedcv]. With a rare class the positives matter more than the rows (own reasoning): 14 calibration days (`ASSUMED:`) x 7 positives = 98 positives in 14 x 48 = 672 rows, few for isotonic's many steps, so sigmoid is the default (the docs' imbalance caveats are under Where the literature disagrees).

**Fit the calibrator on held-out rows.** The SVM output on its own training examples is "a biased estimate" for fitting the sigmoid [platt1999probabilistic]; the docs require data "disjoint" from the fitting data and offer `FrozenEstimator` for a fitted model, whose calibration then uses all data passed to `fit` [scikitlearn2026calibratedcv]. The default `cv` is stratified K-fold, not time-ordered, so calibrate a frozen model on the calibration window, which `ASSUMED:` holds both classes (98 positives). Sigmoid keeps the ranking; isotonic introduces ties and can change ranking metrics [scikitlearn2026calibration]. The release check is the reliability table plus the positives in each bin.

**Calibrated for whom?** A probability of 0.30 calibrated on verdicts means 30 percent of windows like this *in `L`* were judged malicious, not of `A`. On a calibrated model the expected hits among the top `k` are the sum of their probabilities: if the top 48 average 0.25, expect 12 (own reasoning), the number section 5 assumed. `ASSUMED:` calibration fitted on `L` holds for the model's top 48, which include unread windows, and from the calibration window to later days; the gate checks it only on `L`.

> **Interview probe (Defend):** `class_weight="balanced"` raises your AP and your probabilities now read 0.39 for windows that are attacks 10 percent of the time. Why, and what do you do? *Follow-up:* which number is unchanged by a sigmoid repair, and which changes?

> **Interview probe (Implement):** Calibrate a fitted `HistGradientBoostingClassifier` on a later window and show the reliability check. *Follow-up:* with 98 positives in the calibration window, sigmoid or isotonic, and why?

> **Spine:** the calibration window sits between training and test (section 10). It sets the cut `p*` at which a typical day (pooled over calibration days) has at most `k` windows of `A` above it.

> **Stack at a glance:** `class_weight` on `RandomForestClassifier` and `HistGradientBoostingClassifier`, `CalibratedClassifierCV(FrozenEstimator(model), method="sigmoid"|"isotonic")`, `calibration_curve(y, p, n_bins, strategy="quantile")` (equal-count bins; empty bins dropped) [scikitlearn2026rf; scikitlearn2026hgb; scikitlearn2026calibratedcv; scikitlearn2026calibrationcurve].

> **Tradeoff (the ledger entry):** a calibration window costs positives taken away from training; accepted because an uncalibrated "0.91" repeats the F7 error with a supervised label on it.

> **Alert budget:** calibrated probabilities let the cut be chosen from `B` (`p*` above); the sum of the probabilities above it is the expected hits.

---

## What must an alert say beyond a score?

*Plain question: the analyst opens alert #7; what do they need in front of them to decide in a few minutes?*

A study of SOC analysts reported black-box alarms and lack of explainability and context among the limits of security tools, proposed five properties of actionable alarms (Reliable, Explainable, Analytical, Contextual, Transferable), and says analysts "should know when to trust the system's predictions and when to apply their own judgment" [alahmadi2022falsepositives]. Reading that as a card (the layout is this module's design, own reasoning):

| Field | Answers | Source in the course |
|---|---|---|
| Entity, window, the events behind it | what happened, so the analyst can open the raw records | M1 |
| Why: the two or three features furthest from the entity's own baseline and from its peers, in analyst units ("14 new destination hosts; median 2 for this user, 3 for peers"). This is a baseline and peer comparison, not an explanation of the model's output | what is unusual compared with whom | M2, M4 |
| Context: role, work hours, known change windows | whether the unusual thing is expected | design input (Alahmadi's contextual) |
| The model's score, its calibrated probability and the queue rank | how much to worry | section 8 |
| Similar past alerts and how they were closed | what happened last time | M5 retrieval (pointer) |
| Verdict form: malicious, benign trigger (a true observation explained by legitimate behaviour), false alarm | recorded for analysts; most of what practitioners call false positives are benign triggers [alahmadi2022falsepositives]; training uses only `y = 1` or `0` (section 10) | design |

**Why a feature-importance chart is not this.** A global importance chart says what the model uses across all windows; the analyst needs a reason for *this* window, in units they know. The card claims no model explanation: the classifier consumes the detector score, so its output is not decomposable to raw inputs without a method this module does not teach (SHAP and LIME are a pointer to the owner's interpret-ml-models note). An attribution naming the detector score would explain the alert by what made it an alert (own reasoning).

> **Interview probe (Defend):** The importance chart shows `n_new_dest_hosts` first. Does that help the analyst on alert #7? *Follow-up:* what should the card show instead, and which two modules supply it?

> **Stack at a glance:** none for the card.

> **Tradeoff (the ledger entry):** a card with baseline, peers and context costs feature-store work and a join per alert; accepted because an alert with only a score is F12.

> **Alert budget:** the card sets `t`. `ASSUMED:` it shortens triage per alert from 10 minutes to a lower number; the size is not measured, and the study reports validation as a tedious task that can cause burnout [alahmadi2022falsepositives]. Since `k = floor(B / t)`, a lower `t` raises `k` and moves the cut of section 5.

---

## Worked example: a labelling and split protocol on the spine

*A design, not a result: no dataset fact below beyond M1's, and no number is read off LANL `[real]`. CERT `[simulated]` appears once, as a contrast.*

**The decision.** Train a second-stage triage model that re-ranks `A`, the alerted list of M3's detectors. Verdicts exist only for `L`, so it is trained on `L` and evaluated as a re-ranking of the labelled rows; it also scores the unread alerted windows, where nothing checks it offline, and recall over *all* windows is M7's. The card records three verdict classes (section 9); the model uses `y = 1` or `0`.

**Labels** (trust levels, with the reason; `ASSUMED:` verdicts are correct, the second-analyst rule being the only check, and its extra minutes are outside `B`):

| Label | Used as | Trust and why |
|---|---|---|
| Analyst verdict malicious, second analyst agrees | `y = 1` | highest: verified, as the pitfalls paper recommends [arp2022dosdonts]; the second-analyst rule is this design's own |
| Analyst verdict benign trigger or false alarm | `y = 0` | medium: the analyst looked |
| Red-team event windows (LANL `[real]`; M1's claim: authentication-derived compromise events only [kent2015lanl]) | `y = 1` for windows that were alerted and read (`ASSUMED:` no second analyst needed); otherwise a recall check only | coverage is narrow, so a model could learn authentication shape only |
| Windows not read: unalerted, and the `N_A - k` alerted ones no analyst reached | unlabelled | never "negative by default" (section 3); any audit of them is M7's and is not used as training rows here |
| Rule hits as labels | excluded | the classifier would learn the rule |
| CERT `[simulated]` answer key | not used for training | complete by construction, so no evidence about the incompleteness of real labels (M1's claim [lindauer2020insider]) |

**Timeline** (symbolic days; `g` is the 95th-percentile verdict latency; a window's labels are the verdicts that arrived by its end plus `g`):

| Stage | Window | Use |
|---|---|---|
| Detector fit (M3 reference mode, frozen) | `[T0, T1)` | scores feature columns |
| Classifier training | `[T1, T2)`, `verdict_day <= T2 + g` | fit with `class_weight`; pending rows dropped |
| Gap | `[T2, T2 + g)` | the training window's verdicts arrive; the model is fitted at its end |
| Calibration | `[T2 + g, T3)`, `verdict_day <= T3 + g` | `FrozenEstimator` sigmoid fit |
| Gap | `[T3, T3 + g)` | the calibration window's verdicts arrive |
| Test | `[T3 + g, T4)`, `verdict_day <= T4 + g` | untouched until the gate; labels after the window's own gap; entities outside the training set for the second report |

```python
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.frozen import FrozenEstimator
from sklearn.metrics import average_precision_score

# rows: L, final verdicts; day, verdict_day, entity (or incident id), y, X, old_score are arrays;
# old_score is the old queue's percentile; T1..T4, g, k, N_A are numbers.
train = (day >= T1) & (day < T2) & (verdict_day <= T2 + g)       # verdicts still pending are dropped
cal   = (day >= T2 + g) & (day < T3) & (verdict_day <= T3 + g)   # ASSUMED: holds both classes
test  = (day >= T3 + g) & (day < T4) & (verdict_day <= T4 + g)
test_new = test & ~np.isin(entity, entity[train])                # new entities only

clf = HistGradientBoostingClassifier(class_weight="balanced").fit(X[train], y[train])
cal_clf = CalibratedClassifierCV(FrozenEstimator(clf), method="sigmoid").fit(X[cal], y[cal])
p = cal_clf.predict_proba(X)[:, 1]

for name, rows in [("test", test), ("test_new", test_new)]:       # print each AP with its prevalence
    print(name, y[rows].mean(), average_precision_score(y[rows], p[rows]),
          average_precision_score(y[rows], old_score[rows]))      # model AP, then old-order AP

m = int(test.sum() * k / N_A)                                    # the share of the list an analyst reads
prec_at_m = y[test][np.argsort(-p[test])[:m]].mean()             # observed, not summed probabilities
frac_pos, mean_pred = calibration_curve(y[test], p[test], n_bins=5, strategy="quantile")
```

**Gate** (design, own reasoning; thresholds are set by the exercise, and any number here is `ASSUMED:`). Release only if, in this order: (1) the model's AP on `test` and on `test_new` beats the old order's AP on the same rows by more than a noise margin, both printed with their prevalence; the margin has the form 2 x the standard deviation of the per-day AP difference over the test days (one day has about 7 positives, so a day's AP is noisy); (2) `prec_at_m`, the observed precision of the `m` highest-scored test rows, meets the precision section 5 needs; it is measured on the old queue's reads, and the live precision on the model's own reads is M7's; (3) the reliability table shows each quantile bin's observed rate within a stated tolerance of its mean prediction, with a stated minimum of positives per bin.

> **Decision record: are unread windows negatives?** *Chosen:* no, they are unlabelled; the model trains on `L` and claims nothing elsewhere. *Why:* labelling 99.5 percent of windows `y = 0` (9,952 of 10,000) teaches the model that whatever the old queue did not read is safe. *What would change it:* M7's audit design showing a negligible missed rate over a long period; then weak negatives with a lower weight are defensible. *Cost:* the reads that evidence needs, and a model silent about unread windows.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** You inherit 90 days of verdicts on a nightly queue with `W = 10,000`, `N_A = 118`, `k = 48`, `t = 10` and `B = 480`, 7 malicious verdicts a day and `pi_W = 0.002` (all `ASSUMED:`, section 5). Verdicts arrive a median of 2 days after the alert and 95 percent within 7 days (`ASSUMED:`); the red team ran in days 40 to 50 on authentication events only. Write the **labelling and split protocol**:

1. **Labels you trust and why:** a table of sources with the class each becomes (`y = 1`, `y = 0`, unlabelled, excluded), the second-analyst rule, and whether a random audit of unalerted windows is worth its minutes (the expected attacks it finds, by hand).
2. **The train/test boundary in time and by entity:** the dates of the detector-fit, training, gap, calibration and test windows for the 90 days, `g`, and whether the test report is time-only, entity-only or both, with the reason for each choice.
3. **Which metric gates a release:** AP against which baseline, the prevalence printed beside it, the noise margin, and the minimum `P_k` so that wasted minutes `(1 - P_k) x k x t` stay under a stated limit, computed by hand.
4. **The calibration check:** method (sigmoid or isotonic) with the positives count of your calibration window that justifies it, the number of bins, the minimum positives per bin, and the tolerance beyond which you hold the release.

**Why this exercise matters.** Each choice costs analyst-minutes or claims you may not make; the protocol is where F10, F11 and F2 are closed or inherited.

---

## Where the literature disagrees

- **PR beats ROC.** This module says AP, not ROC-AUC, gates the release. The sources do not say ROC is wrong: Davis and Goadrich show "a curve dominates in ROC space if and only if it dominates in PR space" and that "algorithms that optimize the area under the ROC curve are not guaranteed to optimize the area under the PR curve" [davis2006relationship]; the security-ML pitfalls paper recommends precision and recall yet says "ROC curves and their AUC values are useful measures for comparing detection and classification approaches", suggesting bounded AUC [arp2022dosdonts]. *Changed:* ROC is kept as a secondary, `max_fpr`-bounded report outside the gate; AP gates because adding quiet windows lifts ROC-AUC and leaves AP unchanged (section 4's toy), and the dominance result says nothing about curves that cross.
- **PR plots predict future performance.** Saito and Rehmsmeier say PR plots "can provide the viewer with an accurate prediction of future classification performance" [saito2015precisionrecall]; Arp et al. warn that precision and recall "can be misleading" under inflated prevalence [arp2022dosdonts]. *Changed:* AP is reported with its prevalence, and an AP over `A` or `L` is never presented as an all-window AP (section 4).
- **Sigmoid for imbalance.** The `CalibratedClassifierCV` page says "for very uncalibrated classifiers on very imbalanced datasets, sigmoid calibration might be preferred", while the user guide says sigmoid "works best if the calibration error is symmetrical", a problem on highly imbalanced data [scikitlearn2026calibratedcv; scikitlearn2026calibration]. *Changed:* sigmoid is the default here, with the reliability table as the check; if bins fail, widen the calibration window before isotonic.
- **Stack everywhere.** The Wolpert preprint (as read) concludes "for almost any real-world generalization problem one should use some version of stacked generalization" [wolpert1992stacked]; the scikit-learn docs warn of "a very high risk of overfitting" with prefit stacks [scikitlearn2026stacking]. *Changed:* stacking only with out-of-sample first-level scores (section 7).

---

## Sources

### Primary papers

Read depth: full text for Platt (mirror copy), Niculescu-Mizil and Caruana, Arp et al., Pendlebury et al. and Alahmadi et al.; abstract and first page for Davis and Goadrich; abstract only for Saito and Rehmsmeier, Axelsson, Lakkaraju et al. and Dal Pozzolo et al. (through OpenAlex); for Wolpert, the abstract and introduction of the 1990 preprint `LA-UR-90-3460`, not the 1992 journal pages. Claims carry only what that depth supports.

- [The relationship between Precision-Recall and ROC curves](https://doi.org/10.1145/1143844.1143874) — Jesse Davis, Mark Goadrich. *Proceedings of the 23rd International Conference on Machine Learning (ICML '06), 2006.*
  `davis2006relationship` · accessed: 2026-12-14 · owns: a curve dominates in ROC space iff it dominates in PR space; optimising ROC area does not guarantee optimising PR area (abstract and first page read)
- [The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets](https://doi.org/10.1371/journal.pone.0118432) — Takaya Saito, Marc Rehmsmeier. *PLOS ONE 10(3): e0118432, 2015.*
  `saito2015precisionrecall` · accessed: 2026-12-14 · owns: PR plots can predict future classification performance; ROC plots can be deceptive on imbalanced data (abstract only)
- [The base-rate fallacy and the difficulty of intrusion detection](https://doi.org/10.1145/357830.357849) — Stefan Axelsson. *ACM Transactions on Information and System Security 3(3): 186-205, 2000.*
  `axelsson2000baserate` · accessed: 2026-12-14 · owns: the false alarm rate is the limiting factor for an intrusion detector because of the base-rate fallacy (abstract read only)
- [Dos and Don'ts of Machine Learning in Computer Security](https://arxiv.org/abs/2010.09470) — Daniel Arp, Erwin Quiring, Feargus Pendlebury, Alexander Warnecke, Fabio Pierazzi, Christian Wressnegger, Lorenzo Cavallaro, Konrad Rieck. *31st USENIX Security Symposium, 2022 (arXiv preprint v2).*
  `arp2022dosdonts` · accessed: 2026-12-14 · owns: pitfalls on sampling bias, label inaccuracy, data snooping and the base rate fallacy, with recommendations
- [TESSERACT: Eliminating Experimental Bias in Malware Classification across Space and Time](https://arxiv.org/abs/1807.07838) — Feargus Pendlebury, Fabio Pierazzi, Roberto Jordaney, Johannes Kinder, Lorenzo Cavallaro. *USENIX Security Symposium, 2019 (arXiv v4, which the abstract page says corresponds to the published version).*
  `pendlebury2019tesseract` · accessed: 2026-12-14 · owns: the temporal training constraint, same-window positives and negatives in a test slot, realistic class ratio
- [The Selective Labels Problem: Evaluating Algorithmic Predictions in the Presence of Unobservables](https://doi.org/10.1145/3097983.3098066) — Himabindu Lakkaraju, Jon Kleinberg, Jure Leskovec, Jens Ludwig, Sendhil Mullainathan. *Proceedings of the 23rd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 2017.*
  `lakkaraju2017selective` · accessed: 2026-12-14 · owns: selective labels: observed outcomes follow earlier decisions, so labelled instances are not a random sample (abstract only)
- [Stacked generalization](https://doi.org/10.1016/S0893-6080(05)80023-1) — David H. Wolpert. *Neural Networks 5(2): 241-259, 1992.*
  `wolpert1992stacked` · accessed: 2026-12-14 · owns: stacked generalization, a second-level model trained on first-level guesses on held-out parts of the learning set, and the conclusion that some version of it should be used (preprint `LA-UR-90-3460` read; quotes are from it)
- [Probabilistic Outputs for Support Vector Machines and Comparisons to Regularized Likelihood Methods](http://citeseerx.ist.psu.edu/viewdoc/summary?doi=10.1.1.41.1639) — John C. Platt. *Advances in Large Margin Classifiers, MIT Press, 1999 (manuscript dated March 26, 1999; text read from a course-site copy).*
  `platt1999probabilistic` · accessed: 2026-12-14 · owns: the sigmoid mapping of a classifier output to a probability fit by maximum likelihood; fitting it on the training examples gives biased outputs
- [Predicting Good Probabilities With Supervised Learning](https://doi.org/10.1145/1102351.1102430) — Alexandru Niculescu-Mizil, Rich Caruana. *Proceedings of the 22nd International Conference on Machine Learning (ICML '05), 2005.*
  `niculescumizil2005predicting` · accessed: 2026-12-14 · owns: which learners distort probabilities and how; Platt scaling and isotonic regression as corrections
- [Calibrating Probability with Undersampling for Unbalanced Classification](https://doi.org/10.1109/SSCI.2015.33) — Andrea Dal Pozzolo, Olivier Caelen, Reid A. Johnson, Gianluca Bontempi. *2015 IEEE Symposium Series on Computational Intelligence (SSCI), 2015.*
  `dalpozzolo2015calibrating` · accessed: 2026-12-14 · owns: undersampling biases posterior probabilities but not their ranking, and impacts calibration (abstract only)
- [99% False Positives: A Qualitative Study of SOC Analysts' Perspectives on Security Alarms](https://www.usenix.org/conference/usenixsecurity22/presentation/alahmadi) — Bushra A. Alahmadi, Louise Axon, Ivan Martinovic. *31st USENIX Security Symposium, 2022.*
  `alahmadi2022falsepositives` · accessed: 2026-12-14 · owns: analysts' limits of security alarms, most false positives being benign triggers, five properties of actionable alarms

### Datasets

none; dataset facts are owned by M1.

### Docs

All pages are the versioned `/1.9/` path; each shows "scikit-learn 1.9.1" in its footer.

- [average_precision_score](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.average_precision_score.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026avgprecision` · accessed: 2026-12-14 · owns: AP as the recall-weighted mean of precisions, not interpolated
- [precision_recall_curve](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.precision_recall_curve.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026prcurve` · accessed: 2026-12-14 · owns: precision and recall definitions, threshold semantics
- [roc_auc_score](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.roc_auc_score.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026rocauc` · accessed: 2026-12-14 · owns: `max_fpr` standardised partial AUC
- [Metrics and scoring: quantifying the quality of predictions](https://scikit-learn.org/1.9/modules/model_evaluation.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026modeleval` · accessed: 2026-12-14 · owns: AP of random predictions is the fraction of positives
- [TimeSeriesSplit](https://scikit-learn.org/1.9/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026timeseriessplit` · accessed: 2026-12-14 · owns: expanding-window splits, `gap` in samples, equal spacing
- [GroupKFold](https://scikit-learn.org/1.9/modules/generated/sklearn.model_selection.GroupKFold.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026groupkfold` · accessed: 2026-12-14 · owns: each group appears exactly once in a test fold
- [StackingClassifier](https://scikit-learn.org/1.9/modules/generated/sklearn.ensemble.StackingClassifier.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026stacking` · accessed: 2026-12-14 · owns: final estimator on cross-validated predictions; prefit warning
- [RandomForestClassifier](https://scikit-learn.org/1.9/modules/generated/sklearn.ensemble.RandomForestClassifier.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026rf` · accessed: 2026-12-14 · owns: `class_weight` and the `"balanced"` formula
- [HistGradientBoostingClassifier](https://scikit-learn.org/1.9/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026hgb` · accessed: 2026-12-14 · owns: `class_weight` (added in 1.2) and its `"balanced"` formula
- [CalibratedClassifierCV](https://scikit-learn.org/1.9/modules/generated/sklearn.calibration.CalibratedClassifierCV.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026calibratedcv` · accessed: 2026-12-14 · owns: `cv`, `FrozenEstimator`, isotonic overfitting, sigmoid on imbalanced data
- [calibration_curve](https://scikit-learn.org/1.9/modules/generated/sklearn.calibration.calibration_curve.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026calibrationcurve` · accessed: 2026-12-14 · owns: reliability bins, `strategy`, returned arrays
- [Probability calibration](https://scikit-learn.org/1.9/modules/calibration.html) — scikit-learn developers. *scikit-learn 1.9.1 documentation, 2026.*
  `scikitlearn2026calibration` · accessed: 2026-12-14 · owns: the sigmoid and isotonic formulas, isotonic ties and ranking, imbalance caveat

### Owned elsewhere

- `kent2015lanl` -> owned by M1 (LANL; red-team label file coverage)
- `lindauer2020insider` -> owned by M1 (CERT answer key)
- `kaufman2012leakage` -> owned by M1 (look-ahead leakage)
- `kriegel2011unifying` -> owned by M3 (scores differ in meaning and are not probabilities)

The owner's own notes this module reuses (in-repo sources from other repositories; linked, not re-taught; not fetched in this run):
- [imbalanced-classification](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/imbalanced-classification/README.md): resampling and weighting (section 8).
- `auc_roc/auc_roc.ipynb` (notebook, by path) and the `confusion_matrix` folder: ROC, AUC and confusion counts (section 4).
- [Random forest](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/03-random-forest/README.md), [Gradient boosting](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/05-gradient-boosting/README.md), [XGBoost](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Ensemble%20Learning/06-xgboost/README.md): the learners; XGBoost is a pointer.
- [interpret-ml-models](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/interpret-ml-models/README.md): SHAP and LIME (section 9).
- [dataset_shift](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/dataset_shift/main.ipynb): covariate and label shift (drift is M7's).

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes.**
- `ASSUMED:` `W = 10,000` and 20 attack windows a day (`pi_W = 0.002`), constant across days; a detector with `TP = 18`, `FP = 100` (so `N_A = 118`, `pi_A = 0.153`); `t = 10`, two analysts of 240 minutes, `B = 480`, `k = 48`; analysts reading exactly `k` a day with correct verdicts; 7 malicious verdicts a day on the old order's top 48; `P_k = 0.25` for the model's top 48; a 14-day calibration window holding both classes; an attack-free detector fit window; a feature detector that is not the queue's detector; extra reads staffed outside `B`; a 20-window sample of unread alerted windows with attack share near `pi_A`; calibration holding from `L` to the model's top 48 and across days; verdict latency (median 2, 95 percent within 7 days, so `g = 7`) and the exercise's 90-day sizes; the 2-standard-deviation margin; appended toy negatives ranked below every positive. The opening scene's numbers are invented.
- Hand-computed numbers carry their arithmetic at the point of use (sections 3 to 5 and 8) and were recomputed in Python; none is a measurement.

**Own reasoning stated without a located source.**
- That the model is valid only on `A`, trained on `L`, and gains only if `N_A > k`; the rule of three and its use against sampling unalerted windows; that unread windows are unlabelled and pending rows are dropped; the label rule `verdict_day <= window end + g`.
- `P_k <= pi_A x N_A / k`, `R_all`, `R_A`; that the sum of calibrated probabilities in the top `k` is the expected hits and is a probability on `L`.
- That a manual mask combines time and entity splits, that an incident is a better group, and that `TimeSeriesSplit`'s gap in samples is awkward here.
- The detector-score leaks (batch or in-sample score, resting on M3's claim; old-queue range restriction); the stacking analogy to unsupervised detectors; the baseline of the old queue's percentile.
- That weighting changes priors like undersampling (idealised odds scaling); that positives are the binding count for isotonic; sigmoid as the default; Niculescu-Mizil's findings applied to `HistGradientBoostingClassifier` by analogy.
- The alert card layout, that attributions naming the detector score are circular, the effect of a card on `t`, and the pair-count reading of ROC-AUC in the toy.

---

**Verification note:** status written, not verified. Draft, simplification rules and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: 12 scikit-learn 1.9 docs pages, all showing 1.9.1; scikit-learn 1.9.1 was installed in the survey pass to run the section 10 calls as first drafted, and the revised code was not re-run. Sources fetched: 11 papers at the depths stated in Sources (five in full text, the rest in part). Not fetched: the journal pages of Wolpert and the print version of Platt. Step 8: one memory-less verifier round run on the survey text (findings: A 8, B 9, C 15, D 10, E 11; 41 fixed in the text, 10 as one-clause assumptions, 2 rejected); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Residual risks: (1) the labelled-subset story rests on an assumed 7 verdicted positives a day; offline evaluation on `L` cannot measure the model on the 70 unread alerted windows, so the gate's precision is measured on the old queue's reads and the live check is M7's; (2) the gate's noise margin has an ASSUMED size, not a derivation; (3) the revised code was not run; (4) the Davis, Saito, Wolpert and abstract-only claims could not be checked at full-text depth; (5) claims about M1, M2, M3 and M7 are one-line pointers this file cannot check.

**Next module:** [M7 · Evaluating without ground truth, and drift](../07-evaluation-and-drift/README.md): how do you know it works, and keep knowing it, with no labels?
