# M4 · Peer groups

> **Module question:** Compared with whom is an entity unusual?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** scikit-learn (pinned 1.9.1; API claims are read from the 1.9.1 documentation, see [Docs](#docs) and the Verification note)
> **Domain spine:** one **entity-profile** table (a table design, not a dataset claim) over the three entity types of the primary spine, LANL `[real]`: users, hosts, service accounts. Dataset facts are a pointer to M1. The CERT insider-threat family `[simulated]` is not used here. Every number below is cited, a labelled hand computation, or `ASSUMED:` (the opening scene's and the exercise's invented sizes are listed in Unsupported).

## Contents

1. [Opening scene: the peers who were not peers](#opening-scene-the-peers-who-were-not-peers)
2. [The thought chain](#the-thought-chain)
3. [Why does one baseline fail, and who counts as a peer?](#why-does-one-baseline-fail-and-who-counts-as-a-peer)
4. [What is the point being clustered, and what are its features?](#what-is-the-point-being-clustered-and-what-are-its-features)
5. [How do you measure distance when features are mixed?](#how-do-you-measure-distance-when-features-are-mixed)
6. [Which clustering algorithm, and what changes when the points are entities?](#which-clustering-algorithm-and-what-changes-when-the-points-are-entities)
7. [How big must a peer group be?](#how-big-must-a-peer-group-be)
8. [How stable is group membership over time?](#how-stable-is-group-membership-over-time)
9. [Is distance to the group a score?](#is-distance-to-the-group-a-score)
10. [Worked example: users, by hand](#worked-example-users-by-hand)
11. [Design exercise](#design-exercise)
12. [Where the literature disagrees](#where-the-literature-disagrees)
13. [Sources](#sources)

> **Notation and codes used before their sections** (forward references, no claim). Alert budget (syllabus 7.3): `W` entity-windows scored a day, `N` alerts a day, `t` analyst minutes per alert, `C = N x t` analyst-minutes a day, `B` analyst capacity in minutes a day, `k = floor(B / t)` the longest alert list that fits. Groups: `n_g` is the number of members of a group *including* the entity being scored, so that entity has `n_g - 1` peers; `n_min` is the smallest `n_g` allowed to supply a baseline (section 7); `K` is the number of groups asked of an algorithm; `p_num` is the number of numeric profile columns. Failure codes (syllabus 7.1): F1 identity fragmentation; F4 contaminated baseline (attack activity inside the window a baseline is learned from); F5 cold start; F7 score read as verdict; F8 wrong comparison population (peers it does not resemble, or a group too small to be stable); F9 representation shortcut; F15 adaptive evasion. Modules M1 (data), M2 (baselines), M3 (detectors), M5 (representations) and M7 (evaluation, drift) are pointers only; each fact needed from them is stated where used.

---

## Opening scene: the peers who were not peers

*An illustrative scene: every number in it is invented.*

The team had one rule for the first quarter: an interactive user is flagged when the number of distinct servers they touch in a day sits far above the baseline of "all users". The baseline was computed once, over about a thousand accounts, and nobody revisited it. Within a week the queue had regulars. Eleven systems administrators were flagged every morning, because their work is touching many machines. The analysts closed them with "expected" and stopped reading the first page of the queue.

On the following Thursday a finance analyst pulled records from nine servers she had never touched. For her team that is a fire alarm; no one in her team touches more than two. For "all users" it was an ordinary morning: the administrators had stretched the pooled spread so wide that nine servers fell inside it. Her row was not on the first page, or the second.

A third account, a build service, was flagged on its second day. It had been grouped with a "service accounts" cluster of two members, and its only peer had been disabled the day before, so it was now a group of one: no peers, one number, no spread, and nothing for its score to be divided by.

The postmortem said "the thresholds were wrong". They were not. The same threshold had manufactured alerts for the administrators, hidden the finance analyst, and had no peers to compare the build service with. The comparison population was the error.

> **Failure mode (the module in one line):** treating a pooled or tiny group as an entity's peers (F8), not "the thresholds were wrong".

---

## The thought chain

**Root thought.** Assume (M3's subject) a detector that scores a row against "the other rows". The other rows are whoever happens to be in the table. If the table mixes administrators with clerks, a score says "unusual among everyone" and nothing about whether this entity is unusual among entities like it. So the open question is: compared with whom? (M2 owns the arithmetic of a baseline once a peer group exists; this module owns how the group is built.)

**The tree.**
- A single baseline manufactures alerts for some entities and hides others, and "peer" can mean a directory field or a learned cluster, so we need to decide **what a peer is** (section 3, beat: eleven administrators and one finance analyst).
- Clustering needs points and features, and an entity is not an entity-day, so we need the **profile table** (section 4, beat: one row per user, hosts and service accounts kept apart).
- Entity features are mixed (counts, ratios, role, operating system), and Euclidean distance cannot read a category, so we need a **mixed-type distance** (section 5, beat: two users who differ in role and in logon count).
- The clustering algorithms are the owner's notes; what changes is whether an algorithm accepts a precomputed distance, can place a new entity, and can say "no group" (section 6, beat: forty new service accounts on one morning).
- A group with fewer than two peers has no spread, so we need a **minimum size** and a policy for entities below it (section 7, beat: the build service).
- Groups are refitted, and an entity can change group, so we need **stability** (section 8, beat: the same partition with swapped labels).
- Finally an entity's distance to its group can be turned into a score, related to the kNN and LOF scores (section 9, beat: the finance analyst's nine servers).

---

## Why does one baseline fail, and who counts as a peer?

*Plain question: if one threshold on one pooled baseline fires for some entities all day and never for others, what should "normal" be measured against?*

A baseline is a location and a spread. A pooled baseline for heterogeneous entities has a location that fits nobody and a spread that is wide because the population is mixed, not because any one entity is erratic. That error runs in both directions at once, which is F8.

*Hand-computed illustration (not measured).* `ASSUMED:` 1,000 users touching distinct servers in a day: 989 workstation users with mean 2 and own standard deviation 0.5, and 11 administrators with mean 40 and own standard deviation 5. `ASSUMED:` rule: flag a value above the baseline's mean plus 3 standard deviations. Pooled over all 1,000: mean = 0.989 x 2 + 0.011 x 40 = 2.42; variance = (within) 0.989 x 0.5² + 0.011 x 5² = 0.247 + 0.275, plus (between) 0.011 x 0.989 x 38² = 15.709, total 16.23, so the pooled standard deviation is 4.03 and the pooled cutoff is 2.42 + 3 x 4.03 = 14.5. An administrator on an ordinary day (40) is above it: **manufactured**. A finance analyst touching 9 servers is below it (1.6 pooled standard deviations above the mean): **hidden**. Against her own group (cutoff 2 + 3 x 0.5 = 3.5) nine servers is 14 own standard deviations above the mean. The arithmetic of a peer-group baseline is M2's; this module adds how the group is chosen.

What counts as a peer? Two sources, and a third that is the sensible default:

| Group source | Peers are | Strength | Weakness |
|---|---|---|---|
| Organisation data (role, department, team, subnet, host role) | entities that are *supposed* to behave alike | stable, explainable, available on day one (no history needed, so it softens F5) | records go stale; a title can hide different work; says nothing about behaviour |
| Learned (cluster the behaviour profile) | entities that *did* behave alike | follows real behaviour, finds groups nobody wrote down | membership can move; a compromised entity can drift out of its group (F15, an M7 pointer) |
| Learned, with organisation fields as features | entities alike in behaviour *and* in declared role | uses both signals; section 5 shows how mixed features enter the distance | one more distance weight to decide |

A card-fraud study titled as an application of *peer group analysis* is [weston2008peer]; this module does not claim what that method does, because the paper's text could not be read in this pass (only its title and bibliographic record are used, see the Verification note).

> **Interview probe (Defend):** You are asked to alert on "distinct servers far above the baseline". Why is one baseline over all users wrong, and what two opposite errors does it produce? *Follow-up:* the directory says every administrator is in "IT"; why might "department" still be a poor peer definition?

> **Tradeoff (the ledger entry):** peer groups cost an extra model to build, validate and refit; accepted because a pooled baseline hides some entities and manufactures alerts for others, in the same run.

> **Alert budget:** a pooled baseline sends the administrators to the queue every day, a recurring `N` that costs `t` each and buys no signal; the group changes who is in `N`, and the size of the effect is not measured here.

---

## What is the point being clustered, and what are its features?

*Plain question: a detector scores an entity-day. When we cluster entities, what is one point?*

A scored row is one entity in one day (M3's convention). A peer group is a statement about entities, so the point is one **entity**, described by a **profile**: its behaviour summarised over a window longer than a day, plus its declared attributes. The feature families that summarise behaviour belong to M2, the leakage-free as-of mechanics of building them to M1 (pointers). This module only consumes the table.

Design rules, each a decision rather than a fact about any dataset:

1. **Cluster each entity type on its own.** Users, hosts and service accounts do not share columns (a host has no department, a service account has no working hours), and a distance that crosses types would compare unlike things. Entity type is a stratum, not a feature (own reasoning).
2. **One row per entity, over a profile window.** A row's behaviour columns summarise the window (for example the median of daily counts); the window length is M2's choice. One row per entity avoids the problem that, with one row per entity-day, a row's nearest neighbours are the same entity's other days (own reasoning).
3. **Mixed columns on purpose.** Numeric behaviour (log-counts, ratios), categorical attributes (role, operating system, subnet), and binary flags (uses remote access). Section 5 is about how these meet in one distance.
4. **The profile window must not contain the activity you are trying to detect.** A compromised entity inside the window moves its own profile and the group's (F4; M2's contaminated-window claim, pointer). Fit on a vetted window; how a window is vetted is M2 and M7's.
5. **Resolved identities only.** One person under two accounts is two rows with half a profile each (F1; M1, pointer).

| Entity type | Numeric behaviour (design, not LANL facts) | Categorical and binary attributes (design) |
|---|---|---|
| user | log median daily logons, distinct destination hosts, failed-logon ratio, off-hours share (`p_num` = 4) | role, department, uses remote access |
| host | log median inbound connections, distinct peers, distinct DNS names (`p_num` = 3) | host role, operating system, subnet |
| service account | log median runs per day, distinct targets, run-time regularity (`p_num` = 3) | owning team, interactive-logon allowed |

Scaling is a decision of its own: column units choose which rows look alike, so the scaler is part of the model and is fitted on the profile window.

> **Spine:** one profile row per user, per host, per service account. Which columns go in is the grouping decision; columns that describe volume only will group entities by size and nothing else (the F9 trap that M5 owns for embeddings, a pointer).

> **Tradeoff (the ledger entry):** clustering each entity type separately costs the chance to find a cross-type group (a host that behaves like a service account); accepted because the columns and the notion of "alike" differ by type.

> **Alert budget:** profiles are rebuilt on the refit cadence (section 8), not per scoring day, so they add no alerts of their own; they set the group a day's `W` windows are compared with.

---

## How do you measure distance when features are mixed?

*Plain question: two users differ in role (a label) and in logons (a number). How far apart are they, as one number?*

Euclidean distance subtracts values, so it cannot read "engineer" versus "finance". Three ways out, in the order they are usually reached for.

**1. Gower dissimilarity.** Score each feature separately on [0, 1], then average. A nominal or binary feature scores 0 if the two values are equal and 1 otherwise; any other feature scores the absolute difference divided by the feature's range, with the range taken over the data; the total is the weighted mean of the per-feature scores, and the whole dissimilarity stays in [0, 1] [struyfnddaisy]. The coefficient is Gower's [gower1971coefficient]; the definition above is read from a documented implementation of it (`ASSUMED:` to agree with Gower's), because Gower's text could not be read in this pass. Conventions added here (own design): ranges are computed once on the fit data and frozen; a new entity's per-feature score is clipped to 1, keeping the result in [0, 1]; a zero range (constant column, or an inter-quantile range of a sparse count) falls back to min-to-max, and a feature still at zero is dropped. Missing values are filled or dropped upstream.

*Hand-computed illustration (not measured).* The toy uses raw counts, not `log1p`, to keep the arithmetic short. Four invented users: A (40 logons, 3 hosts, role eng, remote yes), B (50, 4, eng, yes), C (45, 3, finance, no), D (400, 30, admin, yes). Ranges over the four: logons 400 - 40 = 360, hosts 30 - 3 = 27. Then d(A, B) = (10/360 + 1/27 + 0 + 0) / 4 = (0.028 + 0.037) / 4 = 0.016, and d(A, C) = (5/360 + 0 + 1 + 1) / 4 = 0.503, d(A, D) = (1 + 1 + 1 + 0) / 4 = 0.75. Now **remove D**: the ranges become 10 and 1, and d(A, B) = (10/10 + 1/1 + 0 + 0) / 4 = 0.5, d(A, C) = (5/10 + 0 + 1 + 1) / 4 = 0.625. The same pair A, B moves from 0.016 to 0.5 because another entity left. A range-normalised distance is a property of the whole table, not of the pair, and a single outlier compresses every other numeric difference. Two practical consequences, both own reasoning: in a pipeline, take `log1p` of counts first (which would change the numbers above), and use a robust range (an inter-quantile range, not min-to-max) if the table has outliers.

**2. k-prototypes (Huang).** Keep k-means' squared Euclidean distance on the numeric attributes, add a simple-matching mismatch count on the categorical ones, and weight the second term: `dissimilarity(X, Y) = sum_numeric (x_j - y_j)² + gamma × sum_categorical mismatch(x_j, y_j)`, where `gamma` "is used to avoid favouring either type of attribute" [huang1998kprototypes]. Cluster centres use means for numeric and modes for categorical attributes [huang1998kprototypes]. *Hand-computed illustration (not measured):* two numeric differences of 0.5 and 0.2 on standardised columns give 0.25 + 0.04 = 0.29; two categorical mismatches at `gamma = 0.5` add 2 x 0.5 = 1, total 1.29. The weight decides which kind of feature wins: Huang suggests the average standard deviation of the numeric attributes as guidance, with the caveat quoted in the literature section below [huang1998kprototypes].

**3. Encode and scale, then Euclid.** One-hot the categoricals, scale the numeric columns, use the usual algorithms. A one-hot mismatch flips two columns, adding 1 + 1 = 2 to the squared distance, a match adds 0, so each categorical feature acts like a fixed weight of 2, whatever its number of categories (own arithmetic; the 0/1 columns stay unscaled, since scaling them would change the weight). It keeps k-means available, at the price that the categorical weight is an accident of encoding, not a decision.

| | Gower | k-prototypes | one-hot + scale |
|---|---|---|---|
| Who sets numeric versus categorical balance | per-feature weights, default equal | `gamma` | the encoding (weight 2 per mismatch) |
| Output | a distance matrix | cluster labels and prototypes | cluster labels |
| Works with | algorithms that take a distance matrix (section 6) | its own k-means-style loop | any algorithm |

In scikit-learn 1.9.1, the list of valid `metric` values of `pairwise_distances` has no Gower entry [scikitlearn2026pairwise], and the `KMeans` signature has no `metric` argument and no categorical handling [scikitlearn2026kmeans]. A Gower matrix is therefore computed by the caller (a few lines) and passed as a precomputed distance: `pairwise_distances` accepts `metric="precomputed"` for a distance matrix [scikitlearn2026pairwise], as do `AgglomerativeClustering` and `HDBSCAN` (section 6).

```python
import numpy as np

def gower_matrix(num, cat, num_range):
    """num: (n_ent, p_num) floats; cat: (n_ent, p_cat) labels; num_range: (p_num,) ranges
    frozen at fit time. Equal weights, no missing values. Returns (n_ent, n_ent) in [0, 1]."""
    num_range = np.where(num_range > 0, num_range, 1.0)                 # zero-range guard
    score_num = np.abs(num[:, None, :] - num[None, :, :]) / num_range   # (n_ent, n_ent, p_num)
    score_cat = (cat[:, None, :] != cat[None, :, :]).astype(float)      # (n_ent, n_ent, p_cat)
    return np.concatenate([np.minimum(score_num, 1.0), score_cat], axis=2).mean(axis=2)
```

(Illustrative; run in plain NumPy on the four-user toy, it reproduces the matrix of section 10. It uses O(n_ent² x p) memory, so large tables need blocks; the range guard stands in for the fallback rule above.)

> **Interview probe (Derive):** Compute the Gower dissimilarity of users A and C in the table above, then say what happens to d(A, B) when entity D is removed. *Follow-up:* what does that tell you about freezing the range at fit time?

> **Interview probe (Defend):** A colleague encodes `role` as 0, 1, 2 (eng, finance, admin) and runs k-means on it with the numeric columns. What is wrong, and which of the three routes above would you use instead? *Follow-up:* under route 3, does the number of categories of a one-hot `department` change what one mismatch weighs, and why?

> **Spine:** the profile table of section 4 mixes log-logon counts with role and remote-access flags. The distance is where role and behaviour are weighed against each other, so it is the module's central modelling decision, more than the clustering algorithm.

> **Tradeoff (the ledger entry):** Gower costs an O(n²) matrix, a dependence on the whole table through its ranges, and a weighting decision that is easy to forget; accepted because it is the one route in which a category and a count are put on the same [0, 1] scale on purpose rather than by an encoding accident.

> **Alert budget:** the distance does not change `W`; it changes who is whose peer, so it moves alerts between entities at fixed `N`.

---

## Which clustering algorithm, and what changes when the points are entities?

*Plain question: the owner's notes teach k-means, hierarchical and density clustering. What do I have to decide differently when the points are entities and the features are mixed?*

The algorithms themselves are not re-taught: they live in the owner's notes (Unsupervised Learning overview, the k-means production notebook and go-live note on baseline window, cold start, drift and retrain, and the DBSCAN and OPTICS-HDBSCAN notes), linked under Sources. What this section adds is the four properties that matter for entities, read from the 1.9.1 pages:

| | `KMeans` | `AgglomerativeClustering` | `HDBSCAN` |
|---|---|---|---|
| Takes a precomputed distance matrix | no `metric` argument [scikitlearn2026kmeans] | yes, `metric="precomputed"`; `ward` linkage accepts only Euclidean [scikitlearn2026agglomerative] | yes, `metric="precomputed"` [scikitlearn2026hdbscan] |
| Places a **new** entity | `predict` returns the nearest centre; `transform` returns the distance to every centre [scikitlearn2026kmeans] | `fit` and `fit_predict` only [scikitlearn2026agglomerative] | `fit` and `fit_predict` only [scikitlearn2026hdbscan] |
| Says "no group" | no | no | label `-1` for noise; groupings smaller than `min_cluster_size` are left as noise [scikitlearn2026hdbscan] |
| How the number of groups is set | `n_clusters` | `n_clusters` or a `distance_threshold` | found from the data |

`DBSCAN` also has no `predict` [scikitlearn2026dbscan].

What changes for entities:

1. **The number of groups is set by a size policy, not only by a fit statistic.** Choose `K` so that the smallest group clears `n_min` of section 7 (if no `K` does, use a fall-back of section 7), or use an algorithm with a minimum size built in (`HDBSCAN`'s `min_cluster_size` is exactly that, and its leftover is the noise label).
2. **New entities arrive every day and cannot wait for a refit.** `KMeans.predict` places one. For the others there is no `predict`, so you need your own assignment rule, for example "join the group of the nearest labelled entity, or nearest medoid, under the same distance". That rule is own design (Unsupported) and is the cold-start door of F5, which this module only opens.
3. **A noise entity has no peers.** A `-1` label is not an alert but a missing comparison population (fall-backs: section 7).
4. **Group labels are arbitrary integers.** Group "3" this week need not be group "3" last week (section 8).

If the distance is Gower, the practical pairing is a precomputed matrix with `AgglomerativeClustering` (average or complete linkage; `ward` needs Euclidean) or `HDBSCAN`. If the distance is one-hot Euclid, `KMeans` is open to you and gives `predict` for free. k-prototypes lives in its own package, a pointer and not a scikit-learn feature; its placement of new entities is not examined here.

```python
from sklearn.cluster import AgglomerativeClustering, HDBSCAN

dist = gower_matrix(num, cat, num_range)                    # section 5
groups = AgglomerativeClustering(n_clusters=K, metric="precomputed", linkage="average").fit_predict(dist)
# or: groups = HDBSCAN(metric="precomputed", min_cluster_size=n_min).fit_predict(dist)   # -1 = no group
```

(Not executed: every argument is read from the 1.9.1 API pages; scikit-learn is not part of this stage.)

> **Interview probe (Implement):** The partition came from `AgglomerativeClustering` on a precomputed Gower matrix, and 40 new service accounts appeared this morning. How do you place each without refitting, given the estimator has no `predict`? *Follow-up:* the same morning `HDBSCAN` labels three of them `-1`; what should the pipeline do with that label?

> **Spine:** users are clustered on mixed profiles with a precomputed matrix, hosts with scaled numeric columns plus one-hot categoricals (route 3, weight 2 accepted) and plain `KMeans`, service accounts (near-identical rows) with a density method that can call a group too small. Choosing per entity type is the decision.

> **Tradeoff (the ledger entry):** an algorithm without `predict` costs a hand-written placement rule and a daily approximation; accepted when its distance (Gower) or its noise label serves the entity better than a model that can place new points but cannot read the features.

> **Alert budget:** the algorithm sets `K` and the group sizes `n_g`, hence the baseline noise of section 7; it adds no alerts of its own.

---

## How big must a peer group be?

*Plain question: a group of five has a mean and a spread, but how much do they move with the group's size, and what does that do to alert counts?*

The peer baseline of an entity is built from its `n_g - 1` peers (the entity itself left out), summarised by their mean `xbar` and standard deviation `s` (divisor `n_g - 2`). The entity's day value `x` is flagged when `x > xbar + 3 s` (the baseline's arithmetic is M2's; here we ask only how noisy it is). `ASSUMED:` `x` and the peers' day values are independent draws from one normal distribution with mean `mu` and spread `sigma` (one common `sigma`: day values, not windowed medians). With `mu` and `sigma` known, the flag rate would be the normal tail beyond `mu + 3 sigma`, 0.00135. But `xbar` and `s` are estimated from few peers, and `s` underestimates `sigma` on average, so the cutoff sits below `mu + 3 sigma` on average; use the exact distribution.

*Step 1: the exact flag rate.* `x - xbar` has variance `sigma² (1 + 1 / (n_g - 1)) = sigma² n_g / (n_g - 1)`, and for normal data it is independent of `s`. So `T = (x - xbar) / (s sqrt(n_g / (n_g - 1)))` follows a Student distribution with `n_g - 2` degrees of freedom, and `x > xbar + 3 s` is the event `T > 3 sqrt((n_g - 1) / n_g)`.

*Hand-computed illustration (not measured); the Student tails were evaluated in Python.*

| `n_g` | peers | degrees of freedom | flag when `T` exceeds | flag rate | times the nominal 0.00135 |
|---|---|---|---|---|---|
| 5 | 4 | 3 | 3 sqrt(4/5) = 2.683 | 0.0374 | about 28 |
| 50 | 49 | 48 | 3 sqrt(49/50) = 2.970 | 0.00232 | about 1.7 |
| 500 | 499 | 498 | 3 sqrt(499/500) = 2.997 | 0.00143 | about 1.06 |

Two lessons. A small group inflates the flag rate: few peers give a noisy `s`, and the tail of `T` is heavy. And every member of a group shares the same cutoff, so their alerts move together: the expected count is the sum of the rates, but its day-to-day variance is larger than for independent windows (own reasoning).

*Hand-computed illustration (not measured), alert budget.* `ASSUMED:` `W = 1,000` entity-windows a day, all in groups of one size, `t = 10` analyst minutes per alert. At the nominal rate `N = 1,000 x 0.00135 = 1.35` alerts a day, `C = 13.5` minutes. Groups of 5: `N = 1,000 x 0.0374 = 37.4`, `C` about 374 minutes. Groups of 50: `N = 2.32`, `C` about 23 minutes. Normal-theory arithmetic only.

**Choosing the minimum size `n_min`.** Two constraints; take the larger (the second applies only if a Mahalanobis distance is used inside groups):
- the flag rate: `ASSUMED:` tolerate a flag rate of at most twice the nominal, 0.0027. From the formula of step 1, `n_g = 38` gives 0.00271 and `n_g = 39` gives 0.00266, so the smallest `n_g` that meets it is 39;
- the detector inside the group: a Mahalanobis distance needs a covariance estimate; for the minimum covariance determinant the review recommends more than `5 p_num` members [hubert2017mcd]. For users `p_num` = 4 (section 4), so `n_g >= 21`; for hosts and service accounts `p_num` = 3, so `n_g >= 16`.

For users, `n_min = max(39, 21) = 39`.

**What happens to an entity in a group below `n_min`?** Four options, each with a cost:

```mermaid
flowchart TD
    A["entity assigned to group g"] --> B{"n_g >= n_min ?"}
    B -- yes --> C["peer baseline from group g"]
    B -- no --> D{"policy"}
    D --> E["merge g into the nearest group<br/>cost: F8 again, peers less alike"]
    D --> F["entity-type-wide baseline<br/>cost: pooled, manufactures alerts"]
    D --> G["own history only (M2)<br/>cost: no peer comparison"]
    D --> H["silence and review the group<br/>cost: a blind spot"]
```

Choose per entity type and write it down: each option errs in a different direction. A `HDBSCAN` noise entity (`-1`) is the same case with no group at all [scikitlearn2026hdbscan].

> **Interview probe (Derive):** Peer values are normal. Why does the flag rate of "peers' mean plus 3 sd" exceed the nominal tail, and which group sizes make it worst? *Follow-up:* every member of a group of five shares one cutoff; what does that do to the day-to-day variance of `N`?

> **Interview probe (Defend):** The build service is the only member left in its group. Name the four fall-backs and defend one for service accounts. *Follow-up:* what would make you choose silence instead?

> **Spine:** the build service of the opening scene is a group of one: no peers, so no spread to compare with. The decision this section changes is the minimum size and the fall-back per entity type.

> **Stack at a glance:** `HDBSCAN(min_cluster_size=...)` builds a minimum size into the clustering; with `KMeans` or `AgglomerativeClustering` you enforce it yourself, by merging or by choosing `n_clusters` after checking the smallest group [scikitlearn2026hdbscan; scikitlearn2026kmeans; scikitlearn2026agglomerative].

> **Tradeoff (the ledger entry):** a large `n_min` costs coarser groups (peers less alike, F8 from the other side); accepted because a small group's cutoff is noisy enough to multiply the flag rate by about 28 at five members in the illustration above.

> **Alert budget:** group size sets `N` and its variance: `N` about 37 at `n_g` = 5 against 2.3 at `n_g` = 50 (`ASSUMED:` inputs above), so `C = N x t` about 374 against 23 analyst-minutes a day.

---

## How stable is group membership over time?

*Plain question: I refit the groups next week. How do I know the groups are the same groups, and what should happen to an entity that changes group?*

Three separate questions hide here.

**Is the partition the same?** Compare two clusterings of the entities present in both with the adjusted Rand index (each `-1` entity gets its own singleton label; one shared label would make noise entities peers): it is 1.0 when the clusterings are identical up to a permutation of labels, close to 0.0 for random labellings, and symmetric [scikitlearn2026ari]. *Hand-computed illustration (not measured).* Six entities, last week `[0,0,0,1,1,1]`, this week `[0,0,1,1,1,1]` (one entity moved). Pairs in the same group: 6 last week, 7 this week, 4 in both. With pair counts `a` = 6, `b` = 7, shared `c` = 4 and 15 entity pairs, `ARI = (c - a b / 15) / ((a + b) / 2 - a b / 15)` = (4 - 2.8) / (6.5 - 2.8) = 0.32. The same partition with the two labels swapped gives 1.0: ARI ignores the arbitrary integers. (The pair-count form is the Hubert and Arabie definition the docs cite; the arithmetic here is own.)

**Is each group stable?** An overall index hides the fact that "in the same clustering, some clusters may be very stable and others may be extremely unstable" [hennig2007stability]. Hennig's cluster-wise measure resamples the data, reclusters, takes for each original cluster the most similar cluster in the new clustering by Jaccard coefficient, and the stability of that cluster is the mean of these best-match values over resamples; a single resample whose best similarity is 0.5 or less counts as a dissolution of the cluster [hennig2007stability]. *Hand-computed illustration (not measured):* an original group of 3 entities `{a, b, c}` whose best match after resampling is `{a, b}` has Jaccard 2 / 3, about 0.67, above 0.5, so not a dissolution. Stability differs by group, so measure it per group and per entity type.

**Stable is not the same as right:** see the stability disagreement below [hennig2007stability].

What follows for operations (own design, listed in Unsupported):
- **Map labels before comparing.** An alert baseline is stored under a group id; after a refit, match each new group to the old group with the largest overlap (a split or merge makes the match many-to-one: log it), and re-key the baseline, or alerts jump for a reason unrelated to behaviour.
- **Refit rarely, place entities as they get a profile.** A new entity has no profile until it has a window of history (F5, M2's subject); the refit cadence trades staleness against churn; the retrain rule is M7's.
- **Treat a group change as a signal and a risk.** An entity that moves groups changes its own baseline overnight; require a move to persist for a stated number of refits before re-keying (hysteresis; the lag is that many refit periods), and log it. A user whose behaviour has moved into another group may have changed role, or may be compromised; adaptive drift of one's own group is F15 (M7).

> **Interview probe (Implement):** Describe how you would measure the stability of a peer-group scheme across two weekly refits, and what you would do about arbitrary group ids. *Follow-up:* the overall adjusted Rand index is high but one group dissolves; which measure shows that, and how is it computed?

> **Interview probe (Defend):** A manager asks you to re-cluster nightly "to keep up". Argue against it with the alert-budget consequences. *Follow-up:* what would make nightly placement (not refit) reasonable?

> **Stack at a glance:** `adjusted_rand_score(labels_true, labels_pred)` compares two label vectors [scikitlearn2026ari]; the Jaccard bootstrap of cluster stability is a method from the paper, not a scikit-learn function that this stage located.

> **Tradeoff (the ledger entry):** frequent refits cost baseline churn (alerts that come from the grouping, not from behaviour) and rare refits cost staleness; accepted at a slow cadence because churn lands in the alert queue directly while staleness is visible in drift monitors (M7); placement can still move an entity overnight, which the hysteresis bullet guards.

> **Alert budget:** a refit that remaps many entities changes many baselines at once, a one-day jump in `N` that is a grouping artefact; size of the effect not measured.

---

## Is distance to the group a score?

*Plain question: once an entity has a group, can its distance from the group's centre be the anomaly score, and how does that relate to kNN and LOF scores?*

Yes, with two cautions. For `KMeans`, `transform` returns the distance of a profile to every centre, and `predict` the nearest one [scikitlearn2026kmeans]; for a precomputed distance, use the medoid (the member with least total distance to the rest, own definition) or the distance to the group's `j`-th nearest member. Then:

1. **Normalise by the group's own spread.** *Hand-computed illustration (not measured).* `ASSUMED:` two groups, the typical (median) member distance to the centre is 1.0 in group X and 3.0 in group Y. An entity at distance 4 in X is 4 / 1.0 = 4 times its group's typical distance; an entity at distance 4 in Y is 4 / 3, about 1.3. The raw distance is the same and the meaning differs by a factor of three. The ratio is undefined when the median is 0 (near-identical members), so such groups need a floor on the denominator, a decision not derived here.
2. **Check what the distance assumes.** Distance to a single centre assumes a round, single-mode group. Within a group, a Mahalanobis distance accounts for correlated features, but needs enough members (section 7, more than `5 p_num` for the robust estimator [hubert2017mcd]).

*Relation to kNN and LOF.* Ranking by distance to the `j`-th nearest neighbour is the kNN score [ramaswamy2000outliers]; "distance to the nearest centre" is its one-prototype version, taken inside a group instead of over the whole table. LOF's idea is to compare a row's density with its neighbours' [breunig2000lof]; dividing by the group's typical distance does the same comparison at the level of a group (own analogy, listed in Unsupported). So a peer-group score is a local version of those scores, with the neighbourhood set by an explicit group rather than by `j` neighbours. Section 7's flag rates do not transfer to this non-negative ratio, only the point that a spread estimated from few members is noisy; the threshold comes from the budget `k`, not from `z0 = 3`.

The same caution applies to any anomaly score: it ranks unusualness *among peers*, not malice (F7) [sommer2010closedworld]; a group whose members are mostly compromised, or an attack that shifts the centre, is still F4 and F15.

> **Interview probe (Defend):** You rank all users by distance to their group's centre and take the top `k`. Why is that list dominated by one group, and what is the fix? *Follow-up:* how does the fixed score differ from running Local Outlier Factor on the whole table?

> **Spine:** the finance analyst of the opening scene, once placed with her finance peers, is far from their centre in units of their spread, and unremarkable in units of the pooled one.

> **Tradeoff (the ledger entry):** per-group normalisation costs one more estimate per group (a spread that is noisy when the group is small, section 7); accepted because without it a diffuse group dominates every top-`k` list.

> **Alert budget:** `N` = the number of entities whose group-normalised score clears the threshold; the threshold is set so that the list fits `k = floor(B / t)`.

---

## Worked example: users, by hand

One small design on the spine, not a pipeline. The four invented users of section 5 (A, B, C, D) stand for a profile table whose columns are median daily logons (raw counts, as in section 5's toy), distinct destination hosts, role and remote access. The Gower matrix from section 5 (all four entities) is:

| | A | B | C | D |
|---|---|---|---|---|
| A | 0 | 0.016 | 0.503 | 0.75 |
| B | | 0 | 0.513 | 0.734 |
| C | | | 0 | 0.997 |

(d(B, C) = (5/360 + 1/27 + 1 + 1) / 4 = 0.513; d(B, D) = (350/360 + 26/27 + 1 + 0) / 4 = 0.734; d(C, D) = (355/360 + 27/27 + 1 + 1) / 4 = 0.997; recomputed in Python.) Average linkage on this matrix merges A and B first (0.016), then C joins them at (0.503 + 0.513) / 2 = 0.508, and D joins last at (0.75 + 0.734 + 0.997) / 3 = 0.827 (the mean of the three distances from D). Cut into two groups, the result is {A, B, C} and {D}; cut into three, {A, B}, {C}, {D}. `ASSUMED:` `n_min = 2` (a toy value; section 7's real `n_min` is far larger). Under the three-group cut C and D each have one member and no peers, and meet section 7's fall-back; under the two-group cut only D does. The cut, not the distance, decides whether C has a peer.

**Decision record: use role as a grouping feature, not as the group.**
- *Context.* The directory `role` is stale for some users.
- *Decision.* Put `role` into the Gower distance with the weight of any other column, with a minimum group size from section 7.
- *Consequence.* Two users with the same title but different behaviour can separate, and a user with a wrong title is grouped by behaviour; the cost is that the groups are no longer explainable as "a department".
- *We would switch to role-as-group if* the directory is audited and trusted, and groups from behaviour prove unstable by the measures of section 8.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** Design the **peer-group scheme** for the three entity types of the spine. All sizes are invented framing: users 8,000, hosts 1,200, service accounts 300. For each entity type, write one page covering:

1. **Grouping features:** numeric and categorical columns, transforms, and the distance (Gower, k-prototypes or encode-and-scale), with the range or `gamma` rule.
2. **Algorithm:** which one and why, including how a new entity is placed and what `-1` or "no group" means.
3. **Minimum group size `n_min`:** the number, from the two constraints of section 7: the flag-rate constraint with your own `ASSUMED:` tolerance (using the formula of step 1), and, if you run a Mahalanobis distance, more than `5 p_num` members with that type's `p_num` from section 4. Show the arithmetic.
4. **What happens to an entity in a too-small group:** which fall-back, its cost, and the one condition that would make you switch.
5. **Re-clustering cadence:** how often you refit, how often you place new entities, the id-mapping rule, and the measure (ARI, per-group Jaccard) with its threshold.

Then state, by hand, the daily alert count you expect for one entity type with every group at your `n_min`, as `W x` the flag rate at that `n_g`, with `W`, `t` and the staffing assumptions marked `ASSUMED:`.

**Why this exercise matters.** It forces the three decisions that sank the opening scene's queue: who the peers are, how few is too few, and how often the answer may change. The clustering algorithm answers none of them.

---

## Where the literature disagrees

- **How to set the numeric-versus-categorical weight.**
  - *This module said:* the k-prototypes weight is a modelling decision (section 5).
  - *The source says:* "We have suggested that the average standard deviation of numeric attributes may be used as a guidance in specifying γ. However, it is too early to consider this as a general rule" [huang1998kprototypes].
  - *Change:* the module states the average-standard-deviation guidance and the author's own caveat, and does not offer a rule of its own.
- **Stability as evidence that groups are right.**
  - *This module said:* group stability is necessary and not sufficient (section 8).
  - *The source says:* "it is also shown that clusters are sometimes only stable because of the inflexibility of certain clustering methods" [hennig2007stability]. The text read is the preprint submitted in 2006, not the 2007 journal version.
  - *Change:* none needed beyond quoting; stability is reported per group and never presented as validation.
- **Gower and Weston: not read.** Gower's 1971 text and the peer-group-analysis paper's text could not be read (paywall and access limits); the Gower definition rests on an implementation's documentation and the peer-group paper is cited by title only. No disagreement could be checked.

---

## Sources

### Primary papers

- [A General Coefficient of Similarity and Some of Its Properties](https://doi.org/10.2307/2528823) — J. C. Gower. *Biometrics, 1971.*
  `gower1971coefficient` · accessed: 2026-12-14 · owns: the general coefficient of similarity for mixed variable types (bibliographic record only; the text was not readable, the per-feature definition above is read from `struyfnddaisy`)
- [Extensions to the k-Means Algorithm for Clustering Large Data Sets with Categorical Values](https://doi.org/10.1023/A:1009769707641) — Zhexue Huang. *Data Mining and Knowledge Discovery, 1998.*
  `huang1998kprototypes` · accessed: 2026-12-14 · owns: k-modes and k-prototypes, the combined dissimilarity with weight gamma, means for numeric and modes for categorical attributes, the guidance on gamma (read from an open copy of the journal version)
- [Plastic card fraud detection using peer group analysis](https://doi.org/10.1007/s11634-008-0021-8) — David J. Weston, David J. Hand, Niall M. Adams, Christopher Whitrow, Piotr Juszczak. *Advances in Data Analysis and Classification, 2008.*
  `weston2008peer` · accessed: 2026-12-14 · owns: peer group analysis applied to plastic-card fraud (title and Crossref record only; the text was not readable in this pass)
- [Cluster-wise assessment of cluster stability](https://doi.org/10.1016/j.csda.2006.11.025) — Christian Hennig. *Computational Statistics & Data Analysis, 2007.*
  `hennig2007stability` · accessed: 2026-12-14 · owns: the Jaccard bootstrap measure of stability for each cluster, the dissolution value 0.5, the caution that stability can come from method inflexibility (text read: the author's 2006 preprint at University College London)

### Datasets

none; dataset facts are owned by M1 (not yet written)

### Docs

All scikit-learn pages are **1.9.1** documentation (the pinned version), fetched from the versioned path `/1.9/`; each page's title reads "scikit-learn 1.9.1 documentation".

- [KMeans](https://scikit-learn.org/1.9/modules/generated/sklearn.cluster.KMeans.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026kmeans` · accessed: 2026-12-14 · owns: the signature (no `metric` argument), `predict`, `transform` (distance to every centre), `cluster_centers_`
- [AgglomerativeClustering](https://scikit-learn.org/1.9/modules/generated/sklearn.cluster.AgglomerativeClustering.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026agglomerative` · accessed: 2026-12-14 · owns: `metric="precomputed"`, linkage options, `ward` only with Euclidean, `fit` and `fit_predict` and no `predict`
- [HDBSCAN](https://scikit-learn.org/1.9/modules/generated/sklearn.cluster.HDBSCAN.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026hdbscan` · accessed: 2026-12-14 · owns: `metric="precomputed"`, `min_cluster_size` and noise, label `-1`, `fit` and `fit_predict` only
- [pairwise_distances](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.pairwise_distances.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026pairwise` · accessed: 2026-12-14 · owns: the list of valid metrics (no Gower entry), `metric="precomputed"`
- [adjusted_rand_score](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.adjusted_rand_score.html) — The scikit-learn developers. *scikit-learn 1.9.1 documentation, API reference, 2026.*
  `scikitlearn2026ari` · accessed: 2026-12-14 · owns: the adjusted Rand index, its range, its invariance to label permutation, its chance adjustment
- [daisy: Dissimilarity Matrix Calculation](https://search.r-project.org/CRAN/refmans/cluster/html/daisy.html) — Anja Struyf, Mia Hubert, Peter Rousseeuw (original version); Martin Maechler (improved NA handling, `metric = "gower"`, weights). *R package cluster, reference manual (page shows no year).*
  `struyfnddaisy` · accessed: 2026-12-14 · owns: the Gower dissimilarity as implemented in R: nominal 0 or 1, other variables absolute difference over range, weighted mean, range [0, 1]. Not a course stack piece (R); read only because Gower's text was unreadable

### Owned elsewhere

- `scikitlearn2026dbscan` -> owned by M3 (DBSCAN has no `predict`)
- `hubert2017mcd` -> owned by M3 (the `n > 5p` recommendation for the minimum covariance determinant)
- `ramaswamy2000outliers` -> owned by M3 (kNN distance to the k-th neighbour as an outlier score)
- `breunig2000lof` -> owned by M3 (LOF: a row's density against its neighbours')
- `sommer2010closedworld` -> owned by M3 (anomaly detectors report what has not been seen, benign or not)

The owner's own notes this module links to (in-repo sources from another repository; linked, not re-taught; not fetched in this run): [Unsupervised Learning overview](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/README.md); [`kmeans_in_production.ipynb`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/kmeans_in_production.ipynb); [`first_go_live_scenarios.md`](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/01-kmeans/first_go_live_scenarios.md); [DBSCAN](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/03-dbscan/README.md); [OPTICS and HDBSCAN](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Unsupervised%20Learning/lab/04-optics-hdbscan/README.md).

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes.**
- `ASSUMED:` section 3: 989 workstation users (mean 2 distinct servers a day, own standard deviation 0.5) and 11 administrators (mean 40, standard deviation 5), and the rule "flag above mean plus 3 standard deviations".
- `ASSUMED:` section 7: normal day values with one common `sigma`, `z0 = 3`, group sizes 5, 50, 500, `W = 1,000` entity-windows a day, `t = 10` analyst minutes, a flag-rate tolerance of twice the nominal (giving `n_min` = 39 for users); section 9: typical member distances 1.0 and 3.0; section 10: toy `n_min = 2`.
- The opening scene's numbers (about a thousand accounts, eleven administrators, nine servers, no more than two) and the exercise's sizes (8,000, 1,200, 300) are invented framing; the section 6 probe's 40 new service accounts and three `-1` labels are invented; the section 4 column lists are table-design premises, not LANL facts; the invented users of section 5 are a toy.

**Own reasoning stated without a located source.**
- Section 7: the Student-distribution form of the flag rate (textbook normal theory, not cited: independence of `xbar` and `s`, `x - xbar` over `s` as a Student variable), the tail values, "all members share one cutoff, so alerts move together", the minimum-size rule as the larger of two constraints, and the four fall-backs.
- Section 5: the sensitivity of the Gower range to one entity, the frozen-range, clipping and zero-range conventions, the `log1p` and robust-range advice, the weight of 2 per one-hot mismatch.
- Section 4: entity type as a stratum, the five design rules.
- Section 6: the placement rule for estimators without `predict` (nearest labelled entity or medoid).
- Section 8: label mapping by maximum overlap, singleton labels for `-1` in ARI, hysteresis, refit-rarely-place-on-profile; ARI arithmetic (the pair-count formula is Hubert and Arabie's, cited through the docs entry only for what the docs state).
- Section 9: the medoid as a centre, normalisation by the group's median distance (and the floor for a zero median), and the analogy to LOF.
- Section 3: organisation data softening F5; the title of `weston2008peer` is the only thing cited for peer group analysis.

**scikit-learn behaviour not confirmed in the 1.9.1 pages fetched.** Whether `KMeans` or any listed estimator documents categorical handling (none found); a scikit-learn function for the Jaccard bootstrap stability (none located); the scikit-learn calls were not executed.

---

**Verification note:** status written, not verified. Draft, simplification rules and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: scikit-learn 1.9.1 (versioned path `/1.9/`): KMeans, AgglomerativeClustering, HDBSCAN, pairwise_distances, adjusted_rand_score, and the 2.3 Clustering user guide (fetched, not cited). Sources fetched this pass: 4 papers (`gower1971coefficient`, `huang1998kprototypes`, `weston2008peer`, `hennig2007stability`) and one R documentation page (`struyfnddaisy`), plus 5 scikit-learn pages; of the papers, `huang1998kprototypes` and `hennig2007stability` were read in text (open copies; Hennig's is the 2006 preprint), `gower1971coefficient` and `weston2008peer` were read as bibliographic records only (Crossref and library records; JSTOR and Springer text not readable), plus `struyfnddaisy`. Not fetched / deferred: the Bolton and Hand fraud-detection papers (the 2002 review's text and the 2001 "unsupervised profiling" conference paper were not readable, so no claim is attributed to them), Hubert and Arabie 1985 (cited only through the scikit-learn page), Ben-Hur, Elisseeff and Guyon 2002 (abstract not readable). Step 8: one memory-less verifier round run on the survey text (findings: 15 unstated assumptions, 8 skipped steps, 15 inconsistencies, 9 ambiguities; 44 fixed, 2 stated as assumptions, 1 not actionable); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Arithmetic, `gower_matrix` and the section 7 Student tails were recomputed in plain Python in that round; the scikit-learn calls were not run. Residual risks: section 7 tails rest on SciPy, not a cited table; the Gower definition is assumed equal to Gower's; quotes and API claims were not re-checked; `n_min` = 39 rests on an assumed tolerance; the section 9 score has no flag-rate analysis.

**Next module:** [M5 · Representations: embeddings and retrieval](../05-representations-embeddings-retrieval/README.md): can behaviour be put in a vector so that "similar" is searchable?
