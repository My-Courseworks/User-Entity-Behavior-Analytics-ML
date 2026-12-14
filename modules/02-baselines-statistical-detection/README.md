# M2 · Baselines and statistical detection

> **Module question:** What is "normal" for one entity, and how far from it is too far?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** DuckDB (window and aggregate functions; docs path `/docs/2.0/`, see [Docs](#docs)), scikit-learn 1.9.1 (`RobustScaler` only)
> **Domain spine:** authentication counts per entity per day from the primary spine, LANL `[real]`, as a feature-table design. Dataset facts are a pointer to M1 (The User and Entity Behavior Analytics problem and its data). The CERT family `[simulated]` is not used here. No number below is read off LANL: each is cited, computed in the text, or an `ASSUMED:` premise listed in Unsupported.

## Contents

1. [Opening scene: the quiet account that taught the baseline](#opening-scene-the-quiet-account-that-taught-the-baseline)
2. [The thought chain](#the-thought-chain)
3. [What do we count? Behavioural features and their windows](#what-do-we-count-behavioural-features-and-their-windows)
4. [What is normal for one entity, robustly? Median, MAD and the robust z-score](#what-is-normal-for-one-entity-robustly-median-mad-and-the-robust-z-score)
5. [Compared with whom? Own history and peers](#compared-with-whom-own-history-and-peers)
6. [How does a baseline follow a changing entity? EWMA and update rules](#how-does-a-baseline-follow-a-changing-entity-ewma-and-update-rules)
7. [Why does every Sunday alert? Seasonality (F6)](#why-does-every-sunday-alert-seasonality-f6)
8. [What does a z threshold cost in alerts per day?](#what-does-a-z-threshold-cost-in-alerts-per-day)
9. [What if the attacker is already in the window? The contaminated baseline (F4)](#what-if-the-attacker-is-already-in-the-window-the-contaminated-baseline-f4)
10. [What is normal for an entity with no history? Cold start (F5)](#what-is-normal-for-an-entity-with-no-history-cold-start-f5)
11. [Worked example: one backup account, two baselines](#worked-example-one-backup-account-two-baselines)
12. [Design exercise](#design-exercise)
13. [Where the literature disagrees](#where-the-literature-disagrees)
14. [Sources](#sources)

> **Terms and codes used before their sections** (no claim). F2 time leakage (information from after the prediction time reaches a feature, baseline or split; M1). F4 contaminated baseline (attack activity inside the baseline window is learned as normal). F5 cold start. F6 seasonality misread (a rhythm is flagged). F8 wrong comparison population (M4). F14 budget blow-out, F15 adaptive evasion (M7). Modules: M1 data, M3 unsupervised detectors, M4 peer groups, M6 labels, M7 evaluation and drift. **"Contamination"** here means attack activity in a window (F4), not M3's `contamination` threshold parameter. Section numbers are those of the Contents list. **How numbers are classified:** each is cited, hand-computed with arithmetic shown (`Hand-computed illustration (not measured)`), computed with a named tool (normal and Student-t tail values and quantiles, from the CDFs with scipy; not hand-computable from the text), or an `ASSUMED:` premise listed in Unsupported. Nothing is measured; labs are deferred.

> **Notation, defined once.** **Entity-day:** one entity's activity on one UTC calendar day (weekly rhythms are read in UTC weekdays). A row exists for every day from the entity's first activity onward, zero-filled on days of no activity; before that there is no row (`n = 0`, cold start, section 10). `n`: past days in a baseline; `L`: baseline window length; `g`: gap (section 3). **Protocol:** a baseline never contains the scored day (out-of-sample); standard deviations are sample (`n - 1`) unless stated; scores are one-sided (attacks raise counts). `n_feat`: features per entity-day. `W`: entity-days scored per day. `c`: the cut, alert when `z > c`. `N`: alerts per day, one per alerting entity-day however many features fire. `q = N / W`; for Gaussian scores `q(c) = 1 - Phi(c)`, `Phi` the standard normal CDF. `t`: analyst minutes to triage one alert. `B`: analyst minutes per day. `k = floor(B / t)`: the largest alert list that fits; `q_max = k / W`. `C = N x t`: triage minutes per day. `ASSUMED:` `W = 10,000`, `t = 10`, `B = 480`, so `k = 48` and `q_max = 0.0048`. The same budget model is used in M3.

---

## Opening scene: the quiet account that taught the baseline

*An illustrative scene: every number in it is invented.*

The first detector was one line: flag an entity-day when its logon count is more than three robust standard deviations (median and MAD) above that entity's median over the last 30 days. It was loud every Sunday. A service account that runs a heavy job on Sundays sits on a weekday median with a tiny weekday spread, so it alarmed every week, and so did every account with a weekly rhythm.

The team swapped in the mean and standard deviation over the same window. The Sundays inflated the standard deviation, the Sunday alarms stopped, and the queue shrank. Weeks later a user account began logging far more each day, for days running. Those days entered the window, its mean and standard deviation grew with them, and the account's z-score was under 2 on the day an analyst looked at the raw numbers.

Both statistics had done what they are defined to do: describe the window, Sundays and attack alike. The Sunday noise and the missed attacker were one problem, a baseline that described the wrong thing, and the swap that quieted the one hid the other.

> **Failure mode (the module in one line):** treating the last 30 days as what normal looks like (F4), not "the threshold was too high".

---

## The thought chain

**Root thought.** M1 gives us an event table: who did what to what, when, with identities resolved and features computable as of a time. The question it leaves open is the one every alert silently answers: normal compared with what? An entity's own recent past is the obvious answer, and it hides decisions: which feature, which past (how long, how updated), which summary, and what to do when there is none.

**The tree.**
- Before a baseline, we need the numbers it summarises: **behavioural features and their windows** (section 3, beat: logons, distinct hosts, first-seen hosts per user per day).
- The mean and standard deviation are dragged by one bad day, so we need **robust location and scale** (section 4, beat: a week of 4 to 6 logons, one earlier day at 60).
- An entity's own past can be the wrong yardstick, so we need **peer comparison arithmetic** (section 5, beat: the backup account against ordinary users; the group's construction is M4's).
- Behaviour moves, and following it is how a baseline can learn an attacker: **EWMA and update rules** (section 6, beat: a permanent step in daily logons).
- Normal has a rhythm, so a flat baseline calls every Sunday an attack: **seasonality, F6** (section 7, beat: the Sunday job).
- Every threshold is an alert rate: **what a z threshold costs per day** (section 8, beat: 10,000 entity-days).
- A window that already holds the attacker teaches it as normal: **F4** (section 9, beat: seven days at 40 logons inside 28).
- An entity with no past has no baseline: **F5** (section 10, beat: 30 new entities a day).

---

## What do we count? Behavioural features and their windows

*Plain question: what are the numbers a baseline summarises, and how do we build them so that a day's baseline cannot see that day?*

One row is one **entity-day** (notation block); zero counts fill the days of no activity, because a baseline built only from active days overstates normal activity (own reasoning). As-of construction and look-ahead leakage (F2) are M1's; here we only use them. Five feature families:

| Family | Authentication example | What it answers | The trap |
|---|---|---|---|
| Count | logons per day | how much | heavy right tail; a count of zero is information |
| Distinct count | distinct destination hosts per day | how broad | tracks the count; a broad day is not a busy day |
| Ratio | failed logons over all logons | how clean | undefined at zero logons: state a convention |
| Rarity | how few entities touched a destination host before the scored day | how unusual is what was touched | needs the population's history as of that day |
| Novelty | destination hosts this entity has never touched before | what is new for this entity | true of everything on an entity's first day (section 10) and of every host on the table's first day |

Rarity follows inverse document frequency: a match on a less frequent term is worth more, so weight by collection frequency [sparckjones1972specificity]. Here the "term" is a destination host and the "collection" the entities seen before the scored day; an entity-day's rarity value is that of the rarest host it touched (formula and edge cases are this module's, see Unsupported). Novelty is a first-seen flag: a host's first day for that entity.

**Window choices.** Three knobs. The **feature window** is how long the row covers (one day). The **baseline window** `L` is how many past days the baseline summarises. The **gap** `g` is how many of the most recent days are left out, shifting the window's end back with `L` held fixed (zero by default; section 9 gives a reason to widen it). In DuckDB the baseline window is a window frame: the docs state that "all aggregate functions can be used in a windowing context", that a frame may be `ROWS`, `RANGE` or `GROUPS`, that a `RANGE` delta can be an `INTERVAL`, and that `EXCLUDE CURRENT ROW` omits the scored row [duckdbndwindow]. A first-seen flag needs no future: with `ORDER BY` the default frame ends at the current row [duckdbndwindow], so `min(day) OVER (PARTITION BY entity_id, dest ORDER BY day)` is each pair's first day; zero-fill rows come from a calendar join from each entity's first day.

> **Interview probe (Implement):** Write the trailing 28-day baseline of logons per entity so that the scored day is not in its own baseline. *Follow-up:* your table holds active days only and an entity is silent for three days; what does your baseline now describe?

> **Stack at a glance:** DuckDB window frames (`RANGE ... INTERVAL`, `ROWS`, `EXCLUDE CURRENT ROW`) [duckdbndwindow].

> **Tradeoff (the ledger entry):** zero-filled entity-days cost table size and mostly-zero columns that break a scale estimate (section 4); accepted because active-days-only baselines overstate normal. Section 8 prices `L`; the gap and zero-filling are not priced here.

> **Alert budget:** features do not alert; `W` does not depend on them, but the number of features `n_feat` per entity-day multiplies the alert chances (section 8).

---

## What is normal for one entity, robustly? Median, MAD and the robust z-score

*Plain question: how do I summarise an entity's recent days so that one wild day does not move the summary?*

Start with the tiny case, out of sample: the baseline is the six past days `4, 5, 5, 6, 5, 4` (`ASSUMED:` toy counts) and today logs 60, a script gone wrong or an attacker.

*Hand-computed illustration (not measured).* The **median** (the middle value when sorted) of `4, 4, 5, 5, 5, 6` is 5. Distances from it, sorted: `0, 0, 0, 1, 1, 1`; their median is 0.5. That is the **median absolute deviation**, `MAD = median(|x_i - med|)`, here 0.5.

The robust z-score rescales the MAD to "standard deviations" for Gaussian data. For a standard normal the 0.75 quantile is 0.6745, so half the values lie within 0.6745 of the median: `MAD = 0.6745 sigma`, hence `sigma_hat = MAD / 0.6745 = 1.4826 MAD`. The constant `1.4826` is the one in the literature's definition `MAD_n = 1.4826 med_i |x_i - med_j x_j|` [rousseeuw1993alternatives]; the handbook's "modified Z-score" is the same statistic written with `0.6745`:

```
robust z   z = (x - med) / (1.4826 * MAD)     equivalently   mod_z = 0.6745 * (x - med) / MAD   [nistndoutliers]
```

*Hand-computed illustration (not measured).* Here `z(60) = (60 - 5) / (1.4826 x 0.5) = 74.2`; mean 4.83 and sample standard deviation 0.75 give `73.3`: with a clean baseline both flag it. The difference appears when the baseline already holds a bad day: baseline `4, 5, 5, 6, 5, 4, 60` (the 60 was yesterday), new day 20. Mean 12.7 and standard deviation 20.9 give `z = (20 - 12.7) / 20.9 = 0.35`; median 5 and MAD 1 give `z = (20 - 5) / 1.4826 = 10.1`. One bad day inflates the standard deviation of every later score; the median moves only to the next sorted value. (In-sample, a point in its own window cannot exceed `(n - 1) / sqrt(n)`, `6 / sqrt(7) = 2.27` for `n = 7` [nistndoutliers]; hence the out-of-sample protocol.) The handbook attributes the modified Z-score to Iglewicz and Hoaglin, who "recommend that modified Z-scores with an absolute value of greater than 3.5 be labeled as potential outliers" [nistndoutliers]. The MAD "is very robust as witnessed by its bounded influence function and its 50% breakdown point" [rousseeuw1993alternatives]: contamination of half the window breaks it (section 9).

**What the MAD costs.** Its Gaussian efficiency is 37%, and it is "aimed at symmetric distributions" [rousseeuw1993alternatives]: on a short window it is a noisy scale, and on a skewed feature it is a biased one. Two practical fixes are this module's own: transform a heavy right tail first (`log1p(x) = ln(1 + x)`, which keeps zero counts at zero), and floor the scale, `sigma_hat = max(1.4826 MAD, s_min)`, because a mostly-constant count has `MAD = 0` and a division by zero (`s_min` is a modelling choice; `ASSUMED:` `s_min = 0.5` logons).

**The scikit-learn tool and its limit.** `RobustScaler` "removes the median and scales the data according to the quantile range (defaults to IQR: Interquartile Range)", with `quantile_range=(25.0, 75.0)`, statistics computed independently per feature on the training set [scikitlearn2026robustscaler]. It is the median-and-IQR sibling of this statistic (a Gaussian IQR is `2 x 0.6745 sigma = 1.349 sigma`), but it fits **one** median per column over the pooled table, not one per entity, so it compares a row with everyone's rows (not the same-day group of section 5), not with the entity's own past. A per-entity baseline is a windowed statistic: DuckDB's `median`, `mad` (`median(abs(x - median(x)))`) and `quantile_cont` are aggregates [duckdbndaggregates], so they run over a window frame [duckdbndwindow].

```sql
-- per-entity trailing baseline (14 days here), scored day excluded; the 0.5 is s_min, flooring a zero MAD
SELECT entity_id, day, n_logons,
       (n_logons - median(n_logons) OVER w)
         / greatest(1.4826 * mad(n_logons) OVER w, 0.5)  AS robust_z
FROM entity_day
WINDOW w AS (PARTITION BY entity_id ORDER BY day
             RANGE BETWEEN INTERVAL 14 DAYS PRECEDING AND CURRENT ROW EXCLUDE CURRENT ROW);
```

> **Interview probe (Derive):** Why is the constant in the robust z-score 1.4826? *Follow-up:* an entity logs exactly 3 logons a day for 25 days and then 4; what is its robust z-score and what do you do about it?

> **Spine:** a user-day of 20 logons scored against a week of 4 to 6 that holds one earlier 60 is z = 10.1 by median and MAD but 0.35 by mean and standard deviation. The decision this section changes is which location and scale feed every later threshold.

> **Stack at a glance:** `RobustScaler` (median and IQR, per column, pooled) [scikitlearn2026robustscaler]; DuckDB `median`, `mad`, `quantile_cont` over a window frame, per entity [duckdbndaggregates; duckdbndwindow].

> **Tradeoff (the ledger entry):** a median-and-MAD baseline costs efficiency and needs a floor on a zero MAD; accepted because mean and standard deviation are moved by the very days they should flag.

> **Alert budget:** the statistic sets `sigma_hat`; `N` is then a property of the cut (section 8).

---

## Compared with whom? Own history and peers

*Plain question: should an entity be compared with its own past, with entities like it, or both?*

Two baselines, two z-scores. **Own:** `z_own = (x - med_e) / sigma_hat_e`, the entity's median and scale over its last `L` days. **Peer:** `z_peer = (x - med_G) / sigma_hat_G`, the median and scale of the same-day values of the entities in its group `G` (the scored entity included, negligible at 1,000 members). Who is in `G` is M4's (construction, minimum size, F8); this section is the arithmetic and what each baseline can and cannot see.

*Hand-computed illustration (not measured), `ASSUMED:` toy levels.* A backup account logs 40 logons a day for weeks; its own median is 40 with `sigma_hat_e = 2`, and today it logs 41: `z_own = 0.5`. Compared with 1,000 interactive users (median 10, `sigma_hat_G = 2`) it is at `z_peer = (41 - 10) / 2 = 15.5`, every day, so it alerts daily against the wrong group (F8). The reverse case: a user whose logons an intruder has held at 40 for more than half of the baseline window has, by section 9, an own median of 40 and `z_own` near 0 today, but against the same peers `z_peer = 15`.

Each sees what the other cannot: the own baseline is immune to a mis-chosen group but blind to history it has absorbed; the peer baseline has no cold start and cannot be taught by one entity, but is only as good as the group. Combining them by "flag if either exceeds `c`" raises the alert count to at most the sum of the two (`N <= N_own + N_peer`, a union bound).

> **Tradeoff (the ledger entry):** running both baselines costs up to the sum of their alert counts at a given cut and a group definition to maintain; accepted because each is blind where the other is not (F4 for own, F8 for peer).

> **Alert budget:** `N <= N_own + N_peer` for "either"; a single baseline's `N` is section 8's.

---

## How does a baseline follow a changing entity? EWMA and update rules

*Plain question: when an entity's normal moves for good, how long does the baseline keep alerting, and what if the move is an attacker?*

A fixed window forgets in a lump. An **exponentially weighted moving average** (EWMA) forgets smoothly. The statistic is `ewma_d = lambda x_d + (1 - lambda) ewma_{d-1}`, `0 < lambda <= 1`, started at the mean of historical data; a smaller `lambda` weights older data more [nistndewma]. The equation is due to Roberts, a geometric moving average with geometrically decreasing weights on older observations [roberts1959geometric; nistndewma]; Hunter exposited it as a control chart alongside Shewhart and CUSUM [hunter1986ewma]. The handbook gives `lambda` between 0.2 and 0.3 as usual and calls the choice "somewhat arbitrary" [nistndewma].

*Hand-computed illustration (not measured).* The weight on a value `a` days old is `lambda (1 - lambda)^a`: for `lambda = 0.2`, `0.2, 0.16, 0.128, ...`. The weight's **half-life** is the age at which `(1 - lambda)^a = 0.5`: `a = ln 0.5 / ln 0.8 = 3.1` days for `lambda = 0.2` and `6.6` days for `lambda = 0.1` (`ASSUMED:` choices). For independent data the variance of the statistic is about `lambda / (2 - lambda)` of the data variance [nistndewma]: `0.2 / 1.8 = 0.111`, a standard deviation a third as large.

Now the question. Score day `j` after a permanent step by `Delta` against the baseline (`ewma` for rows 1 and 2, the window's median for row 3): `res_j = x - baseline_{j-1}`. `ASSUMED:` the baseline sits exactly at 10 before the step, the data are exactly `10 + Delta` after it (no noise), and the scale is fixed at `sigma_hat = 2` for every row, the windowed median included, with `c = 3`, so an alert needs `res_j > 6` (this isolates the update rule). A step from 10 to 20 (`Delta = 10`) is a benign new workload; a step from 10 to 40 (`Delta = 30`) is, say, an intruder. Four update rules:

| Update rule | Alert days, `Delta = 10` | Alert days, `Delta = 30` | Why |
|---|---|---|---|
| EWMA, `lambda = 0.2`, learns every day | 3 | 8 | `res_j = Delta x 0.8^(j-1)` stays above 6 while `0.8^(j-1) > 6/Delta` |
| EWMA, but a flagged day updates with `ewma + 6` instead of `x` (clipped) | 4 | 20 | `ewma` rises at most `0.2 x 6 = 1.2` a day, so `res_j = Delta - 1.2 (j-1)` |
| Trailing 28-day median, learns every day | 14 | 15 | the median moves only when half the window is new (section 9) |
| Freeze: flagged days never enter the baseline | never stops | never stops | the baseline stays at 10, so `res_j = Delta` forever |

*Hand-computed illustration (not measured).* Row 1, `Delta = 10`: `0.8^2 = 0.64 > 0.6` but `0.8^3 = 0.512`: 3 days (`0.8^7 = 0.21 > 0.2 > 0.8^8` gives 8 for `Delta = 30`). Row 3: with 14 new and 14 old values the median is `(10 + 20)/2 = 15`, residual 5, below 6, so `Delta = 10` last alerts with 13 new (day 14); for `Delta = 30`, 14 new gives `(10 + 40)/2 = 25`, residual 15, still an alert, and 15 new gives 40.

The table is the tradeoff, with no free row. Fast learning silences a benign shift in 3 days and an intruder's step in 8 (then the attacker is normal: F4); the clipped update stretches both to 4 and 20; freezing alerts on both indefinitely. Counts differ by step size and rule, but no row reads intent: a benign step and an attack of the same size ring equally long, by construction. The choice is which error costs less, and an analyst verdict fed back is what separates them (M7 owns the retraining policy; M6 the labels). The same mechanism applied deliberately over months is F15, M7's.

> **Interview probe (Derive):** What is the half-life of an EWMA with `lambda = 0.2`, and what would you pick for `lambda` on daily logon counts? *Follow-up:* the entity's normal rises permanently by 10 with `sigma_hat = 2` and `c = 3`; how many days does a learn-every-day EWMA alert, and what happens if flagged days are excluded from the update?

> **Stack at a glance:** the recursion is one line over an ordered series; DuckDB supplies the trailing-median variant (section 4); the docs read show no EWMA window primitive, and none is claimed.

> **Tradeoff (the ledger entry):** a slow-learning baseline costs more alert days after each legitimate shift; accepted only until learning faster would teach an attacker as normal sooner (F4).

> **Alert budget:** alert days after a shift of size `Delta` are the table's; each is one alert, so a shift costs `(alert days) x t` minutes per entity.

---

## Why does every Sunday alert? Seasonality (F6)

*Plain question: if an entity is busy every Sunday, why does a baseline built from the last 28 days flag every Sunday?*

Because the baseline described the other six days. A service account runs a job on Sundays: about 2 or 3 logons on a day that is not a Sunday, about 100 on Sunday (`ASSUMED:` levels). A flat 28-day window holds 24 non-Sunday days and 4 Sundays. *Hand-computed illustration (not measured):* the 24 values of 2 or 3 are more than half the window, so the median lies in `[2, 3]` and the MAD is at most 1; a Sunday of 100 is at least `(100 - 3) / 1.4826 = 65` robust standard deviations out (section 11 computes a 14-day case: 134). The rhythm is a regularity the baseline did not model (F6).

The simplest model of a rhythm is the **seasonal naive** idea: compare with "the last observed value from the same season" [hyndman2012forecasting]. Here the season is the day of week, so Sunday is baselined only on past Sundays: partition by `(entity, day of week)` and take the last 8 of them.

```sql
-- same-weekday baseline: previous 8 same-weekday rows (8 weeks, since every day has a row), scored row excluded
SELECT entity_id, day, n_logons,
       (n_logons - median(n_logons) OVER w) / greatest(1.4826 * mad(n_logons) OVER w, 0.5) AS robust_z
FROM entity_day
WINDOW w AS (PARTITION BY entity_id, dayofweek(day) ORDER BY day
             ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING);
```

The cost is data per cell: 56 days of history give 8 values per weekday, so the median and especially the MAD (efficiency 37%, section 4) are noisy, and this baseline's cold start (section 10) is eight weeks, not `n_min` days. Hour of day and the working calendar are further seasons with the same trade; a holiday is a calendar fact no per-entity history contains (a population-level fix is a design option, not evaluated here).

*Hand-computed illustration (not measured).* `ASSUMED:` 5% of `W = 10,000` entities, 500, have a weekly job. Under a flat baseline each alerts once a week: `500 / 7 = 71` alerts a day, more than the `k = 48` the notation block's staffing can read. Under a same-weekday baseline they alert at the nominal Gaussian rate of section 8: `500 x 0.00135 = 0.68` a day. Section 8's few-day correction for 8 values (mean-and-standard-deviation form; not computed for the MAD) is `P(Student-t, 7 degrees of freedom > 3 / sqrt(1 + 1/8)) = 0.0127`, so `500 x 0.0127 = 6.4` a day.

> **Interview probe (Implement):** Make the baseline aware of day of week in DuckDB; which window and partition do you use? *Follow-up:* with 8 past values per weekday, how stable is the MAD, and what do you do when it is zero?

> **Stack at a glance:** DuckDB `PARTITION BY entity_id, dayofweek(day)` with a `ROWS` frame [duckdbndwindow]; `dayofweek` is not described in the docs pages read here (see Unsupported).

> **Tradeoff (the ledger entry):** a seasonal baseline costs data per cell (one seventh of the days for a weekday) and a longer cold start; accepted because the flat baseline alerts every cycle on a regularity.

> **Alert budget:** flat: `N = 500 / 7 = 71` per day from these entities; seasonal: `N = 500 q(c) = 0.68` nominal, 6.4 with the 8-value factor. Triage `t` for the 71 is mostly wasted, which is how seasonality turns into F14 (M7).

---

## What does a z threshold cost in alerts per day?

*Plain question: if I flag `z > 3`, how many alerts per day is that, and when is the arithmetic wrong?*

If the scores are independent standard normal, the chance of exceeding `c` is `q(c) = 1 - Phi(c)`, with `Phi(c) = (1 + erf(c / sqrt 2)) / 2` (values below computed with scipy `stats.norm.sf`). Alerts a day are then `N = q(c) x W` (two-sided doubles it). This is the **nominal** rate; counts are discrete and autocorrelated (section 13), so no real feature is exactly this.

*Hand-computed illustration (not measured).* One feature, one-sided, `W = 10,000`:

| cut `c` | `q(c)` | `N = q(c) x W` | `C = N x t` | fits `B = 480`? |
|---|---|---|---|---|
| 2 | 0.02275 | 227.5 | 2,275 | no |
| 2.5 | 0.00621 | 62.1 | 621 | no |
| 3 | 0.00135 | 13.5 | 135 | yes |
| 3.5 | 0.00023 | 2.3 | 23 | yes |

Three corrections.

**More features multiply it.** With `n_feat = 10` independent features (`ASSUMED:`) each cut at 3, `P(any exceeds) = 1 - (1 - 0.00135)^10 = 0.0134`: 134 alerts a day, about `n_feat` times 13.5. To keep `N` at 48 each feature needs `q_feat = 1 - (1 - 0.0048)^(1/10) = 0.00048`, a cut of 3.30 (normal quantile, scipy `stats.norm.isf`). Real features are not independent; this is the illustration.

**A baseline estimated from few days is noisier than the formula assumes.** For independent Gaussian data with the mean and sample standard deviation `s` estimated from `n` past days, `(x - mean) / (s sqrt(1 + 1/n))` follows a Student-t distribution with `n - 1` degrees of freedom (a textbook prediction-interval fact, own reasoning, mean-and-standard-deviation form only). The exceedance of a raw `z > 3` is then `P(Student-t_{n-1} > 3 / sqrt(1 + 1/n))`, from the Student-t CDF (scipy `stats.t.sf`; not redoable by hand from this text): 0.0155 for `n = 7` (155 alerts a day, 11.4 times the nominal 13.5), 0.00622 for `n = 14`, 0.00326 for `n = 28`, 0.00218 for `n = 56`. The corrections stack: `n = 7` with `n_feat = 10` is `1 - (1 - 0.01545)^10 = 0.144`, 1,442 alerts a day at `W = 10,000`. No closed form is claimed for the robust (MAD) statistic; these numbers show the direction of its error, not its size.

**Heavy tails break the table** (the Gaussian `q(c)` assumes tails as thin as a normal's). As a stand-in for a heavy tail (`ASSUMED:` Student-t with 3 degrees of freedom; no claim that any feature has it), score a series with that distribution robustly. Its MAD is its 0.75 quantile, 0.765, so `sigma_hat = 1.4826 x 0.765 = 1.134`, and a robust `z > 3` means a raw value above `3 x 1.134 = 3.40`. This Student-t has the closed tail `P(T > x) = 1/2 - (1/pi)[ (x/sqrt 3) / (1 + x^2/3) + arctan(x / sqrt 3) ]`, giving `P(T > 3.40) = 0.0212` (checked against scipy): 212 alerts a day, 15.7 times the Gaussian 13.5. The robust statistic fixed the scale, not the tail. So stop reading `c` off a normal table and set the cut from the budget: the top `k` entity-days of the day, or the `1 - q_max` quantile of z-scores in a clean calibration window; for this stand-in that quantile at `q_max = 0.0048` is a robust z of 5.2, not the Gaussian 2.59.

> **Interview probe (Derive):** Flagging `z > 3` one-sided over 10,000 entity-days with 10 independent features, how many alerts a day, and what cut makes it 48? *Follow-up:* the true distribution has heavier tails than the normal; which direction is your error, and why does a robust scale not fix it?

> **Interview probe (Defend):** A colleague says "z > 3 is a 1-in-740 event, so it is rare enough to alert on". What is wrong with that sentence? *Follow-up:* what changes if the baseline window is 7 days?

> **Stack at a glance:** none new; the budget arithmetic is the notation block's; M7 owns the general model.

> **Tradeoff (the ledger entry):** a budget-derived cut costs sensitivity (an attack below rank `k` is dropped) and a calibration window to maintain; accepted because a Gaussian cut on other data yields a queue nobody reads (F14).

> **Alert budget:** `N = q(c) x W` nominal; with `n_feat` features and `n` days, `W x (1 - (1 - q_n)^n_feat)` with `q_n` the Student-t exceedance above; replaced by the budget-derived cut when tails are heavy; `C = N x t`.

---

## What if the attacker is already in the window? The contaminated baseline (F4)

*Plain question: what does the baseline learn when part of the window is the attack itself, and which estimators can say no?*

The window holds what the entity did, whatever that was. *Hand-computed illustration (not measured):* an intruder active for seven of the last 28 days; 21 clean days (seven each of 9, 10, 11 logons; `ASSUMED:` toy levels), seven days at 40, then the score of another 40.

| Estimator | Location | Scale | z of 40 |
|---|---|---|---|
| mean, sample standard deviation | 17.5 | 13.2 | 1.70 |
| median, 1.4826 MAD | 10.5 | 1.48 (MAD 1.0) | 19.9 |

(Mean: `(63 + 70 + 77 + 280) / 28 = 17.5`; sample standard deviation `13.25`, so `(40 - 17.5) / 13.25 = 1.70`. Median: the 14th and 15th sorted values are 10 and 11. MAD: 14 distances of 0.5, 7 of 1.5, 7 of 29.5; the 14th and 15th sorted are 0.5 and 1.5, so 1.0.) Only the robust version flags it. Its protection has a limit: with 12 or 13 of the 28 days at 40 the median stays near 10.5; with 14 it is the midpoint of the 14th and 15th sorted values, `(10 + 40) / 2 = 25`; with 15 the median is 40 and the MAD is 0 (hence the floor of section 4). This is the 50% breakdown point of section 4 [rousseeuw1993alternatives]: past half the window, the attack is the majority and so the baseline.

A robust estimator cannot separate a slow ramp from the entity's own drift: every day of the ramp enters the window before it is far enough out to flag (section 6 shows this for a step, not a ramp). Three responses, each with a cost: a **gap** (score today against a window of the same length `L` that ends `g` days ago, so a ramp starting inside the last `g` days is not yet baseline; it helps only when `g` exceeds the ramp's length; cost: a baseline `g` days stale); **freezing** flagged days out (section 6: alerts persist; the handbook's warning is in Where the literature disagrees); and **deliberate poisoning**, F15 and M7's.

> **Interview probe (Derive):** A 28-day window has `m` days at 40 and the rest near 10. At what `m` does the median-and-MAD z-score of a 40 stop flagging, and why? *Follow-up:* what are the median and MAD at `m = 15`, and what does the floor of section 4 do there?

> **Spine:** this toy (not the opening scene's account, but the same mechanism): z = 1.7 by mean and standard deviation, 19.9 by median and MAD. The decision this section changes is the estimator and the gap, not the threshold.

> **Stack at a glance:** the same DuckDB window aggregates as section 4 (`median`, `mad`), with the frame's end moved back by the gap (a `RANGE BETWEEN ... PRECEDING AND ... PRECEDING` frame with bounds `L + g` and `g` days back, `g >= 1`; the end-bound form is not in the docs read, see Unsupported).

> **Tradeoff (the ledger entry):** a robust estimator with a gap costs efficiency and freshness; accepted because mean and standard deviation measure the attack's own effect.

> **Alert budget:** contamination does not change `N` on the day it is learned, which is the danger: the intruder's alerts end after section 6's learning days (8 for a step of 30) and `N` falls with no change in risk.

---

## What is normal for an entity with no history? Cold start (F5)

*Plain question: a new laptop or account has no past; what do we compare it with, and how many alerts does each choice buy?*

Every statistic above needs history; a new entity has `n = 0`, and every host it touches is first-seen. Four policies:

1. **Alert on everything.** No baseline, every feature novel: treat each day as anomalous.
2. **Silence.** Score nothing until `n >= n_min` days exist (for the flat baseline; the same-weekday baseline of section 7 needs eight weeks). The owner's go-live note has this shape: a customer is eligible only after `K` orders (orders there, days here) and alarms stay off until the first legitimate model exists (`alarms_enabled: false`).
3. **Peer fallback.** Score against the peer baseline of section 5 (group chosen by M4's rules) until `n_min`.
4. **Prior with shrinkage.** Blend the entity's own estimate with a prior (usually the peer group's) with weight `n / (n + n0)` on the entity: `mu = (n x_bar + n0 mu_peer) / (n + n0)`, where `n0` is a pseudo-count of days of prior belief and only the location is shrunk (this form is the module's, see Unsupported). Pulling many individual estimates toward a pooled one is Stein's idea: for three or more normal means his estimator dominates the maximum-likelihood one, and Efron and Morris reach the same family by empirical Bayes [efron1973stein].

*Hand-computed illustration (not measured), `ASSUMED:` toy levels.* With `n = 3` days, own mean 10, peer mean 40 and `n0 = 7`: weight on itself `3 / 10 = 0.3`, `mu = 0.3 x 10 + 0.7 x 40 = 31`; the weight is 0.5 at `n = 7` and 0.8 at `n = 28`.

*Alert count.* `ASSUMED:` 30 new entities arrive per day, none leave, and each is cold for `n_min = 7` days, so 210 of the `W = 10,000` entity-days are cold (30 x 7); the other 9,790 are warm. The table uses the **nominal** Gaussian rate of section 8 for one feature at `c = 3`: `0.00135 x 9,790 = 13.2` a day. Section 8's corrections raise it: at `n = 7` the rate is 0.0155, `9,790 x 0.0155 = 152` a day, and with `n_feat = 10` as well `9,790 x 0.1442 = 1,412`; the "fits" column holds only at the nominal rate.

| Cold-start policy | Cold-entity alerts per day | Total `N` | Against `k = 48` (nominal warm rate) |
|---|---|---|---|
| Alert on everything | 210 | 223 | `223 / 48 = 4.6` times the queue |
| Silence | 0 | 13.2 | fits; 210 entities are blind for a week |
| Peer fallback, right group | `210 x 0.00135 = 0.28` | 13.5 | fits |
| Shrinkage | between peer fallback and the own baseline as `n` grows; not priced here | | |

The silence row hides a security cost: a newly created account is a place an attacker may start, unobserved for `n_min` days (own reasoning, unsourced). Peer fallback inherits M4's F8 risk: a new entity placed in a wrong group alerts every day, as section 5's backup account does. Whichever policy is chosen, a cold entity's novelty features must be masked or rebased: "first time seen" is true of everything on day one.

> **Interview probe (Defend):** A new service account appears and every one of its first-seen destinations flags. What policy do you use for the first week, and what does an attacker create to exploit it? *Follow-up:* count the alerts per day your policy costs if 30 new entities arrive daily.

> **Spine:** new laptops and accounts on LANL `[real]` authentication are the cold-start flow; with the assumed 30 arrivals a day and seven days, 210 cold entity-days are 4.4 times the queue (`210 / 48`) if all alert. The decision this section changes is the policy for `n < n_min`, and `n_min` itself.

> **Stack at a glance:** DuckDB `count` over the entity's own history (`n`) selects the policy per row; nothing new.

> **Tradeoff (the ledger entry):** silence costs a blind week for every new entity; accepted only when the queue cannot afford the alternatives.

> **Alert budget:** `N = N_warm + N_cold`, with `N_cold` = 210 (everything), 0 (silence) or 0.28 (right peers); shrinkage is not priced; `n_min` scales the cold population (arrivals per day times `n_min`).

---

## Worked example: one backup account, two baselines

*One invented entity, not a pipeline and not a dataset claim; the spine is LANL `[real]` authentication; every number is an `ASSUMED:` toy.*

One service account, three weeks starting on a Monday. Daily logons for days 1 to 20: weeks one to three, Monday to Saturday `2, 3, 2, 2, 3, 2 | 3, 2, 2, 3, 2, 3 | 2, 2, 3, 2, 2, 3`, with Sundays (days 7 and 14) at 98 and 104. Day 21, a Sunday, logs 102. Is that anomalous for this account?

*Flat baseline, the trailing 14 days (days 7 to 20), scored day excluded.* The 14 sorted values are seven 2s, five 3s, 98 and 104. The median is the midpoint of the 7th and 8th: `(2 + 3)/2 = 2.5`. Distances from 2.5: twelve of 0.5, then 95.5 and 101.5, so the MAD is 0.5, `sigma_hat = 0.74`, and `z = (102 - 2.5)/0.74 = 134`. An alert; with a scale this small every Sunday scores in the hundreds. Mean and sample standard deviation would give `z = (102 - 16.5)/35.8 = 2.4`: the same data, a quiet verdict, for the wrong reason: the legitimate Sundays inflate the standard deviation, the effect section 9 shows for attack days.

*Same-weekday baseline, past Sundays only (days 7 and 14).* Median 101; distances 3 and 3, MAD 3, `sigma_hat = 4.45`; `z = (102 - 101)/4.45 = 0.22`. Not an alert. Two Sundays are far too few for a stable MAD (section 7 uses eight); the contrast is the point.

One choice of partition key gives 134 or 0.22. The queries of sections 4 and 7 were run on this series on DuckDB 2.0.1 in an earlier pass; no output is shown, so the medians and MADs above stand as hand computation.

**One decision record.** *Decision:* score this class of account against its same-weekday history with a floor `s_min = 0.5`, falling back to the flat baseline until eight same-weekday values exist. *Cost:* eight weeks of cold start, a noisy MAD, and during those weeks the flat fallback alerts every Sunday, the failure the decision exists to avoid; *accepted because* after them the Sunday alerts end, where the flat baseline alerts every Sunday for ever. *What would change it:* if the job moved to another weekday, the partition would alert on the new day until enough values accumulate.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** For **one** entity class (say interactive users) define a population and choose a baseline policy; state the daily alert count it implies by hand.

1. **Population.** State `W`, the share of new entities per day and the share with a weekly rhythm. Reuse the notation block's `t`, `B`, `k` or replace them with your own `ASSUMED:` values.
2. **The five choices.** Window `L` and gap; update rule (learn every day, clipped, frozen, windowed median); robust statistic (median and MAD, floor `s_min`); partition key (entity, or entity and weekday); cold-start policy and `n_min`. One sentence of reason each, naming the failure code it controls (F4: window, gap, rule, statistic; F6: partition; F5: cold start).
3. **The count.** `N = N_cold + N_warm`, each entity-day counted once. `N_cold` is section 10's row for your policy. `N_warm` is the warm entities times `1 - (1 - q_n)^n_feat`, with `q_n = P(Student-t_{n-1} > c / sqrt(1 + 1/n))` for your window's `n` (section 8, a guide for the MAD). The weekly-rhythm entities are inside the warm ones: about `share x W / 7` a day under a flat partition, `q_n` with `n = 8` under a weekday partition. Compare with `k`.
4. **If it overshoots `k`.** Say which one choice you would change first and what it costs; `c` is then set from the budget (section 8), not read off a normal table.

**Why this exercise matters.** Each choice trades noise against blindness, and each can be priced in alerts a day with arithmetic a reader can redo. A baseline policy that cannot state its alert count has no budget to defend (F14, M7).

---

## Where the literature disagrees

- **The median-and-MAD baseline is "robust" and a `3` or `3.5` cut is a safe threshold.** This module says the robust z-score is not moved by a bad day. The source says the MAD is "aimed at symmetric distributions and its low (37%) Gaussian efficiency" [rousseeuw1993alternatives]. Changed: the module states the efficiency cost, transforms skewed counts first, and sets the cut from the budget (section 8).
- **EWMA limits at `L_ewma = 3`** (written `k` in the handbook). The handbook's chart takes `k` "either set equal 3 or chosen using the Lucas and Saccucci (1990) tables. The data are assumed to be independent and these tables also assume a normal population." [nistndewma]. Daily entity counts are autocorrelated (a weekly rhythm) and may be heavy-tailed (section 8 shows only what a heavy-tailed stand-in would do, with no claim that any feature has one), so those tables need not transfer. Changed: this module uses the EWMA recursion and its variance factor but never the tabulated limits.
- **Excluding flagged days from the baseline.** Section 6's "freeze" and section 9's response remove flagged days. The handbook says: "In some cases, it may not be possible to determine if an outlying point is bad data. Outliers may be due to random variation or may indicate something scientifically interesting. In any event, we typically do not want to simply delete the outlying observation." [nistndoutliers]. Changed: freezing is presented as a policy with a permanent-alert cost, not as the default; clipped updates are the milder option.

---

## Sources

### Primary papers

- [Alternatives to the Median Absolute Deviation](https://doi.org/10.1080/01621459.1993.10476408) — Peter J. Rousseeuw, Christophe Croux. *Journal of the American Statistical Association, 1993.*
  `rousseeuw1993alternatives` · accessed: 2026-12-14 · owns: `MAD_n = 1.4826 med|x_i - med x_j|`, its bounded influence function, 50% breakdown point, 37% Gaussian efficiency and symmetric-distribution aim (abstract read only, from the OpenAlex record; fields from Crossref)
- [Control Chart Tests Based on Geometric Moving Averages](https://doi.org/10.1080/00401706.1959.10489860) — S. W. Roberts. *Technometrics, 1959.*
  `roberts1959geometric` · accessed: 2026-12-14 · owns: the geometric moving average with the most recent observation weighted most and earlier ones geometrically less (abstract read only; fields from Crossref)
- [The Exponentially Weighted Moving Average](https://doi.org/10.1080/00224065.1986.11979014) — J. Stuart Hunter. *Journal of Quality Technology, 1986.*
  `hunter1986ewma` · accessed: 2026-12-14 · owns: the EWMA exposited as a control chart for the problems of Shewhart and CUSUM charts (abstract read only; fields from Crossref)
- [A Statistical Interpretation of Term Specificity and its Application in Retrieval](https://doi.org/10.1108/eb026526) — Karen Sparck Jones. *Journal of Documentation, 1972.*
  `sparckjones1972specificity` · accessed: 2026-12-14 · owns: weighting terms by collection frequency, the origin of inverse document frequency (abstract read only; Crossref prints the name `KAREN SPARCK JONES`; the module's rarity feature is an analogy, see Unsupported)
- [Stein's Estimation Rule and its Competitors, An Empirical Bayes Approach](https://doi.org/10.1080/01621459.1973.10481350) — Bradley Efron, Carl Morris. *Journal of the American Statistical Association, 1973.*
  `efron1973stein` · accessed: 2026-12-14 · owns: Stein's estimator dominating the maximum-likelihood estimator for three or more normal means, and the empirical-Bayes route to that family (abstract read only; the title's dash is a comma here)
- [1.3.5.17. Detection of Outliers](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm) — NIST/SEMATECH e-Handbook of Statistical Methods. *NIST/SEMATECH e-Handbook of Statistical Methods, nd.*
  `nistndoutliers` · accessed: 2026-12-14 · owns: the modified Z-score with 0.6745 and its 3.5 cut attributed to Iglewicz and Hoaglin; the maximum z-score `(n-1)/sqrt(n)`; the caution against deleting outliers
- [6.3.2.4. EWMA Control Charts](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm) — NIST/SEMATECH e-Handbook of Statistical Methods. *NIST/SEMATECH e-Handbook of Statistical Methods, nd.*
  `nistndewma` · accessed: 2026-12-14 · owns: the EWMA recursion and its attribution to Roberts (1959), the role of `lambda`, the 0.2 to 0.3 range, the variance factor `lambda/(2 - lambda)`, the limits at 3 and their independence and normality assumption
- [Forecasting: Principles and Practice, 3rd edition (page: simple forecasting methods)](https://otexts.com/fpp3/simple-methods.html) — Rob J Hyndman, George Athanasopoulos. *OTexts, 2012 (online book; the page shows "© 2012–").*
  `hyndman2012forecasting` · accessed: 2026-12-14 · owns: the seasonal naive method, each forecast equal to the last observed value from the same season

### Datasets

none; dataset facts (LANL `[real]`, CERT `[simulated]`) are owned by M1 (not cited here).

### Docs

DuckDB: the unversioned `/docs/stable/` path redirected to `/docs/2.0/` on 2026-12-14, so version **2.0** is the pinned reading. The SQL in this module was run on pip `duckdb` 2.0.1 in an earlier pass (not re-run in Step 8); no output is shown.

- [Window Functions](https://duckdb.org/docs/2.0/sql/functions/window_functions.html) — DuckDB. *DuckDB documentation, 2.0, nd.*
  `duckdbndwindow` · accessed: 2026-12-14 · owns: window frames (`ROWS`, `RANGE`, `GROUPS`), `RANGE` with `INTERVAL`, `EXCLUDE CURRENT ROW`, the default frame, "all aggregate functions can be used in a windowing context", the `WINDOW` clause
- [Aggregate Functions](https://duckdb.org/docs/2.0/sql/functions/aggregates.html) — DuckDB. *DuckDB documentation, 2.0, nd.*
  `duckdbndaggregates` · accessed: 2026-12-14 · owns: `median`, `mad` (`median(abs(x - median(x)))`), `quantile_cont`

scikit-learn: the `RobustScaler` page was re-fetched on 2026-12-14 (Step 8 pass) from the versioned `/1.9/` path and shows 1.9.1.

- [RobustScaler](https://scikit-learn.org/1.9/modules/generated/sklearn.preprocessing.RobustScaler.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026robustscaler` · accessed: 2026-12-14 · owns: median-and-IQR scaling, `quantile_range` default `(25.0, 75.0)`, per-feature statistics fitted on the training set

### Owned elsewhere

none; the `RobustScaler` entry is in Docs above.

The owner's in-repo note this module links to (another repository; linked, not re-taught, not counted in the citation graph): [First go-live scenarios](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/first_go_live_scenarios.md), `Unsupervised Learning/lab/01-kmeans/first_go_live_scenarios.md`: eligibility `K`, warm-up stages with alarms off (read in this pass; the silence policy of section 10).

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes and toy premises** (premises of hand computations, not facts about any entity or dataset).
- Budget: `W = 10,000`, `t = 10`, `B = 480`, `k = 48`, `q_max = 0.0048` (the same assumed budget as M3); `n_feat = 10` independent features; the window lengths `n = 7, 14, 28, 56`.
- Section 4: baselines `4, 5, 5, 6, 5, 4` and `4, 5, 5, 6, 5, 4, 60`, scored days 60 and 20, `s_min = 0.5` logons. Section 5: 40 logons with `sigma_hat_e = 2`, today 41, 1,000 users with median 10 and `sigma_hat_G = 2`.
- Section 6: `lambda = 0.2` and `0.1`, the 28-day window, steps of 10 and 30 from level 10, `sigma_hat = 2`, `c = 3`, noise-free data. Section 7: levels 2 or 3 and about 100; 500 of 10,000 entities with a weekly job. Section 8: Student-t with 3 degrees of freedom as a heavy-tail stand-in.
- Section 9: seven each of 9, 10, 11 and seven days at 40. Section 10: 30 arrivals a day, no departures, `n_min = 7`, `n0 = 7`, own mean 10 against peer mean 40. Section 11: the 21-day series.
- The opening scene's numbers and the exercise's population are invented framing.

**Own reasoning stated without a located source.**
- Zero-filling from an entity's first activity; `s_min` and the transform-first advice; the rarity feature (per host `log(E_before / (1 + e_h))`, `e_h` of the `E_before` entities seen before the day having touched host `h`, as an analogy to inverse document frequency; an entity-day's value is the maximum over its hosts; missing at `E_before = 0`, like a ratio at zero logons); `N <= N_own + N_peer`.
- The update-rule table and the clipped-update rule; "a benign shift and an attack of the same size ring for the same number of days".
- The prediction-interval fact (`(x - mean)/(s sqrt(1 + 1/n))` is Student-t with `n - 1` degrees of freedom for independent Gaussian data) and the Student-t (3 degrees of freedom) tail formula (standard results, not cited); the tail values and quantiles themselves are scipy computations.
- The gap response; the cold-start policies, the shrinkage weight `n/(n + n0)` and its form; that silence leaves a new account unobserved for an attacker to exploit; the population-level holiday fix; the seasonal-cell data cost; that `RobustScaler`'s median and IQR share the 50% breakdown limit of section 9.

**DuckDB and scikit-learn behaviour not confirmed in the docs read.**
- `dayofweek(day)`, `greatest(...)` and the frame end bound `INTERVAL g DAYS PRECEDING`: the SQL using them ran on DuckDB 2.0.1 in an earlier pass, but they are not described on the two pages fetched.
- Whether `median` and `mad` as window functions have performance limits (the aggregates page does not say).

**Sources not fetched, claims kept out of the text.** Leys, Ley, Klein, Bernard and Licata (2013, DOI 10.1016/j.jesp.2013.03.013): only the Crossref record was readable (publisher block, mirror refused), so its median-plus-or-minus-2.5-MAD recommendation is not used. Iglewicz and Hoaglin's book: not fetched; the claim is cited to the NIST page that attributes it. Roberts, Hunter, Rousseeuw-Croux: abstract only.

---

**Verification note:** status written, not verified. Draft, simplification and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: DuckDB window and aggregate functions (docs path 2.0), scikit-learn `RobustScaler` and the preprocessing user guide (1.9.1; `RobustScaler` re-fetched in Step 8). Sources fetched in the survey: 8 (`rousseeuw1993alternatives`, `roberts1959geometric`, `hunter1986ewma`, `sparckjones1972specificity`, `efron1973stein`, `nistndoutliers`, `nistndewma`, `hyndman2012forecasting`), abstracts or handbook pages, none in full text except the two NIST pages and the Hyndman page. Not fetched: Leys et al. 2013, Iglewicz and Hoaglin, Hampel, Lucas and Saccucci 1990, Page 1954 (none carried framing in the text). The SQL ran on DuckDB 2.0.1 in an earlier pass; no output was kept and it was not re-run after the Step 8 rewrite. Step 8: one memory-less verifier round run on the survey text (55 grouped findings: 17 on arithmetic and numeric claims, 17 on unstated assumptions, 18 on inconsistencies, definition order and symbols, 3 on ambiguity, ordering and standalone reading; 43 fixed in the text, 6 settled by a stated assumption, 5 by both, 0 rejected, 1 verified-correct list needing no action); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Residual risks: (1) the Student-t corrections are for the mean-and-standard-deviation form and only show the direction of the MAD's error; (2) seasonal and cold-start counts rest on assumed rates and a steady-state population; (3) the opening scene is invented and uncited; (4) the shrinkage rule has no sourced `n0` and no priced alert count; (5) the SQL was not re-run.

**Next module:** [M3 · Unsupervised anomaly detectors](../03-unsupervised-anomaly-detectors/README.md): from one feature at a time, with a baseline per entity, to the whole entity-day row, scored by detectors that see combinations.
