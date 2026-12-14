# M7 · Evaluating without ground truth, and drift

> **Module question:** How do you know it works, and keep knowing it, with no labels?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** scikit-learn (pinned 1.9.1; `precision_score`, read from the 1.9.1 documentation, see [Docs](#docs)). Everything else is arithmetic.
> **Domain spine:** the primary spine, LANL `[real]`, as a **design only**: a daily detector queue, a replay plan over its quiet periods and a set of monitors. Dataset facts (including the red-team label file) are M1's. The CERT insider-threat family `[simulated]` is not used here. **Numbers** are of three kinds only: read from a fetched source and cited; a `Hand-computed illustration (not measured)` with the arithmetic shown (each also checked in Python); or `ASSUMED:` and listed in Unsupported (the opening scene's invented numbers, the intensity grids and the 95 percent level `z = 1.96` included). Nothing is measured, and nothing is read off LANL.

## Contents

Section numbers cited in the text are the numbers in this list.

1. [Opening scene: the queue that doubled](#opening-scene-the-queue-that-doubled)
2. [The thought chain](#the-thought-chain)
3. [How many alerts can the team read, and what does that make k?](#how-many-alerts-can-the-team-read-and-what-does-that-make-k)
4. [What does precision at k mean with no labels, and how is it estimated?](#what-does-precision-at-k-mean-with-no-labels-and-how-is-it-estimated)
5. [Can planting known behaviour into real traffic test a detector?](#can-planting-known-behaviour-into-real-traffic-test-a-detector)
6. [How is the switch margin set, and how is a fit window vetted?](#how-is-the-switch-margin-set-and-how-is-a-fit-window-vetted)
7. [What can red-team labels add?](#what-can-red-team-labels-add)
8. [How do you notice drift with no labels?](#how-do-you-notice-drift-with-no-labels)
9. [When do you retrain, and what does being wrong cost?](#when-do-you-retrain-and-what-does-being-wrong-cost)
10. [What happens when the alert volume blows out?](#what-happens-when-the-alert-volume-blows-out)
11. [What if the adversary adapts?](#what-if-the-adversary-adapts)
12. [Worked example: one Tuesday, three monitors, one decision](#worked-example-one-tuesday-three-monitors-one-decision)
13. [Design exercise](#design-exercise)
14. [Where the literature disagrees](#where-the-literature-disagrees)
15. [Sources](#sources)

> **Terms and codes used before their sections** (forward references, no claim). Failure codes: F3 integration skew (differences across sources read as behaviour; M1); F4 contaminated baseline (attack activity learned as normal; accidental is M2's, deliberate is F15); F5 cold start (M2); F6 seasonality misread; F10 label bias (labels exist only where someone looked or a red team acted; M6); F13 drift (normal moves and the baseline silently decays); F14 budget blow-out (volume exceeds analyst capacity, so real alerts are ignored); F15 adaptive evasion (an adversary stays inside the baseline, mimics normal, or poisons the training window). M1 is data, M2 baselines, M3 detectors (`Switch if` rule, fused score), M6 supervised triage. A **fit window** is what the detector is trained on and a **calibration window** a later frozen one whose scores define the percentile cut (M3's terms, as are reference and batch mode).

> **Terms used throughout** (defined once here). A **window** is one entity's feature row for one scoring day, the unit that gets a score (`W` a day); a fit or calibration window is a stretch of days, never this unit. The **list** is the day's top `k` windows by fused score (M3) and always has `k` entries. `N_raw` is the number of windows past the calibrated cut before truncation (section 3). A **quiet day** has no red-team event in the file and no alert that analysts' follow-up confirmed as an attack; no window can be proven clean, so quiet means "no known attack", and `n_quiet` counts such days (taken after the calibration window). A monitor **fires** on a day when any one of section 8's three layers exceeds its threshold.

---

## Opening scene: the queue that doubled

*An illustrative scene: every number in it is invented.*

The detector had run for ten weeks and the team trusted it. Each night it scored one row per entity-day and wrote every window above a fixed cut to a queue; two analysts worked it from the top. The weekly report tracked alerts per day. It rose from about 40 to about 300 over one week, and the report's author wrote that the detector was "finding more".

It was not. An endpoint-management agent had been upgraded across half the fleet, and the way it emitted logon events changed. Every host in the upgraded half now looked a little unusual in the same direction. Nothing compared this week's inputs with those the detector was fitted on, so nobody knew the baseline had moved. The two analysts read the top few dozen, closed them as expected activity, and by Thursday had stopped reading past the fold.

A user account whose activity really was a credential misuse sat at position 150; in a quiet week it would have been alert number 30. The postmortem asked what the detector's recall had been. Nobody could say: no labels, no planted test, no triage verdicts kept, and the only number ever tracked was a count of alerts.

> **Failure mode (the module in one line):** treating a growing alert count as a growing detection rate (F14), not "the model was wrong". The cause behind the count was drift nobody was watching (F13); a patient adversary can cause the same silence on purpose (F15).

---

## The thought chain

**Root thought.** M3 ended with a detector pair, a budget-set threshold, and three promises it could not keep itself: "verify by replay", "a margin set by replay" and a "vetted-clean" window. With no labels each needs a procedure; and a detector that works today is a different claim from one that still works in the autumn.

**The tree.**
- The team, not the detector, fixes the list's length: the **budget model** and its `k` (section 3, beat: 48 alerts a day).
- With no labels, quality at that depth is **precision at k** from triage verdicts, with an interval (section 4, beat: 3 escalations in 12 sampled alerts).
- Precision cannot see what the list misses, so we **plant known behaviour** into real traffic (section 5, beat: a planted exfiltration at graded intensities).
- Quiet days **set the margin** M3's switch rule needs, and give a bounded answer to "is this window clean" (section 6, beat: why vetting by random triage is unaffordable).
- A fixed yardstick from outside: **red-team labels**, narrow and selected (section 7).
- Everything above is a snapshot, so **drift monitors** watch inputs, scores and volume (section 8, beat: a four-bin index by hand).
- A firing monitor is a question, not an order: **retrain or hold**, each mistake priced (section 9, beat: 600 minutes to retrain against 100 a day to wait).
- When volume exceeds `k` anyway, the system must **degrade without going silent** (section 10).
- When someone stays inside the baseline or teaches it to ignore them, **adaptive evasion** and **poisoning** change how we replay and retrain (section 11).

---

## How many alerts can the team read, and what does that make k?

*Plain question: before asking how good the list is, how long is the list allowed to be?*

People, not the detector, decide the list's length: an alert costs analyst minutes, the analysts have a fixed number, and what fits is the list. The notation, defined once here:

| Symbol | Meaning |
|---|---|
| `W` | windows scored per day, pooled across entity classes |
| `N` | alerts the team reads per day: the list length, `N = k` |
| `N_raw` | windows past the calibrated cut, before truncation to `k` |
| `t` | analyst minutes to triage one alert |
| `C = N x t` | daily triage cost, analyst-minutes per day |
| `B` | analyst capacity: (number of analysts) x (triage minutes each per day) |
| `k = floor(B / t)` | the longest alert list that fits in a day |
| `q` | the flagged fraction: the cut is calibrated so that, absent drift and attacks, expected `N_raw = q x W`; `q_max = k / W` is the largest `q` the budget allows |

*Hand-computed illustration (not measured).* `ASSUMED:` 2 analysts, 240 triage minutes each, `t = 10`, `W = 10,000` (M3's values, restated). `B = 2 x 240 = 480`; `k = floor(480 / 10) = 48`; `q_max = 48 / 10,000 = 0.0048`. Take `q = q_max`: on a quiet day `N_raw` is about 48, and a surplus shows as `N_raw > k`. If `t` doubles to 20, `k = floor(480 / 20) = 24` and `q_max = 0.0024`: `k` falls as `t` rises (inversely). If `N_raw = 300` on some day, reading all of it would cost `C = 300 x 10 = 3,000` minutes, 6.25 times `B`; the list of 48 reads about 16 percent of what was flagged.

Three consequences. First, **the budget inverts the usual order**: choose `k`, then calibrate the cut so that expected `N_raw` is about `k`, instead of choosing a threshold and discovering the cost (M3 derives this for `contamination`). Second, the model is deliberately crude, and its premises are its limits: `t` is constant whatever the alert type or the purpose of the triage, all of `B` goes to this queue, one alert is one window, and `W` is steady (all `ASSUMED:`, see Unsupported). Third, the formula cannot price burnout: a qualitative study of analysts reports that validating alarms is "a tedious task that can cause alarm burnout and eventually desensitization" [alahmadi2022alarms], the human mechanism behind F14; section 10 treats what to do when it bites.

> **Interview probe (Derive):** A team has `B` analyst-minutes a day, `t` minutes per alert and `W` windows a day. Derive the longest list they can read and the largest flagged fraction their detector may use. *Follow-up:* triage time per alert doubles and one of two analysts is out; what happens to `k`, and which of the module's premises did you just rely on?

> **Spine:** the number this section hands forward is `k = 48` on the assumed staffing. It is the depth at which section 4 measures precision, the length of the list section 5's replay must land in, and the volume against which section 10 declares a blow-out.

> **Tradeoff (the ledger entry):** a budget-derived `k` costs sensitivity (a real attack ranked below `k` is dropped); accepted because a list longer than the team can read hides the real alerts anyway (F14).

> **Alert budget:** this section defines the budget model; the list read in full means `N = k` and `C = B`, and each section states its own extra cost.

---

## What does precision at k mean with no labels, and how is it estimated?

*Plain question: if nobody has labelled the data, what can "how good is the top of the list" even mean, and how sure can we be of the number?*

**Definition.** Precision at `k` is the share of the top `k` alerts worth acting on: `P@k = (alerts in the top k that triage escalates) / k`. The term comes from ranked retrieval; its owner's page was not fetched (see the Verification note), so it is defined here by its formula. The "label" is the analyst's **triage verdict** on an alert (escalate or close), which exists only for alerts that were shown to someone. Two limits: it says nothing about attacks ranked below `k` (no recall); and its ceiling depends on how many windows triage would escalate that day: if only 5, then `P@48 <= 5/48`, about 0.10, whatever the detector. So compare two detectors at the same `k` on the same days, not a single absolute number. A verdict is a judgement about actionability, not proof of malice; the bias of labels so produced is M6's (F10). The wider difficulty is the field's: evaluating unsupervised outlier detection is "a constant challenge", with scarce ground truth and poorly understood biases in the usual measures [campos2016evaluation].

**What can be known without ground truth.** Three quantities. `P@k` from triage verdicts says how much of the queue is worth reading, not what it missed. Replay recall (section 5) says whether a known behaviour reaches the list, not how realistic it is. Drift monitors (section 8) say whether data or scores moved, not whether detection got worse. The triage verdict is the one label-like signal here; it feeds `P@k` and section 9's triage step, and no monitor reads it.

**M6's first open question: where is precision measured?** M6's triage model is valid only on the alerted set, so `P@k` is measured on the list, from triage verdicts, and says nothing about unlisted windows.

**M6's second: where does recall come from?** Not from verdicts: from replay (section 5) and red-team data (section 7), which cover only planted and labelled windows. Unalerted windows can be audited only by a random sample sized by the rule of three (section 6), too costly to serve as a recall figure.

**Estimating `P@k`.** Two cases.
- *The deployed queue, read in full.* The analysts triage all `k` alerts anyway, so `x` escalations out of `k` is a count, not an estimate. One day's count is one draw, so a statement about the detector pools several days (treated as independent draws).
- *A list the analysts do not read in full* (a candidate detector running in shadow, or a longer list). Draw `n_s` of the `k` alerts uniformly at random, triage them, count `x_s` escalations, and report `P_s = x_s / n_s` with an interval for the long-run `P@k` of that kind of list (the sampled alerts are treated as independent draws). Use the Wilson score interval: the Wald interval has erratic coverage, and a comparison of binomial intervals recommends Wilson (or Jeffreys) for small samples [brown2001interval; wilson1927inference]. With `z = 1.96`, the 95 percent normal quantile (`ASSUMED:` level),

```
centre = (P_s + z^2 / (2 n_s)) / (1 + z^2 / n_s)
half   = z / (1 + z^2 / n_s) * sqrt( P_s (1 - P_s) / n_s + z^2 / (4 n_s^2) )
```

*Hand-computed illustration (not measured).* `ASSUMED:` 12 of a shadow list's 48 alerts are sampled and triaged, and 3 are escalated. `P_s = 3/12 = 0.25`; the interval is about 0.089 to 0.532 (checked in Python by solving the score equation directly). The sample cost `12 x 10 = 120` minutes, a quarter of `B`, and the interval still spans a factor of six (0.532 / 0.089 = 5.98). Narrowing it is expensive: that is the cost of having no labels, stated as a number.

```python
import numpy as np
from sklearn.metrics import precision_score

def precision_at_k(scores, verdict, k):
    # scores: higher = more abnormal. verdict: 1 escalated, 0 closed, for the k listed rows;
    # rows never shown to an analyst are set to 0. Ties at the k-th score need a fixed rule (M3's); the stable sort here breaks them by row order.
    top = np.argsort(-scores, kind="stable")[:k]
    y_pred = np.zeros(len(scores), dtype=int)
    y_pred[top] = 1
    return precision_score(verdict, y_pred)   # tp / (tp + fp) [scikitlearn2026precision]
```

The zeros for unseen rows do not enter the result: precision reads only rows predicted positive, here exactly the `k` rows with verdicts (an inference from the docs' `tp / (tp + fp)` [scikitlearn2026precision], not a docs statement).

> **Interview probe (Defend):** Your detector's precision at 48 is 0.25 over a week of triage. Is it a good detector? *Follow-up:* what two things does it not tell you, and what would you compare it with?

> **Interview probe (Implement):** Write precision at `k` for a day's scores and the analysts' verdicts when only the listed alerts have verdicts. *Follow-up:* what breaks when windows tie at the `k`-th score?

> **Spine:** the daily measurement on M3's queue: `k = 48` verdicts a day are precision at 48, for free. It changes whether a candidate list is trusted enough to promote; the interval says whether a week of shadow triage was enough to tell.

> **Stack at a glance:** `sklearn.metrics.precision_score(y_true, y_pred, *, labels=None, pos_label=1, average='binary', sample_weight=None, zero_division='warn')`; precision is `tp / (tp + fp)`, and when `tp + fp == 0` it returns 0 with a warning unless `zero_division` is set [scikitlearn2026precision].

> **Tradeoff (the ledger entry):** sampled triage costs live-queue minutes and gives a wide interval; accepted because it is the only list-quality estimate without labels.

> **Alert budget:** measuring on the deployed queue is free (`N = k = 48` already triaged, `C = 480` minutes); a shadow sample adds `n_s x t` minutes (120 in the illustration), taken from `B`.

---

## Can planting known behaviour into real traffic test a detector?

*Plain question: with no labelled attacks, can we create some, and what would a good score on them prove?*

**The idea.** Take a real stretch of quiet days of the spine, add the events a known attack would produce to a chosen entity, run the normal pipeline from the events up, and check whether the planted window lands in the day's list. This is the replay. Plant at the **event** level: a row planted in the feature table skips the as-of mechanics and window construction (M1, M2) that real rows pass through, so the test would score a row no real attack could produce (own reasoning). No paper I found defines this protocol under one name; it is assembled from benchmark requirements and is the module's own (Unsupported).

**What the benchmark literature asks for.** An anomaly benchmark should draw its anomalies from a real process distinct from the normal one: "The anomalous points should not just be points in the tails of the 'normal' distribution"; it needs many problem instances "to ensure generality and prevent overfitting"; and it should vary difficulty along stated dimensions [emmott2013benchmarks]. Three rules for a replay follow.

1. **Plant a procedure; the count is only the intensity knob.** A planted lateral-movement shape (logons to hosts the entity never touched, in a plausible order) is a different process, and its knob is how many hosts. Merely inflating a count ("ten times the usual logons") plants a point in the tail, which a detector is built to catch; inflation is legitimate only where the behaviour itself is a rate, as in the burst-exfiltration row.
2. **Grade the difficulty.** Plant each behaviour at several intensities and report recall as a curve against intensity, not one best-case number.
3. **Do not tune to the test.** Write the catalogue and intensities before any detector scores them. A **tuning replay** sets margins and thresholds; a **reporting replay** is never touched while tuning and never used to decide anything; they differ in plants (entities and days, chosen at random, not where the detector is known to be strong). A decision that repeats (section 9's condition 4) uses a **decision replay**: the tuning catalogue planted afresh each time. With a few behaviours the split is by plants, not by behaviour, so "many problem instances" is met only by adding rows. Include a **negative control** designed to look like the entity's own normal, which should be missed; report that it was (own reasoning, grounded in the overfitting warning above).

*An illustrative catalogue* (invented; the shapes come from M1's threat-to-signal map, a pointer, with no claim about what LANL contains):

| Behaviour | Planted at the event level as | Intensity knob | Expectation |
|---|---|---|---|
| Credential misuse, lateral movement | logons by one user to `n_new` hosts new to that user in a day | `n_new` = 2, 5, 15 | caught above some intensity |
| Exfiltration, burst (a rate, so an inflation) | one day's outbound bytes at a multiple of the entity's own median | multiple = 3, 10, 30 | caught above some intensity |
| Exfiltration, low and slow | the same total spread over 14 days | per-day increment | unlikely to be seen by windows of the daily length |
| Mimicry (negative control) | activity inside the entity's own daily range at its usual hours | none | missed by design |

**How the number is read.** `ASSUMED:` plant `n_plant = 20` windows (random entities), one per quiet day on 20 separate days, into days whose list has `k = 48`, so the plants do not compete for slots. Replay recall at `k` is the share of planted windows that land in the list. If 13 of 20 land, recall is 0.65, with a Wilson interval of about 0.43 to 0.82 (hand-computed, section 4's formula). The 20 are pooled over the catalogue's graded cells, so this is an average over cells; a per-cell interval needs that cell's own plants. That illustrates the arithmetic only. Planted windows take slots in the list, so a replay day is not a day to measure precision at `k`; in batch mode they also join the day's batch, so plant few relative to `W` (own reasoning).

**What replay cannot show.**
- *Realism.* A planted behaviour is what its designer imagined.
- *A closed loop.* A survey of concept-drift adaptation warns that where the system's own output feeds back into the data, "we cannot evaluate and compare the performance of concept drift handling techniques by replaying historical data" [gama2014drift]. Attackers reacting to what is caught are such a loop (section 11), and so would be analyst verdicts fed back as training data; in this module none is, so the loop is open and replay applies.
- *Precision.* Planted windows are not the false-positive population.

> **Interview probe (Defend):** A vendor says its detector found 95 percent of the attacks they planted. What do you ask before believing it? *Follow-up:* the vendor chose the attacks, intensities and day; which rule does that break?

> **Spine:** replay runs over quiet days of the spine. It yields recall at `k = 48` per behaviour and intensity (pooled in the illustration), and changes which behaviours the queue is trusted to see and which need another detector or a rule.

> **Tradeoff (the ledger entry):** a replay costs a planting harness and a held-out set unusable for tuning; accepted because it is the only way to measure recall on a behaviour in no labelled file.

> **Alert budget:** replay days are re-scored copies, so they cost compute but no analyst minutes, unless the planted windows are shown to analysts (do not).

---

## How is the switch margin set, and how is a fit window vetted?

*Plain question: of M3's three promises, "verify by replay" is section 5's; what can be said honestly about the other two, a margin and a window "vetted clean"?*

**The margin.** M3's final design watches, for each detector, the day's share `u_day` of windows at percentile 1.0 (at or beyond the calibration window's highest score), and says to switch when that share leaves a margin it leaves to replay. This module reads the rule's form as `switch if u_day > delta`, where `delta` is the margin and `u_day` a share of the pooled `W` (own reading); the action that follows (switch, or look first) is M3's. `delta` must sit above two things:
1. **Quiet-day variation.** Compute `u_day` on each of `n_quiet` quiet days and let `u_q` be the largest. If the days are exchangeable, a fresh quiet day exceeds `u_q` with probability at most `1 / (n_quiet + 1)` (at most, because `u_day` is a count and ties are likely; own reasoning).
2. **The largest campaign you still want read as an attack.** A campaign of `a_max` windows (a policy choice, not a measurement) that all reach percentile 1.0 (`ASSUMED:`) adds `a_max / W` to that day's ordinary `u_day`, which can be as high as `u_q`. If `delta` is below the sum, the rule fires on a real campaign and the detector is switched away on exactly the day it works.

The rule: `delta = u_q + a_max / W`, a sum, since a campaign day carries both.

*Hand-computed illustration (not measured).* `ASSUMED:` `n_quiet = 28`, `u_q = 0.0004`, `a_max = 15`, `W = 10,000`. Then `a_max / W = 0.0015` and `delta = 0.0004 + 0.0015 = 0.0019`. The figure `1/29`, about 0.034, is an upper bound on the chance that a fresh quiet day exceeds `u_q`; the adopted `delta` is higher, so its false-fire rate is lower and not computed here. It is also per statistic: with several features and layers monitored, the chance that something fires on a quiet day is higher, and the module does not price it. The cost: drift adding less than about 15 windows' worth above the worst quiet day cannot trip the rule.

**Vetting a fit window with no labels.** No procedure proves a window clean; two checks each bound a different thing (own reasoning, Unsupported).
1. *Exclude what is already known:* windows tied to known incidents and the red-team record (section 7); only as complete as the record (F10, M6).
2. *Triage the window's own top-scored rows* under a detector fitted on the previous fit window (itself only "no known bad found"). A found attack is a finding; a clean top slice rules out only attacks that score high.

Why not triage a random sample and call it clean? If `n_r` windows drawn at random from the fit window show no attack, a 95 percent upper bound on the attack share `r` solves `(1 - r)^{n_r} = 0.05`, so `n_r = ln 0.05 / ln(1 - r)`, about `3 / r` (the "rule of three", own derivation). Its premises: independent draws from a large population, triage at `t = 10` and, `ASSUMED:`, triage that detects an attack with certainty (section 4: a verdict is only actionability, so this is generous). *Hand-computed illustration (not measured).* `ASSUMED:` a target `r = 0.001`, tied to no tolerance of the detector: `n_r = 2,995` triages, `29,950` minutes, about 62 days of `B = 480`. That is why checks 1 and 2 exist, and why the honest status of a baseline window is "no known bad found by these checks", never "clean"; robust estimators (M2's trimmed statistics, M3's partial defences) are the second line.

> **Interview probe (Derive):** How many random windows must you triage (assuming triage catches every attack), all found clean, to say with 95 percent confidence that under 0.1 percent of a fit window is attack? *Follow-up:* at `t = 10` and `B = 480`, how many team-days is that, and what do you do instead?

> **Interview probe (Defend):** Your switch rule fires on the first day of a large real campaign. What is wrong with the margin, and what did it leave out?

> **Spine:** the margin is a number in the daily monitor of M3's queue, set once from the quiet days and revisited at each refit; it decides whether a spike in percentile-1.0 windows triggers a switch or a look.

> **Tradeoff (the ledger entry):** the margin costs blindness to drift smaller than the largest campaign you still want to call an attack; accepted because a smaller margin switches the detector away on attack days.

> **Alert budget:** the margin is a rule on counts the detector already produces; vetting check 2 costs analyst minutes, the slice's size times `t`.

---

## What can red-team labels add?

*Plain question: the real dataset has a red-team record; how far can it serve as ground truth?*

The primary dataset ships a red-team label file (its contents are M1's, [kent2015lanl]). As a yardstick it has two uses and two limits.
- *Use 1, an independent check on replay.* Its events came from outside the team's catalogue, so recall on them is evidence the catalogue is not a mirror of what the detector was tuned on.
- *Use 2, a held-out test.* It is a fixed set; keep it out of tuning, or it becomes one more thing the detector was fitted to (the same rule as in section 5); and do not revise the catalogue after comparing recall with it, or the file stops being held out.
- *Limit 1, coverage.* Recall on the red-team events is recall on the behaviours the red team performed, over the entities and times it chose; it says nothing about behaviours it did not perform.
- *Limit 2, selection.* The labels exist where the red team acted. A model fitted to them learns that process (F10, label bias; M6 owns the mechanism and the remedies).

Report red-team recall as "recall on these behaviours", next to the replay curve, never in its place.

> **Interview probe (Defend):** The red-team file gives you recall 0.8 at `k`. Which sentence about the detector may you write in the report, and which may you not? *Follow-up:* the threshold was also tuned on that file; what is the number worth?

> **Spine:** the red-team file is the one external yardstick on the primary spine, beside the replay curve in the evaluation report; it decides whether a coverage claim can be made for a behaviour at all.

> **Tradeoff (the ledger entry):** keeping the red-team file out of tuning costs a labelled set the model could have used; accepted because a tuned-on yardstick no longer measures anything.

> **Alert budget:** none: scoring a fixed file costs compute, not analyst minutes.

---

## How do you notice drift with no labels?

*Plain question: normal moves; what can be watched, cheaply, that tells us the baseline has gone stale?*

**What a label-free monitor can and cannot see.** A concept-drift survey separates *real* drift (a change in `p(y|X)`, how labels depend on inputs) from *virtual* drift (a change in `p(X)`, "without affecting `p(y|X)`") and says that "From a predictive perspective only the changes that affect the prediction decision require adaptation" [gama2014drift]. With no labels we can see only changes in `p(X)` (own consequence of that definition; `y` would be "is an attack", never observed here): a monitor firing says the data or the scores moved, not that detection got worse. Drift also takes forms (sudden, incremental, gradual, recurring) that a single threshold treats alike [gama2014drift], and a recurring weekday pattern is not drift at all (F6, M2): each day is compared with the same weekday.

**Three layers, one question each.**

| Layer | Watch | Statistic |
|---|---|---|
| Inputs | each feature's distribution on the day, against the calibration window's days of the same weekday | PSI (below) |
| Scores | each detector's score distribution, same comparison | PSI on the score |
| Volume | `N_raw`, the windows past the calibrated cut **before** top-`k` truncation (about `k` on a quiet day when `q = q_max`) | `N_raw` itself |

Watch `N_raw`, not the list: the list always has `k` entries, so it hides exactly the blow-out section 10 is about.

**One statistic.** The *population stability index* over `J` bins whose edges are the calibration window's quantiles: `PSI = sum_j (s_j - p_j) ln(s_j / p_j)`, where `p_j` is the calibration share in bin `j` and `s_j` the new day's share. The name is credit-risk practice's; the formula is defined here (own). *Hand-computed illustration (not measured).* Four quartile bins, `p = (0.25, 0.25, 0.25, 0.25)` and `s = (0.15, 0.20, 0.30, 0.35)`: `PSI = (-0.10) ln 0.6 + (-0.05) ln 0.8 + (0.05) ln 1.2 + (0.10) ln 1.4 = 0.0511 + 0.0112 + 0.0091 + 0.0336 = 0.105`. An empty bin makes the log undefined: replace an empty share with `1 / (2n)`, `n` the windows in that sample, then divide all shares by their total (a convention, own).

**Thresholds with no labels.** Do not borrow a cut from another system. For each statistic, compute it on each of the `n_quiet` quiet days exactly as it will be computed live (that day against the calibration window's days of the same weekday), and set the threshold at the largest value. If the days are exchangeable, a fresh quiet day exceeds it with probability at most `1 / (n_quiet + 1)`, about 0.034 for the 28 days of section 6 (own reasoning). That is per statistic; with many features and three layers the chance that something fires on a quiet day is higher, and the module does not price it. The three layers are not independent evidence (scores are functions of inputs, and the volume is a function of the score tail), so a day on which all three fire is one decision, not three. A campaign touching 15 of 10,000 windows will not move a distribution, so monitors do not see individual campaigns (own inference); one broad enough to fire them needs a separate look (section 9).

> **Interview probe (Implement):** Compute a population stability index between a calibration sample and a new day for one feature. *Follow-up:* what do you do with an empty bin, and why are the bin edges taken from the calibration sample and not the new day?

> **Interview probe (Defend):** All three layers fire on a Tuesday. Is it drift or an attack? *Follow-up:* name two checks that separate them; why can a label-free monitor not?

> **Spine:** the layers watch the queue of sections 3 to 6: inputs before the detectors, scores after, `N_raw` at the cut. They decide whether a day is ordinary or deserves a look at the fit window.

> **Tradeoff (the ledger entry):** thresholds from quiet days cost a quiet period to calibrate on and insensitivity to small shifts; accepted because a borrowed threshold fires or sleeps for reasons unrelated to this data.

> **Alert budget:** monitors alert the owner of the pipeline, not the triage queue; `N_raw` is the one number that converts back to analyst minutes (`C = N_raw x t` if nothing were cut).

---

## When do you retrain, and what does being wrong cost?

*Plain question: a monitor fired; do we refit now, wait, or do nothing?*

**Two ways to adapt.** The concept-drift survey separates *blind* adaptation (retrain on a fixed schedule or sliding window, without detecting change) from *informed* adaptation (act when a change detector fires), and names the main limitation of blind schemes: "slow reaction to concept drift in data" [gama2014drift]. A schedule alone is not the answer, nor is retraining on every alarm: a regularly retrained detector is exposed to slow poisoning (section 11). The owner's k-means go-live note (`first_go_live_scenarios.md`, `kmeans_in_production.ipynb`) works out for one model why retraining waits for evidence; it is reused by pointer, and cold start after a reset is M2's (F5).

**The decision has a price in each direction.**

| Mistake | Costs |
|---|---|
| Retrain when you should have held | a one-off labour cost `L` (refit, vetting, a new calibration window, M3's re-freeze; not the lower-confidence days while that window forms); and if the shift was an attack, the new baseline learns it (F4; F15 if deliberate) |
| Hold when you should have retrained | each day, the triage minutes spent on alerts that are no longer worth reading: `E = (x_base - x_now) x t`, where `x` is escalations in the top `k`, `x_base` its mean over the pooled base days and `x_now` its mean over the days since the shift began |

`E` is a plan figure from pooled days (on day 1, `x_now` is one draw), assuming `k`, `t` and attack volume unchanged and that retraining restores `x` to `x_base`. It counts only waste you can see; attacks missed because the list was full of noise are not in it (own reasoning), so it understates the cost of holding. If `E <= 0`, holding wastes nothing visible and the rule holds.

**The wait.** Hold at most `d* = ceil(L / E)` days of a persistent shift, then retrain if the conditions below allow. This is a wait-then-retrain rule of the ski-rental type (own reasoning): were the shift's persistence `D` days known, retraining would pay when `D x E > L`; `D` is not known. Holding `d*` days costs about `L`, so a persistent shift costs at most about `2L`, against `L` for someone who retrained on day 1.

*Hand-computed illustration (not measured).* `ASSUMED:` `L = 600` minutes, `x_base = 12` (`P@48 = 0.25`), `x_now = 2` (`0.042`). `E = (12 - 2) x 10 = 100` minutes a day, so `d* = 600 / 100 = 6` days, and a persistent shift costs `6 x 100 + 600 = 1,200 = 2L`.

**The rule** (the module's own, Unsupported): hold, keep cutting at `k`, and retrain only when all of these hold.
1. A triage sample of the shifted windows (allowed from day 1, during the hold) finds a benign cause and no unexplained cluster of escalations. A fall in `P@k` alone does not meet this: it is the symptom, not the cause. If the overflow has no benign cause, the shift may be a campaign, and retraining on it teaches it as normal: investigate at once, without waiting `d*` days.
2. A monitor has fired (any one layer) on `d*` consecutive days, each judged against the quiet days of its own weekday (section 8).
3. The new fit window passes the vetting checks of section 6.
4. The retrained candidate's recall on a decision replay (section 5), on the same plants as the current model's, is no worse.

```mermaid
flowchart TD
  A[monitor fires] --> C{triage sample: benign cause, no unexplained cluster?}
  C -- no --> I[investigate now as a possible campaign]
  C -- yes --> B{fired on d* consecutive days?}
  B -- no --> H[hold, keep cutting at k, triage allowed]
  B -- yes --> D{new window vetted, decision-replay recall not worse?}
  D -- no --> H
  D -- yes --> R[retrain and re-freeze the calibration window]
```

> **Interview probe (Defend):** Retrain every week, or only when a monitor fires? *Follow-up:* name one failure each policy has that the other lacks.

> **Interview probe (Derive):** Retraining takes 600 analyst-minutes; holding wastes 100 a day. When does retraining pay, and which cost did the formula leave out?

> **Spine:** the rule sits between section 8's monitors and M3's fit window; it decides whether the calibration window is re-frozen this week.

> **Tradeoff (the ledger entry):** informed retraining costs days of a stale baseline and a triage step before every refit; accepted because blind retraining is slow to react [gama2014drift] and skipping triage can teach an attack as normal.

> **Alert budget:** holding keeps `N = k`, `C = B`; a retrain costs `L` once, plus lower confidence while a fresh calibration window forms (not priced in `L`).

---

## What happens when the alert volume blows out?

*Plain question: on the day `N_raw` is six times `k`, what does the system do that is better than going quiet by exhaustion?*

Volume exceeds `k` for three reasons that look alike on the dashboard: drift (the opening scene), a real campaign, and a pipeline change (an integration's semantics move, F3, M1). The budget does not move: reading it all would cost `C = N_raw x t` against a fixed `B`, and a team reads from the top, then stops (F14; section 3's desensitisation [alahmadi2022alarms]). Degrade deliberately instead of by default:

1. **Cut at `k` by rank, and say so.** The list is the top `k` by fused score (M3), so the cut drops the weakest; put `N_raw - k`, the windows beyond the cut, on the dashboard each day, so overflow is visible and not silent.
2. **Bound the volume, not the question.** `N = k` and `C = B` hold by construction and the problem moves to recall (section 3's ledger entry); keep `N_raw` monitored so the lost tail is a number.
3. **Treat the overflow as a monitor firing.** `N_raw` above its quiet-day maximum is the volume layer firing (section 8) and enters section 9's rule; an overflow with no benign cause is investigated at once. It is not a surge to staff for.
4. **Shed load from the least trusted detector first.** If the fusion is a max of percentiles (M3's), the noisiest detector can fill the list. The one exception to rank order: while a detector's own count past its cut exceeds its quiet-day maximum, cap its share of `k` (the team sets the fraction) so the others stay visible (own choice).

*Hand-computed illustration (not measured).* With `q = q_max` (expected `N_raw = 48 = k`) and `N_raw = 300` on the bad day, the list shows 16 percent of what was flagged and the dashboard says 252 beyond the cut.

> **Interview probe (Defend):** Alert volume tripled overnight. List what you check, in order, and what the queue does while you check. *Follow-up:* why is "raise the threshold until volume fits" partial?

> **Spine:** the opening scene is this section's counterexample: a fixed cut with no `k`. The queue becomes a rank cut with a visible tail count.

> **Tradeoff (the ledger entry):** a rank cut with a visible tail costs the alerts below `k`; accepted because a queue that nobody can finish reads as wallpaper (F14).

> **Alert budget:** degraded mode holds `N = k` and `C = B`; the tail count is monitored at no analyst cost.

---

## What if the adversary adapts?

*Plain question: everything so far assumed the data moves by accident; what changes if someone is steering it?*

Three behaviours, one idea: the attacker adapts to the defence.
- **Mimicry.** In host-based intrusion detection an attacker can "cloak their intrusion to avoid detection by the IDS"; "attackers adapt in response to the defensive measures we deploy" [wagner2002mimicry]. For a baseline detector the attack stays inside the entity's own normal range, which section 5's negative control plants [emmott2013benchmarks].
- **Low and slow.** Spread the activity so no single window is unusual (section 5's 14-day row). Windows of the daily length are unlikely to see it; a longer one can, at the cost of slower detection (own reasoning).
- **Deliberate baseline poisoning.** The attacker adds activity during the training window to teach the detector a wider normal. In a study of a PCA-based network anomaly detector, moderate poisoned data raised the attacker's chance of evading and "throws off the balance between false positives and false negatives" [rubinstein2009antidote] (abstract). Because that detector was retrained weekly, "attackers could poison PCA slowly over long periods of time" [rubinstein2009antidote]. One detail transfers directly: "Any anomalies detected by PCA during that week are excluded from future training data", so the training set keeps exactly the activity the detector did not flag [rubinstein2009antidote]. A baseline built from "whatever the detector did not alert on" is therefore the attacker's training set.

**What changes in the design** (own reasoning except where cited).
1. **Replay must include adaptive variants.** Grade the plant by attacker knowledge: uninformed, locally informed, globally informed, the study's three levels [rubinstein2009antidote]. A detector tested only on uninformed plants is tested against an attacker who does not exist.
2. **Do not vet a window as "not flagged".** Use section 6's checks; unflagged is not clean.
3. **Robust fitting.** The study's defence was a robust PCA, and "poisoning has little effect on the robust model" [rubinstein2009antidote] (abstract); M2's trimmed statistics and M3's minimum covariance determinant are the family (pointers).
4. **Slow the loop.** Delay an event's eligibility for a baseline, and cap one entity's influence on a group baseline (M4).
5. **Monitors are not a defence.** The shift-detection study's approach is "not put forth as a defense against worst-case adversarial attacks" [rabanser2019shift]; monitors catch accidents.

Accidental contamination of a baseline is M2's (F4); this section is only the deliberate case (F15).

> **Interview probe (Defend):** Your baseline retrains weekly on everything the detector did not flag. How would an attacker use that, and what do you change? *Follow-up:* which change costs you real-drift tracking?

> **Spine:** the adaptive variants join section 5's catalogue and constrain section 9's rule (condition 3); they decide whether a behaviour counts as "caught" or "caught only by an attacker who did not try".

> **Tradeoff (the ledger entry):** robust fitting, delayed eligibility and influence caps cost sensitivity to real fast drift; accepted because a baseline that follows anything follows the attacker.

> **Alert budget:** none added; poisoning shows up as the volume or precision drift of sections 8 and 9, often with no change in `N`.

---

## Worked example: one Tuesday, three monitors, one decision

*A design on the spine with invented numbers (`ASSUMED:`), applying sections 3, 4, 6, 8, 9 and 10 once.*

Staffing as in section 3: `B = 480`, `t = 10`, `k = 48`, `W = 10,000`; `q = q_max = 0.0048`, so expected `N_raw = 48`. The base days averaged 12 escalations in the top 48 (`x_base = 12`).

| Observation on Tuesday | Reading |
|---|---|
| Input PSI on `n_logons` and on `n_distinct_dest_hosts` is above its quiet-day maximum; the score distribution of the base detector has moved | inputs and scores fired (section 8) |
| `N_raw = 95` (`ASSUMED:` quiet-day maximum 62), 95 / 48 = 1.98 times `k`; the list is cut at 48 and 47 windows sit beyond | the volume layer fired; the cut held (section 10) |
| the analysts triaged 48 and escalated 2 | `P@48` fell from 0.25 to 0.042 (section 4); `E = (12 - 2) x 10 = 100` minutes a day, provisional (one draw) |

| Field | Entry |
|---|---|
| Context | three layers fired on day 1 of a shift (one decision, not three: the layers are not independent evidence); `L = 600` (ASSUMED), so `d* = 6` |
| Decision | **hold**; keep the cut at `k`; triage a sample of the shifted windows now, during the hold, to see whether the cause is benign (condition 1); investigate at once if the overflow has no benign cause |
| Rejected | retrain today (fails condition 2; the window is unchecked); raise the cut until volume fits (loses the tail count) |
| How this could be wrong | the shift is a campaign and holding delays the response by up to `d*` days; the day-1 triage sample is the control for that |
| Switch if | the sample shows a benign cause, a monitor fires on 6 consecutive days, the new window passes section 6's checks and decision-replay recall is not worse: retrain and re-freeze |

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** A site has 3 analysts giving 180 triage minutes each per day, `t = 15` minutes (`ASSUMED:`), and `W = 40,000` windows a day. Write the evaluation and operating plan for one detector queue.

1. **Derive `k` and `q_max`**, and state which premise of section 3's budget model you trust least at this site and what you would measure to check it.
2. **Choose the replay**: four behaviours with intensity grids, the negative control, the split between tuning, decision and reporting replays, and one adaptive variant. Say what the replay will not tell you.
3. **Choose the drift monitors**: one statistic per layer, how each threshold is set from quiet periods, and `a_max` and the margin `delta = u_q + a_max / W` for M3's `Switch if` rule with your arithmetic.
4. **Write the retrain-or-hold rule** with `L` and `E` for your numbers, the four conditions (or your replacements), and the cost of being wrong in each direction in analyst-minutes.
5. **State how a fit window is vetted (the checks of section 6)** at this site, its status after vetting in one sentence, and what an attacker who knew your rule would do.

**Why this exercise matters.** A detector with no labels is trusted only as far as its procedures: list length, planted behaviour reached, what moves it, and the cost of being wrong each way. The exercise puts them on one page beside the staffing number.

---

## Where the literature disagrees

- **Replay of historical data as evaluation.**
  - *This module says:* a replay of planted behaviour measures whether a known behaviour reaches the list.
  - *The source says:* "Whenever there is a reinforcement feedback or a closed-loop control of the learning mechanism, we cannot evaluate and compare the performance of concept drift handling techniques by replaying historical data." [gama2014drift]; and: "The anomalous points should not just be points in the tails of the 'normal' distribution." [emmott2013benchmarks].
  - *Change:* replay is stated as valid for an open loop only: section 5 says this module's loop is open (no verdict feeds the detector's training) and names the closed loop as out of reach; planted behaviour is a procedure with a count as its knob.
- **What a label-free monitor shows.**
  - *This module says:* monitors on inputs and scores show that the data moved, not that detection got worse.
  - *The source says:* real drift is a change in `p(y|X)`; virtual drift changes `p(X)` "without affecting `p(y|X)`"; and, for unsupervised learning over evolving data, "validation of change detection and adaptation mechanisms only start to be investigated" [gama2014drift].
  - *Change:* the module keeps the claim limited to `p(X)` and states its thresholds as own reasoning, not validated.
- **How often to retrain.**
  - *This module says:* retrain on evidence, not on a schedule, and not on every alarm.
  - *The sources say:* blind schemes have "slow reaction to concept drift in data" [gama2014drift]; a regularly retrained detector invites poisoning, "attackers could poison PCA slowly over long periods of time" [rubinstein2009antidote]. The two pull in different directions (retrain sooner, retrain less often).
  - *Change:* neither is adopted whole; the rule retrains only on persistent, triaged, vetted shifts (section 9) and the adaptive-attack section limits what a baseline follows.

---

## Sources

### Primary papers

Every entry below was read in this pass. Full text: `gama2014drift` (the accepted-version PDF from the Bournemouth repository, dated January 2013 in its reference line), `rabanser2019shift` (arXiv v4), `rubinstein2009antidote`, `wagner2002mimicry` (a repository copy), `emmott2013benchmarks` (a repository copy). Abstract or record only: `campos2016evaluation` (university repository page), `brown2001interval` and `wilson1927inference` (Crossref records; the Brown abstract was summarised by the fetch tool, not quoted), `alahmadi2022alarms` (conference page). Section numbers in the owns lines are those of the cited text, not of this module. Bibliographic fields come from Crossref records, the arXiv abstract page or the conference page; links go to a landing page, never a bare PDF.

- [A survey on concept drift adaptation](https://doi.org/10.1145/2523813) — João Gama, Indrė Žliobaitė, Albert Bifet, Mykola Pechenizkiy, Abdelhamid Bouchachia. *ACM Computing Surveys, vol. 46, no. 4, 2014.*
  `gama2014drift` · accessed: 2026-12-14 · owns: real versus virtual drift and the patterns of change (section 2), blind versus informed adaptation (3.3.2), the closed-loop caveat on replay and the state of validation for unsupervised settings (5.1)
- [Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift](https://arxiv.org/abs/1810.11953) — Stephan Rabanser, Stephan Günnemann, Zachary C. Lipton. *Advances in Neural Information Processing Systems (NeurIPS), 2019.*
  `rabanser2019shift` · accessed: 2026-12-14 · owns: two-sample testing for shift, the non-adversarial scope (3.1)
- [ANTIDOTE: understanding and defending against poisoning of anomaly detectors](https://doi.org/10.1145/1644893.1644895) — Benjamin I. P. Rubinstein, Blaine Nelson, Ling Huang, Anthony D. Joseph, Shing-hon Lau, Satish Rao, Nina Taft, J. D. Tygar. *Proceedings of the 9th ACM SIGCOMM Conference on Internet Measurement (IMC '09), 2009.*
  `rubinstein2009antidote` · accessed: 2026-12-14 · owns: poisoning of a PCA-subspace network anomaly detector, three attacker knowledge levels (section 3), the exclusion of detected anomalies from retraining (3.5), the robust-PCA defence
- [Mimicry attacks on host-based intrusion detection systems](https://doi.org/10.1145/586110.586145) — David Wagner, Paolo Soto. *Proceedings of the 9th ACM Conference on Computer and Communications Security (CCS '02), 2002.*
  `wagner2002mimicry` · accessed: 2026-12-14 · owns: the notion of a mimicry attack on an anomaly-based intrusion detector; attackers adapt to the defences deployed (abstract and introduction)
- [Systematic construction of anomaly detection benchmarks from real data](https://doi.org/10.1145/2500853.2500858) — Andrew F. Emmott, Shubhomoy Das, Thomas Dietterich, Alan Fern, Weng-Keen Wong. *Proceedings of the ACM SIGKDD Workshop on Outlier Detection and Description (ODD '13), 2013.*
  `emmott2013benchmarks` · accessed: 2026-12-14 · owns: requirements for anomaly benchmarks (real distinct anomalies; many instances against overfitting; controlled difficulty); adversaries blend in
- [On the evaluation of unsupervised outlier detection: measures, datasets, and an empirical study](https://doi.org/10.1007/s10618-015-0444-8) — Guilherme O. Campos, Arthur Zimek, Jörg Sander, Ricardo J. G. B. Campello, Barbora Micenková, Erich Schubert, Ira Assent, Michael E. Houle. *Data Mining and Knowledge Discovery, vol. 30, no. 4, 2016.*
  `campos2016evaluation` · accessed: 2026-12-14 · owns: evaluation of unsupervised outlier detection as a constant challenge; scarce labels; biases of common measures (abstract only)
- [Interval Estimation for a Binomial Proportion](https://doi.org/10.1214/ss/1009213286) — Lawrence D. Brown, T. Tony Cai, Anirban DasGupta. *Statistical Science, vol. 16, no. 2, 2001.*
  `brown2001interval` · accessed: 2026-12-14 · owns: the erratic coverage of the Wald interval and the recommendation of Wilson or Jeffreys intervals for small samples (record read only)
- [Probable Inference, the Law of Succession, and Statistical Inference](https://doi.org/10.1080/01621459.1927.10502953) — Edwin B. Wilson. *Journal of the American Statistical Association, vol. 22, 1927.*
  `wilson1927inference` · accessed: 2026-12-14 · owns: the Wilson score interval, by name (record only; the paper's text and formula were not read)
- [99% False Positives: A Qualitative Study of SOC Analysts' Perspectives on Security Alarms](https://usenix.org/conference/usenixsecurity22/presentation/alahmadi) — Bushra A. Alahmadi, Louise Axon, Ivan Martinovic. *31st USENIX Security Symposium (USENIX Security '22), 2022.*
  `alahmadi2022alarms` · accessed: 2026-12-14 · owns: analysts' reports that alarm validation is tedious and can cause burnout and desensitisation (abstract only; qualitative)

### Datasets

none cited here; dataset facts are owned by M1.

### Docs

The page is scikit-learn **1.9.1** documentation (the pinned version), fetched from the versioned `/1.9/` path; its title shows 1.9.1.

- [precision_score](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.precision_score.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026precision` · accessed: 2026-12-14 · owns: signature, precision as `tp / (tp + fp)`, `zero_division`, `pos_label`, `average='binary'`

### Owned elsewhere

- `kent2015lanl` -> owned by M1

Pointers by name only (no claim about their content): M1 (threat-to-signal map, as-of mechanics, F3), M2 (F4, F5, F6, trimmed statistics), M3 (`Switch if`, tie-break, fusion, minimum covariance determinant), M4 (peer groups), M6 (F10).

The owner's in-repo notes this module links to (another repository; linked, not re-taught; not fetched in this run):
- [first_go_live_scenarios.md](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/first_go_live_scenarios.md): baseline window, cold start, retraining on evidence.
- [kmeans_in_production.ipynb](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/kmeans_in_production.ipynb): production k-means, drift and retrain.
- [dataset_shift/main.ipynb](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/dataset_shift/main.ipynb): dataset shift (concept only).
- [imbalanced-classification/README.md](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/imbalanced-classification/README.md): precision and recall under imbalance.

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes.**
- Staffing and volume: 2 analysts x 240 minutes, `t = 10`, `W = 10,000` (M3's values restated), `q = q_max`; the exercise's 3 x 180 minutes, `t = 15`, `W = 40,000`.
- The shadow sample (12 triaged, 3 escalated); the replay (`n_plant = 20`, 13 landed; grids 2, 5, 15 hosts, multiples 3, 10, 30, 14 days); the margin example (`n_quiet = 28`, `u_q = 0.0004`, `a_max = 15`, all `a_max` windows reach percentile 1.0); `N_raw` 300 and 95 with a quiet-day maximum of 62; `r = 0.001`; triage that catches every attack; `L = 600`, `x_base = 12`, `x_now = 2`; `z = 1.96` (the 95 percent level); the Tuesday observations. The opening scene's numbers are invented.
- Budget model: `t` constant and covering triage only; all of `B` on one queue; one alert is one window; `W` steady.

**Own reasoning stated without a located source.**
- Precision at `k` as defined here (term borrowed from ranked retrieval, owner's page not fetched), its ceiling, comparison at equal `k` on equal days, the zeros for unseen rows not entering `precision_score`, the Wilson formula as written (checked by solving the score equation, not read from the paper), and the answers to M6's two questions.
- Replay: event-level planting, the three rules with the tuning, decision and reporting split, the catalogue, the quiet-day definition, replay recall at `k` and its pooled interval, keeping replay and precision days apart, and that no paper defines this protocol under one name.
- Margin and vetting: `delta = u_q + a_max / W`, my reading of M3's `Switch if` as `u_day > delta`, the `1/(n+1)` bound under exchangeability, the two vetting checks, and the rule of three with its premises.
- Monitors: only `p(X)` is visible without labels, the three layers and watching `N_raw` beyond top-`k`, PSI as defined, the empty-bin replacement, thresholds from quiet days, that the layers are not independent evidence, and that individual campaigns are below the monitors' sight.
- Retraining and degradation: the cost table, `E` as a plan figure, `d* = ceil(L / E)` as a ski-rental-type wait with total cost at most about `2L`, the four-condition rule, that `E` understates the cost of holding, and the four-step degradation list with its per-detector cap.
- Adaptive evasion: low-and-slow needing a longer window, the five design changes, Rubinstein's three knowledge levels applied to replay design, and that a baseline built from whatever a detector did not flag is the attacker's training set (the cited sentence is about a PCA detector; the generalisation is the module's own).

---

**Verification note:** status written, not verified. Draft, simplification rules and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: scikit-learn 1.9.1 `precision_score` (cited), and `roc_auc_score` and `cross_val_predict` (fetched, not cited; versioned `/1.9/` path, titles show 1.9.1). Sources fetched this pass: 9 papers and pages (`gama2014drift`, `rabanser2019shift`, `rubinstein2009antidote`, `wagner2002mimicry`, `emmott2013benchmarks`, `campos2016evaluation`, `brown2001interval`, `wilson1927inference`, `alahmadi2022alarms`) and the docs pages above; one owned-elsewhere key (`kent2015lanl`, M1). Not fetched / deferred: the owner's page for precision at `k` (Manning, Raghavan and Schütze, *Introduction to Information Retrieval*, chapter 8, Stanford online edition, refused the connection; the term is defined by formula and carries no citation); the Wilson paper's text and the Campos, Brown and Alahmadi full texts (abstracts or records only). The `ASSUMED:` staffing values are M3's restated, so if M3's change, this module's numbers change with them. Step 8: one memory-less verifier round run on the survey text (findings: 10 in A, 21 in B, 10 in C, 13 in D; 45 fixed, 8 handled by a stated assumption, 1 no action, in `tmp/m7-round1-dispositions.md`); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Residual risks: (1) the quiet-day definition rests on follow-up confirmation that M1 and M6 do not define; (2) quiet days are assumed exchangeable across weekdays and time, and the family-wise false-fire rate is unpriced; (3) the decision replay is the tuning catalogue planted afresh, so repeated use can still overfit it; (4) the ski-rental bound takes `E` as a plan figure and assumes retraining restores `x_base`; (5) the paper quotations were checked in the survey pass, not by the verifier.

**Next module:** [M8 · Capstone: end-to-end design](../08-capstone/README.md): do the parts compose into one design that fits an alert budget? Pointer only; M8 collects this module's ledger entries and F13 to F15 coverage.
