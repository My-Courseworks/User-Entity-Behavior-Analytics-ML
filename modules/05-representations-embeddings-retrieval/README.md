# M5 · Representations: embeddings and retrieval

> **Module question:** Can behaviour be put in a vector so that "similar" is searchable?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** PyTorch (the model; docs show 2.15) and Qdrant (index and serving; docs show no version number, newest "Available as of" note is v1.20.0). See [Docs](#docs) and the Verification note.
> **Domain spine:** per-entity action sequences from LANL `[real]`: authentication, process, flow and DNS events. This module describes a table and vector design only and makes no claim about LANL's contents (dataset facts are M1's). The CERT insider-threat family `[simulated]` is not used. Numbers are of three kinds: cited from a fetched source, a labelled `Hand-computed illustration (not measured)` with the arithmetic shown, or `ASSUMED:` and listed in the Unsupported bucket; the opening scene's invented numbers are listed there too.

## Contents

Section numbers cited in the text are the numbers in this list.

1. [Opening scene: the neighbours who were only busy](#opening-scene-the-neighbours-who-were-only-busy)
2. [The thought chain](#the-thought-chain)
3. [How do we turn one entity's events into a vector?](#how-do-we-turn-one-entitys-events-into-a-vector)
4. [What does an autoencoder's reconstruction error score?](#what-does-an-autoencoders-reconstruction-error-score)
5. [Does the vector encode behaviour, or only volume and identity?](#does-the-vector-encode-behaviour-or-only-volume-and-identity)
6. [Why cosine, and what does it throw away?](#why-cosine-and-what-does-it-throw-away)
7. [Why approximate search, and what does recall mean?](#why-approximate-search-and-what-does-recall-mean)
8. [How do we serve filtered, continuously updated retrieval?](#how-do-we-serve-filtered-continuously-updated-retrieval)
9. [What happens to the index when the model is retrained?](#what-happens-to-the-index-when-the-model-is-retrained)
10. [Finding similar entities: what does an investigation cost?](#finding-similar-entities-what-does-an-investigation-cost)
11. [Worked example: users like a flagged user, and one decision record](#worked-example-users-like-a-flagged-user-and-one-decision-record)
12. [Design exercise](#design-exercise)
13. [Where the literature disagrees](#where-the-literature-disagrees)
14. [Sources](#sources)

> **Terms** (pointers to other modules carry no claim). **F7, score read as verdict:** an anomaly score is treated as a statement that activity is malicious. **F9, representation shortcut:** an embedding encodes volume or an identifier instead of behaviour, or its space goes stale after retraining. **Entity-window:** one entity (user, host, service account) over one window, one row. **Fit window:** the training rows that define "normal"; attack activity inside it is learned as normal. **M2** feature families (counts, proportions, distinct counts); **M3** detectors (its PCA error: project a row onto the leading components, map back, take the squared length of what is lost); **M4** peer groups; **M7** evaluation, drift, budget model. **Tradeoff entry:** "decision costs X; accepted because Y". **Alert budget:** analyst cost per day. **Decision record:** context, options, arithmetic, decision, switch rule, cost accepted.
>
> **Notation, defined once.** `x`: one entity-window's input row of `p` numbers (input columns). `z`: its vector, the embedding. **`r`: the embedding dimension, the one name for the vector length everywhere** (bottleneck width, token-vector length in Route A, Qdrant `size`, the memory and cost arithmetic); a bottleneck needs `p > r`. `err(x)`: reconstruction error, the squared length of `x` minus its reconstruction. `n`: points in the index. `L`: results returned per query (the `K` or `k` of the cited papers). `m`: links per HNSW element (the paper's `M`, renamed because M1 to M7 name modules; assumed to equal Qdrant's `m`). `N`, `t`: alerts per day and minutes per alert (section 4 only). `N_inv`: investigations per day, each one query returning `L` results; `t_inv`: minutes per investigation (section 10); `C = N_inv x t_inv`: analyst minutes per day.

---

## Opening scene: the neighbours who were only busy

*An illustrative scene: every number in it is invented.*

An analyst had one flagged account, a user who authenticated to a rare mix of servers late at night. She asked the new retrieval box, built on a bottleneck trained on raw daily counts, for the ten nearest neighbours of that window. The list looked plausible: ten accounts, each with almost exactly her daily event count. It took her twenty minutes to see why that was not a compliment: most of the ten did something else entirely, such as nothing but VPN logons. The vector had learned "how much", and "how much" was what the nearest neighbours shared.

Two months later the data team retrained the model and pushed new vectors for the entities that changed that week. Nobody rebuilt the old ones. The next query compared a vector from the new model with vectors from the old and returned ten neighbours that had nothing to do with it, with scores that looked normal. An index never raises an error for a meaningless comparison between vectors of the same length.

The postmortem said "the embedding was bad". It was not: the vectors did what they were trained to do. The team had read closeness as similarity of behaviour, without asking what the space was made of or which model made it.

> **Failure mode (the module in one line):** treating closeness in an embedding space as similarity of behaviour (F9), not "the embedding was bad".

---

## The thought chain

**Root thought.** M3 scored one row at a time against a baseline and left two things open: PCA's flat sheet cannot describe normal behaviour that lies on a curve (if it does; section 4's toy only shows the possibility), and a score does not let an analyst ask "who else looks like this one?". Both need a learned vector per entity and a fast way to search among them.

**The tree.**
- We need a vector per entity-window: from event tokens (skip-gram idea) or from a bottleneck (**how to make a vector**, section 3).
- A bottleneck trained to reproduce its input also gives a score: the **autoencoder's reconstruction error**, the nonlinear cousin of M3's PCA error (section 4, beat: a curve of normal behaviour).
- A vector can encode how much an entity does, or who it is, instead of what it does: we need **checks for the shortcut** (section 5, F9, beat: neighbours who share only an event count).
- "Similar" needs a number: **cosine**, what it discards, and when to doubt it (section 6).
- Comparing one query with every vector costs `n x r` per query, so we meet **approximate search, HNSW and recall** (section 7).
- Queries carry conditions (this organisation, users only, last 30 days) and data keeps arriving: a **filtered, persistent, upsertable index**, Qdrant (section 8).
- A retrained model makes every stored vector incomparable with new ones: the **stale space** (section 9, F9 second half).
- Finally, retrieval is pulled by an analyst, so its cost is **minutes per investigation**, not alerts per day (section 10).

---

## How do we turn one entity's events into a vector?

*Plain question: an entity did a few hundred things today; what fixed-length list of numbers says what kind of day it was?*

There are two routes, and the module uses both. Both drop the order of events.

**Route A: learn a vector per token, then pool.** The skip-gram model learns a vector for each word by predicting the words around it [mikolov2013word2vec]. Item2vec carries the idea to items: a sequence of words becomes a set or basket of items, order is discarded, every pair of items in the same set is a positive example, and items are compared by cosine [barkan2016item2vec]. For our events, a **token** is an action class (for example a logon type paired with a coarse destination type) and a **document** is one entity-window's list of tokens, trained as a set as item2vec does. Token vectors have length `r`. Pooling them into an entity vector is this course's own step: item2vec gives item vectors, not user vectors (Unsupported). A **mean** of token vectors is unchanged when every count is scaled; a **sum** scales with the counts. In PyTorch the token table is `nn.Embedding`, "a simple lookup table" [pytorchndembedding].

*Hand-computed illustration (not measured).* Tokens are `logon`, `share`, `dns`. A window `logon, logon, share, logon` has counts (3, 1, 0) and proportions (0.75, 0.25, 0). Token vectors with `r = 2` could be `logon = (1, 0)`, `share = (0, 1)`, `dns = (-1, 0)`; the mean of the four is `((1+1+0+1)/4, (0+0+1+0)/4) = (0.75, 0.25)`. This equals the proportions only because `logon` and `share` are basis vectors and `dns` does not occur; learned vectors are not like that.

**Route B: a bottleneck.** Train a network to squeeze a row `x` of `p` numbers (counts, proportions, distinct counts) to `r < p` numbers and rebuild it; the `r` numbers are the vector (section 4).

Order matters in some behaviour. DeepLog models a system log as a natural-language sequence with an LSTM, flags log patterns that deviate from normal execution, and shows an online update of the model [du2017deeplog]. Sequence models are a pointer here: everything below applies to whatever produces `z`.

> **Interview probe (Implement):** Turn one user's day of authentication events into a vector two ways, pooled token vectors and a bottleneck on a row of proportions. What does each lose? *Follow-up:* the same user on a quiet and a busy day: should the two vectors be near each other, and which of your ways gives that?

> **Spine:** one row per entity-window is M3's unit; `z` is that unit in a learned space. The decision this changes is the token vocabulary: coarse action classes, not raw host names.

> **Stack at a glance:** `nn.Embedding(num_embeddings, embedding_dim, ...)` is a lookup table of learnable weights; here `embedding_dim = r` [pytorchndembedding].

> **Tradeoff (the ledger entry):** pooling token vectors costs word order and rare-token weighting; accepted because it gives one vector per entity-window from a small model with no external provider.

> **Alert budget:** none: building vectors raises no alerts (retrieval cost: section 10).

---

## What does an autoencoder's reconstruction error score?

*Plain question: if a network must squeeze normal rows through a narrow bottleneck and rebuild them, which rows does it rebuild badly?*

An **autoencoder** is an encoder `f` (from `p` numbers to `r`) and a decoder `g` (from `r` back to `p`), trained so that `g(f(x))` is close to `x` on normal rows. The score is the squared residual, as in M3's PCA: `err(x) = || x - g(f(x)) ||^2`, summed over columns [scikitlearn2026pca]. The vector `z = f(x)` is the embedding. Sakurada and Yairi propose autoencoders with nonlinear dimensionality reduction for anomaly detection, compared with linear PCA and kernel PCA, and report that autoencoders detect subtle anomalies that linear PCA fails (abstract only) [sakurada2014autoencoders].

**Why nonlinear.** M3's PCA error measures distance from a flat sheet. If normal behaviour lies on a curve, a flat sheet misses it.

*Hand-computed illustration (not measured).* The curve was chosen so that the autoencoder wins: it shows a possibility, not evidence about entity data. Rows are `(u, v)`; three normal rows lie on `v = u^2`: `(-1, 1)`, `(0, 0)`, `(1, 1)`, with mean `(0, 2/3)`. Variances use `1/n` (scikit-learn uses `1/(n-1)`, giving 1 and 1/3 but the same directions and errors): `2/3` along `u`, `2/9` along `v`, zero covariance, so the first principal direction is the `u` axis. We compare a one-component PCA with a bottleneck of `r = 1`. The PCA residual is the `v` deviation from `2/3`: the three normal squared errors are `(1/3)^2 = 1/9`, `(2/3)^2 = 4/9`, `(1/3)^2 = 1/9`. The off-curve row `(0, 1)` has PCA error `(1 - 2/3)^2 = 1/9`: it **ties** the normal rows `(-1, 1)` and `(1, 1)` at `1/9`, and the normal row `(0, 0)` at `4/9` scores four times higher, so PCA cannot separate the off-curve row from normal and calls `(0, 0)` the most anomalous. An idealised autoencoder with `f(x) = u` and `g(s) = (s, s^2)`, assumed perfectly fitted, rebuilds all three normal rows exactly (`err = 0`) and gives `(0, 1)` the error `|| (0, 1) - (0, 0) ||^2 = 1`.

The idealised fit is a premise, not a training result: a real network leaves small errors on normal rows and can fit anything if the bottleneck is wide. The width `r` plays the role of the number of PCA components, and there is no label to choose it by.

**The PyTorch shape.** Every call below is read from the PyTorch 2.15 docs; no output is shown.

```python
import torch
import torch.nn as nn

p, r = 12, 3                                   # ASSUMED sizes: input columns p > vector length r
encoder = nn.Sequential(nn.Linear(p, 8), nn.ReLU(), nn.Linear(8, r))
decoder = nn.Sequential(nn.Linear(r, 8), nn.ReLU(), nn.Linear(8, p))
autoencoder = nn.Sequential(encoder, decoder)

loss_fn = nn.MSELoss()                         # mean over elements: err(x)/p, averaged over the batch
opt = torch.optim.Adam(autoencoder.parameters(), lr=0.001)   # lr: the Adam docs' default
for x in fit_batches:                          # float tensors (batch, p), fit window only
    opt.zero_grad()
    loss_fn(autoencoder(x), x).backward()
    opt.step()

with torch.no_grad():                          # rows: float tensor (windows, p), all to score and index
    err = torch.sum(nn.MSELoss(reduction="none")(autoencoder(rows), rows), dim=1)   # err(x) per row
    z = encoder(rows)                                                                # vectors to index
```

**What it inherits from M3.** The fit window defines normal: attack activity in it is rebuilt well. The score is a rank, not a verdict: a rarely seen row is poorly rebuilt whether or not it is malicious, and detection results can differ in meaning from what an operator needs [sommer2010closedworld] (F7). Thresholds are M3's; this module adds none.

> **Interview probe (Defend):** Why would you train an autoencoder instead of using PCA reconstruction error, and what in this section's toy example makes the autoencoder win? *Follow-up:* your autoencoder has a bottleneck as wide as its input; what does its error tell you?

> **Spine:** rows are M3's entity-day tables. The decision this changes is whether a nonlinear model is worth its extra moving parts (training, a seed, a stale-model risk) over M3's PCA on the same table.

> **Stack at a glance:** `nn.Sequential` chains modules in order; `nn.Linear(in_features, out_features, bias=True)` is a learned affine map; `nn.ReLU` is `max(0, x)`; `nn.MSELoss(reduction='mean')` or `'none'`; `torch.optim.Adam(params, lr=0.001, ...)` with `zero_grad()` and `step()`; `torch.no_grad()` disables gradient tracking for inference [pytorchndsequential; pytorchndlinear; pytorchndrelu; pytorchndmseloss; pytorchndadam; pytorchndnograd; pytorchndsum].

> **Tradeoff (the ledger entry):** an autoencoder costs a training loop, a seed and a score not readable in analyst units; accepted only where M3's PCA error mis-ranks curved normal behaviour (own reasoning).

> **Alert budget:** if thresholded like any detector, `N` alerts a day cost `N x t` analyst minutes; this module states no value for `N` or `t`.

---

## Does the vector encode behaviour, or only volume and identity?

*Plain question: two users do the same things, one ten times as often; should their vectors be near each other, and what makes them far?*

In text, word vectors have been shown to encode frequency: frequent and rare words lie in different subregions of the embedding space, and "the embedding of a rare word and a popular word can be far from each other even if they are semantically similar" [gong2018frage]. By analogy (the module's own expectation, not shown for entities) a vector learned from raw counts may encode how much an entity does.

*Hand-computed illustration (not measured).* Three count vectors over (logon, share, dns): `a = (10, 20, 0)`, `b = (100, 200, 0)` (same mix as `a`, ten times the volume), `c = (10, 0, 20)` (a different mix, same volume as `a`). Euclidean distance `a` to `b` is `sqrt(90^2 + 180^2) = 201.2`; `a` to `c` is `sqrt(0 + 20^2 + 20^2) = 28.3`. By Euclidean distance `a` is far nearer to `c` (a different behaviour) than to `b` (the same behaviour). Cosine of `a` and `b` is `(1000 + 4000) / (sqrt(500) x sqrt(50,000)) = 1`; of `a` and `c`, `100 / 500 = 0.2`. Cosine ranks `b` first (section 6: what it costs).

There are two shortcuts, each with a check and a cure.

| Shortcut | How it appears | Check | Cure |
|---|---|---|---|
| **Volume** | neighbours share total event count, not mix | **scale-up test:** multiply one window's raw counts by 10, embed both versions, take the cosine of the two `z`; near 1 means this model's `z` changes length, not direction, with volume. Also compare total events of a flagged entity's results | convert counts to proportions before the network (a window with zero events has no proportions: leave it out of the index, an assumption); cosine (section 6) helps only if the scale-up test passes |
| **Identifier** | identifiers or per-entity constants in the input let the network memorise each entity; a row's neighbours are the same entity's other days | test whether a row's nearest neighbour (not itself) is the same entity on another day | keep identifier columns out of the input; excluding the query entity's own points at query time (section 8) serves "who else" but does not remove memorisation |

Both checks are own design (Unsupported); these are not claimed to be the only shortcuts.

> **Interview probe (Defend):** A flagged user's ten nearest neighbours are the ten busiest users. Name two causes and the check that separates them. *Follow-up:* you switch to cosine and the list changes; did you fix the shortcut or hide it?

> **Spine:** the opening scene's same-count neighbours are this failure on per-user rows. The decision this changes is which transform and columns go into the model, before any index exists.

> **Tradeoff (the ledger entry):** proportions cost the information that an entity is simply very active (a legitimate signal for M3's detectors); accepted because retrieval asks "who behaves like this one", not "who is large" (own reasoning).

> **Alert budget:** none directly; a shortcut raises `t_inv` (section 10): results carry no signal.

---

## Why cosine, and what does it throw away?

*Plain question: of all the ways to say two vectors are close, why do retrieval systems so often use the angle?*

Cosine similarity is the cosine of the angle between two vectors, equivalently the dot product of their normalisations [steck2024cosine]: for vectors `y` and `y'`, `y . y' / (||y|| x ||y'||) = (y / ||y||) . (y' / ||y'||)`. PyTorch computes it with each length floored at `eps`, `eps = 1e-8` by default [pytorchndcosine]. Qdrant implements cosine as a dot product over normalised vectors, normalised automatically on upload [qdrant2026collections; qdrant2026search]. Item2vec compares items by cosine; the word-vector paper answers analogies by the cosine-nearest word [barkan2016item2vec; mikolov2013word2vec].

What cosine throws away is length. *Hand-computed illustration (not measured):* scaling a vector by 10 leaves its cosine with any other vector unchanged (section 5's `a` and `b`). Cosine therefore removes volume **only when volume is the vector's length**: true for raw counts and pooled sums (a mean of token vectors is already volume-free, section 3), **not guaranteed for a learned nonlinear `z`**, since scaling the input by 10 need not scale `z` by 10. Section 5's scale-up test is the check this module relies on. Length is a loss when it means something you want (a burst of failed logons).

The sources show cosine is the convention in embedding work, not that it is correct: Steck, Ekanadham and Kallus show, for embeddings from regularised linear models, that cosine can yield arbitrary and therefore meaningless similarities; it is invariant to rotations of the embedding, but the result may depend on how the model was regularised [steck2024cosine]. Qdrant's docs leave the choice to the encoder's training method [qdrant2026collections]. So this module starts from cosine and tests it against known pairs (a flagged entity and entities an analyst already knows behave like it) before trusting a list.

> **Interview probe (Derive):** Show that cosine similarity of two vectors equals their dot product after scaling each to length 1, and say what Qdrant stores as a consequence. *Follow-up:* when is cosine the wrong metric for an entity vector?

> **Interview probe (Defend):** "Cosine similarity of learned embeddings measures similarity." What does the literature say, and what do you do about it before shipping? *Follow-up:* two training runs of the same model give different vectors; does cosine inside one run survive that?

> **Spine:** cosine removes section 5's volume problem when volume is length and can hide a failed-logon burst. The decision it changes is the collection's distance setting, set in the vector configuration at creation (section 8).

> **Stack at a glance:** `torch.nn.functional.cosine_similarity(..., dim=1, eps=1e-8)` [pytorchndcosine]; `models.VectorParams(size=..., distance=models.Distance.COSINE)` in Qdrant [qdrant2026collections].

> **Tradeoff (the ledger entry):** cosine costs vector length; accepted because for raw counts and pooled sums length is volume, and for a learned `z` the scale-up test says whether it is (own reasoning).

> **Alert budget:** none: the metric changes which entities appear, not how many alerts fire.

---

## Why approximate search, and what does recall mean?

*Plain question: why not compare the query with every stored vector, and what do we lose when we do not?*

Exact nearest-neighbour search compares the query with all `n` vectors: `n x r` multiplications per query. The cost is linear in `n`; the HNSW paper calls exact search "infeasible for large-scale datasets" and notes exact methods help only for low-dimensional data [malkov2020hnsw].

*Hand-computed illustration (not measured).* With `r = 64`: `n = 10,000` costs `10,000 x 64 = 640,000` multiplications per query; `n = 10,000,000` costs `640,000,000`. Whether either is too slow is a lab measurement (query latency against the interactive budget); the arithmetic only says the second is 1000 times the first.

**HNSW in one picture.** The index is a stack of proximity graphs. Each element is given a top layer drawn from an exponentially decaying distribution, so upper layers hold few elements with long links and the bottom layer holds all of them with short links; a search starts at the top, moves greedily to the closest node, drops a layer, and repeats [malkov2020hnsw]. Insertion is incremental [malkov2020hnsw]. Three parameters matter to a user: `m`, `efConstruction` (candidate-list size while building) and `ef` (while searching); the paper reports that a larger `m` suits high recall and also sets memory use, and that `efConstruction` must be large enough for recall close to unity during construction [malkov2020hnsw]. Qdrant's docs name them `m`, `ef_construct` and `ef` (larger `m`: "more accurate the search, more space required"), give the samples `m: 16` and `ef_construct: 100`, and say Qdrant "currently only uses HNSW as a dense vector index" [qdrant2026indexing].

*Hand-computed illustration (not measured).* The paper's simple choice for the level normaliser is `mL = 1/ln(m)` [malkov2020hnsw]. Draw `s` uniform on (0, 1] and set `level = floor(-ln(s) x mL)`. Then `P(level >= l) = P(-ln(s) >= l / mL) = P(s <= e^(-l / mL)) = e^(-l ln m) = m^(-l)`. An element is in layer `l` when its level is at least `l`, so these are cumulative counts. With `m = 16` and `1,000,000` elements, the expected number in layer 1 (or higher) is `1,000,000 / 16 = 62,500`; layer 2: `1,000,000 / 16^2 = 3,906`; layer 3: `244`; layer 4: `15`. These are the paper's parameters, not Qdrant's: the docs read give no level normaliser.

**Recall.** The HNSW paper defines the quality of an inexact search as the ratio between the number of true nearest neighbours found and `K` (our `L`) [malkov2020hnsw]. ANN-Benchmarks uses a distance-based form that survives ties: returned points whose distance to the query is at most that of the `L`-th true neighbour, divided by `L`; it notes recall in high dimensions is sometimes criticised [aumuller2018annbenchmarks].

*Hand-computed illustration (not measured).* The true top 10 are items 1 to 10; the index returns items 1 to 9 and item 57. Recall is `9/10 = 0.9`, and the analyst, seeing ten results, cannot tell item 10 is missing: a recall loss is **silent** (own reasoning). Recall is a number to measure per index and per setting, not to read off the algorithm's name [aumuller2018annbenchmarks].

> **Interview probe (Derive):** With `m = 16`, what fraction of elements reach layer 2 or higher, and why? *Follow-up:* what does `ef` set at query time, and which part of the index does it leave unchanged?

> **Interview probe (Defend):** With 10,000 vectors and with 10,000,000, argue for exact search in one and approximate in the other, and name the number you need before deciding. *Follow-up:* what makes recall a worse metric in a service than in a benchmark?

> **Spine:** the entity count is a design number from M1's data; section 11 assumes one. The decision this section changes is exact versus approximate search (the decision record in section 11 and the exercise).

> **Stack at a glance:** Qdrant search parameters `hnsw_ef` and `exact` (`exact=True` means full scan "to retrieve exact results"); the docs' `m`, `ef_construct` and `full_scan_threshold` sample [qdrant2026search; qdrant2026indexing].

> **Tradeoff (the ledger entry):** approximate search costs a silent recall loss and two tunables (`m`, `ef`); accepted when `n x r` per query exceeds the interactive latency budget (a lab measurement not yet taken).

> **Alert budget:** recall below 1 hides `(1 - recall) x L` true neighbours per query (section 10).

---

## How do we serve filtered, continuously updated retrieval?

*Plain question: the analyst wants "users in this organisation, last 30 days, similar to this one", on an index that keeps receiving vectors; what must the store do?*

Four claims about Qdrant to check against its docs, read in this run:

| Claim | What the docs say | Verdict |
|---|---|---|
| Filtered search | Conditions combine in `must`, `should` and `must_not` clauses; a datetime range condition accepts RFC 3339 values [qdrant2026filtering]. A search takes `query_filter` and is "performed only among those points that satisfy the filter condition" [qdrant2026search]. The index is "filterable": extra graph edges are added per indexed payload field, because "the HNSW graph starts to fall apart when using filters that are too strict" [qdrant2026indexing]. | supported |
| Continuous upsert | Upserting a point with an existing id overwrites it; "points with the same id will be overwritten when re-uploaded" [qdrant2026points]. Writes go to a write-ahead log, then are processed [qdrant2026points]. `indexed_only` skips segments whose vector index is not built yet, at the price of partial results, so the default searches them [qdrant2026search]. | supported, with a freshness caveat |
| Persistence | "After this moment, the service will not lose the data, even if the machine loses power supply" (once a write is in the log); vectors are kept in a memory-mapped file on disk; payload indexes "are always persisted to disk" [qdrant2026points; qdrant2026storage; qdrant2026indexing]. | supported |
| HNSW | "Qdrant currently only uses HNSW as a dense vector index" [qdrant2026indexing]. | supported |

Filtered graph search is not solved: ACORN describes pre-filtering (filter, then brute-force) as scaling poorly for medium to high selectivity, and post-filtering (search, then drop non-matches) as needing a larger search scope when the nearest vectors fail the predicate [patel2024acorn]. Qdrant's docs state its limit: two or more strict filters can still leave disconnected graph components, and an optional ACORN mode explores neighbours of neighbours at some cost in speed [qdrant2026indexing]. A query planner picks between payload-index retrieval, the filterable index and ACORN from the estimated cardinality of the filtered result [qdrant2026search]; the indexing docs add that below `full_scan_threshold` (a size in kilobytes, compared with the maximum estimated number of points a condition leaves) it uses a full scan instead of HNSW traversal [qdrant2026indexing].

**What goes beside the vector.** Qdrant's unit is a point: an id (a 64-bit unsigned integer or a UUID), a vector and a payload [qdrant2026points]. **Id rule (own design):** one point per entity-window, with a deterministic UUID computed from `entity_id` and `window_start`, so recomputing a window replaces its point and a retried upload cannot duplicate it. **Results are points:** a query can return several windows of one entity, and collapsing them to distinct entities is the caller's step. Payload fields you filter on should be indexed, "for best results" before ingesting data: filter-aware edges exist only when the HNSW index is built after the payload index, so a later index means a rebuild [qdrant2026indexing; qdrant2026filtering].

The snippet filters on `org_id`, `entity_type` and `entity_id` and indexes exactly those three before the first upsert; it creates the alias the service queries before any switch (section 9). Its numbers (`size=3`, the sample vector, `hnsw_ef=128`, `limit=10`) are `ASSUMED:` illustrations.

```python
import uuid
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")

client.create_collection(
    collection_name="entities_v1",
    vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE),  # size = r (toy value)
)
for field in ("org_id", "entity_type", "entity_id"):   # create indexes BEFORE ingesting
    client.create_payload_index(
        collection_name="entities_v1",
        field_name=field,
        field_schema=models.PayloadSchemaType.KEYWORD,
    )

def point_id(entity_id, window_start):           # one id per entity-window: a recompute overwrites
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{entity_id}|{window_start}"))

client.upsert(
    collection_name="entities_v1",
    points=[
        models.PointStruct(
            id=point_id("u123", "2026-12-01T00:00:00Z"),
            vector=[0.9, 0.1, 0.1],
            payload={"org_id": "org-7", "entity_type": "user", "entity_id": "u123",
                     "window_start": "2026-12-01T00:00:00Z"},
        ),
    ],
)

client.update_collection_aliases(                # the service queries this alias, never a version
    change_aliases_operations=[
        models.CreateAliasOperation(
            create_alias=models.CreateAlias(
                collection_name="entities_v1", alias_name="production_collection"
            )
        )
    ]
)

client.query_points(
    collection_name="production_collection",
    query=[0.2, 0.1, 0.9],
    query_filter=models.Filter(
        must=[
            models.FieldCondition(key="org_id", match=models.MatchValue(value="org-7")),
            models.FieldCondition(key="entity_type", match=models.MatchValue(value="user")),
        ],
        must_not=[
            models.FieldCondition(key="entity_id", match=models.MatchValue(value="u123")),
        ],
    ),
    search_params=models.SearchParams(hnsw_ef=128, exact=False),   # ASSUMED: hnsw_ef
    limit=10,                                                      # ASSUMED: L = 10
)
```

A time condition uses `models.FieldCondition(key="window_start", range=models.DatetimeRange(gte=...))` on a payload indexed with the `datetime` type [qdrant2026filtering; qdrant2026indexing]; the docs read show no Python enum for that index type, so the snippet neither indexes nor filters on `window_start`.

> **Interview probe (Implement):** Write the filter for "same organisation, user entities only, last 30 days, not the query user", and say which payload fields need an index and when to create them. *Follow-up:* you add the time index after loading ten million points; what happens to filtered search quality and what fixes it?

> **Spine:** the units are entity-windows; the payload carries `org_id`, `entity_type`, `entity_id`, `window_start`. The decision this changes is which fields are filters and therefore indexed before ingest.

> **Stack at a glance:** Qdrant `create_collection`, `create_payload_index`, `upsert` with `PointStruct`, `update_collection_aliases`, `query_points` with `query_filter`, `search_params`; `delete` with `FilterSelector` removes points matching a filter [qdrant2026collections; qdrant2026points; qdrant2026filtering; qdrant2026search].

> **Tradeoff (the ledger entry):** a payload index per filter field costs memory and disk, a late one an HNSW rebuild; accepted because the docs say to index the fields you filter on [qdrant2026indexing; qdrant2026filtering].

> **Alert budget:** none: serving does not alert; latency and recall enter section 10 via `t_inv`.

---

## What happens to the index when the model is retrained?

*Plain question: after a retrain, can new query vectors search old stored vectors?*

No, in general. Steck et al. show for regularised linear factorisations that if embedding tables `U` and `V` solve the problem, so do `U Ω` and `V Ω` for any rotation `Ω`: a second training run may land on any of them [steck2024cosine]. Cosine within one space survives a rotation; a vector from one run compared with one from the other does not. That this carries over to retrained networks is the module's own expectation. Shen et al. state the consequence: "the new embedding cannot be directly compared with the old one", so every stored item must be recomputed ("backfilling"); they propose training new embeddings to be compatible with old ones [shen2020backward]. That is the second half of F9.

*Hand-computed illustration (not measured).* Two spaces with the same geometry, the second rotated by 90 degrees: `(1, 0)` in the old space is `(0, 1)` in the new one, so the cosine between old and new copies of the **same** entity is `0 x 1 + 1 x 0 = 0`. That value depends on the arbitrary rotation and says nothing about behaviour.

The Qdrant answer is operational: build the second collection in the background and switch the alias atomically; "no concurrent requests will be affected during the switch" [qdrant2026collections]. Each collection holds one model's vectors (the version is in its name), so mixing needs a write to the wrong collection. Re-embedding every kept window into `entities_v2` inserts the same ids into an empty collection; the overwrite rule only protects a retry [qdrant2026points]. **Assumed:** the input rows of every kept window are retained so they can be re-embedded, and the service swaps its query-side model at the same moment as the alias (the switch is atomic on the collection side only).

```python
client.update_collection_aliases(
    change_aliases_operations=[
        models.DeleteAliasOperation(
            delete_alias=models.DeleteAlias(alias_name="production_collection")
        ),
        models.CreateAliasOperation(
            create_alias=models.CreateAlias(
                collection_name="entities_v2", alias_name="production_collection"
            )
        ),
    ]
)
```

Entities also change behaviour, so last month's vector describes last month; a datetime filter on `window_start` bounds that (section 8), and refit frequency is M7's.

> **Interview probe (Implement):** Describe a zero-downtime path from model v1 to v2, including how you know v2 vectors are not mixed with v1. *Follow-up:* the re-embedding job fails halfway; what does an analyst see if you had written v2 vectors into the live collection?

> **Spine:** a flagged-entity query vector from today's model must meet stored vectors from the same model version.

> **Stack at a glance:** `update_collection_aliases` with `CreateAliasOperation` (first deploy) and `DeleteAliasOperation` plus `CreateAliasOperation` in one call (the atomic switch) [qdrant2026collections].

> **Tradeoff (the ledger entry):** a full re-embed per model change costs compute and a second collection's storage while both exist; accepted because a mixed collection returns plausible, wrong neighbours with no error.

> **Alert budget:** a retrain makes no alerts but invalidates saved neighbour lists; the cost is the one-off re-embed.

---

## Finding similar entities: what does an investigation cost?

*Plain question: retrieval is pulled by an analyst, not pushed by a threshold; what does it cost, and how is that different from an alert?*

The query is one entity-window's vector, the filter is the scope (organisation, entity type, a time range), the result is the `L` nearest points; the caller groups points to distinct entities if the analyst wants entities (section 8). M4's peer groups use a fixed grouping where retrieval has none (pointer; no claim about M4). Retrieving similar past incidents is out of this module's scope (pointer: M7, no claim about its content).

**Cost.** An alert costs `N x t` analyst minutes per day, pushed on the analyst whether or not she wanted it. A retrieval costs only when she asks. Let `t_inv = t_setup + L x t_review`: `t_setup` minutes to formulate the query, `t_review` minutes per result. Search latency is outside `t_inv`; `t_review` is assumed constant.

*Hand-computed illustration (not measured), with `ASSUMED:` inputs `t_setup = 3`, `t_review = 2`, `L = 10`, `N_inv = 6`.* `t_inv = 3 + 10 x 2 = 23` minutes; `C = 6 x 23 = 138` a day. Halving to `L = 5` gives `3 + 5 x 2 = 13` minutes and `78` a day: with latency excluded, `L`, not the number of vectors, sets the cost. With recall `0.9`, `(1 - 0.9) x 10 = 1` true neighbour per query is not shown, so `6 x 1 = 6` per day, silently.

The budget model is M7's; this module states only its own `N_inv`, `t_inv`.

> **Interview probe (Derive):** Derive the daily analyst cost of a retrieval service from queries per day, results per query, minutes per result and minutes of setup, and say why a retrieval service has no alert rate. *Follow-up:* the model changes so neighbours are better; what moves in your formula?

> **Spine:** a flagged user, ten nearest points (grouped to distinct users by the caller): who else behaves like this account. The decision this changes is `L` and the filter scope.

> **Tradeoff (the ledger entry):** a longer result list costs analyst minutes linearly and buys lower-ranked neighbours; accepted at an `L` set by the minutes the team will give per investigation (`ASSUMED:` above).

> **Alert budget:** `C = N_inv x t_inv` analyst minutes a day, `ASSUMED:`; no alerts.

---

## Worked example: users like a flagged user, and one decision record

*A design on the spine, LANL `[real]`; no numbers are read off LANL.*

**The pipeline, in one place.** (1) From each user's authentication events in a window, build a row of proportions over action classes. (2) Train section 4's autoencoder on a fit window; `z` (length `r`) is the vector. (3) Upsert `z` under the id rule of section 8, with payload (`org_id`, `entity_type`, `entity_id`, `window_start`), into the collection behind the alias. (4) For a flagged user, query with their latest `z`, filter by organisation and `entity_type = user`, exclude their own `entity_id`, and show `L` points. (5) Before trusting the list, run section 5's checks.

**The decision record: exact or approximate?**

| | |
|---|---|
| **Context** | `ASSUMED:` 20,000 entities, one vector per entity per day for 30 days kept (`n = 600,000`; older points deleted by a filter on `window_start`), `r = 64` float32 (so `p > 64`), `N_inv = 6` queries a day, `L = 10`. No latency has been measured (labs deferred). |
| **Options** | (a) exact search (`exact=True`), (b) HNSW with `hnsw_ef` set from a recall target. |
| **Arithmetic** | `n x r = 600,000 x 64 = 38,400,000` multiplications per unfiltered query; raw vectors take `600,000 x 64 x 4 bytes = 153,600,000 bytes`, about 154 MB (the HNSW graph, payload and payload indexes add more, not estimated). The exact-search cost under a filter is unknown here (Unsupported). |
| **Decision** | Provisionally exact search, **conditional on measuring its latency under the real filters**; if that latency is over budget, HNSW. |
| **Why** | Exact search has no silent misses (section 7); an approximate index can miss neighbours without any sign. |
| **Switch rule** | Move to HNSW when measured exact latency exceeds the interactive budget the analysts agree to; then measure recall against exact results on a sample of real queries and set `ef` to meet a stated target (a lab and M7 matter). |
| **Cost accepted** | A scan linear in `n`, on an unmeasured latency. |

> **Alert budget:** `C = 138` analyst minutes a day (section 10, `ASSUMED:`); no alerts per day.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** Specify the **index schema and payload filters** for a retrieval service for your organisation, and write the **decision record for exact versus approximate search at your entity count**.

1. **What is embedded.** Entity types, window length, input features (and what you removed to avoid section 5's two shortcuts), `r` (with `p > r`) and the metric.
2. **What is stored beside it.** The point id rule (does a re-embed overwrite?) and the payload fields, one line of reason each.
3. **What each query filters on.** For two queries (similar users in my organisation this month; similar hosts in a subnet) write the `must` and `must_not` conditions and list the fields to index before ingest.
4. **How stale vectors are replaced.** After a retrain, after an entity changes behaviour, after an entity is deleted: which operation, which collection, how mixed versions are prevented.
5. **The decision record.** `n` and `r`, multiplications per unfiltered query, raw-vector memory, options, decision, switch rule, cost accepted; and `t_inv`, `N_inv`, `C` for your team, every input marked `ASSUMED:`.

**Why this exercise matters.** Retrieval services rarely fail on the algorithm: an input carries volume, a schema cannot filter on the field the analyst needs, a retrain mixes spaces, or recall is never measured. The exercise puts all four on one page.

---

## Where the literature disagrees

- **Cosine similarity of learned embeddings as "the" similarity.** The convention in the sources this module reads: item2vec compares items by cosine [barkan2016item2vec], the word-vector paper answers analogies by the cosine-nearest word [mikolov2013word2vec], and Qdrant offers Cosine as a distance [qdrant2026collections]. Steck, Ekanadham and Kallus write: "We derive analytically how cosine-similarity can yield arbitrary and therefore meaningless 'similarities.'" and "we caution against blindly using cosine-similarity" [steck2024cosine]. The sources give no argument that cosine suits event-sequence embeddings. Changed: section 6 starts from cosine and tests it on known pairs, and treats "cosine removes volume" as true only when volume is length. The result is for regularised linear models; what it says about this module's autoencoder is not established.
- **How much the index family matters.** Qdrant's docs say HNSW is chosen because it is "one of the most accurate and fastest algorithms, according to public benchmarks" [qdrant2026indexing]. The benchmark paper's abstract says: "Interestingly, very different approaches to k-NN search yield comparable quality-performance trade-offs" [aumuller2018annbenchmarks]. The two do not contradict each other; the first does not claim HNSW is best. Changed: this module uses HNSW because it is the dense index Qdrant ships and does not claim it is best; recall is measured per setting.

---
## Sources

### Primary papers

Papers read in full text from the arXiv PDF unless noted; bibliographic fields from the arXiv page and, where noted, Crossref.

- [Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs](https://arxiv.org/abs/1603.09320) — Yu. A. Malkov, D. A. Yashunin. *IEEE Transactions on Pattern Analysis and Machine Intelligence 42(4), 2020 (Crossref record; the text read is the arXiv v4 preprint of 14 Aug 2018).*
  `malkov2020hnsw` · accessed: 2026-12-14 · owns: the HNSW algorithm (layers by exponentially decaying draw, greedy search from the top, `M` (written `m` here), `efConstruction`, `mL = 1/ln(M)` and its skip-list reading), the definition of recall as found true neighbours over `K`, incremental insertion
- [Efficient Estimation of Word Representations in Vector Space](https://arxiv.org/abs/1301.3781) — Tomas Mikolov, Kai Chen, Greg Corrado, Jeffrey Dean. *arXiv preprint (cs.CL), 2013.*
  `mikolov2013word2vec` · accessed: 2026-12-14 · owns: the continuous skip-gram model (predicts surrounding words from the current word), the use of cosine distance to answer analogy queries
- [Item2Vec: Neural Item Embedding for Collaborative Filtering](https://arxiv.org/abs/1603.04259) — Oren Barkan, Noam Koenigstein. *arXiv preprint (cs.LG), 2016.*
  `barkan2016item2vec` · accessed: 2026-12-14 · owns: skip-gram with negative sampling applied to sets of items, discarding order, item affinity by cosine similarity
- [Anomaly Detection Using Autoencoders with Nonlinear Dimensionality Reduction](https://doi.org/10.1145/2689746.2689747) — Mayu Sakurada, Takehisa Yairi. *Proceedings of the MLSDA 2014 2nd Workshop on Machine Learning for Sensory Data Analysis, 2014.*
  `sakurada2014autoencoders` · accessed: 2026-12-14 · owns: autoencoders with nonlinear dimensionality reduction for anomaly detection, compared with linear PCA and kernel PCA (abstract only, from the OpenAlex record; the full text was not readable)
- [Is Cosine-Similarity of Embeddings Really About Similarity?](https://arxiv.org/abs/2403.05440) — Harald Steck, Chaitanya Ekanadham, Nathan Kallus. *Companion Proceedings of the ACM Web Conference 2024 (Crossref record DOI 10.1145/3589335.3651526; text read is the arXiv preprint).*
  `steck2024cosine` · accessed: 2026-12-14 · owns: cosine similarity as the normalised dot product; the result that cosine of embeddings from regularised linear models can be arbitrary; rotation ambiguity of factorised embeddings
- [ANN-Benchmarks: A Benchmarking Tool for Approximate Nearest Neighbor Algorithms](https://arxiv.org/abs/1807.05614) — Martin Aumüller, Erik Bernhardsson, Alexander Faithfull. *arXiv preprint, 2018 (full version of a SISAP 2017 paper per the arXiv page; Information Systems 2020 per Crossref).*
  `aumuller2018annbenchmarks` · accessed: 2026-12-14 · owns: the distance-based definition of recall for approximate nearest-neighbour search and its criticism in high dimensions; the finding that very different approaches give comparable quality-performance trade-offs
- [ACORN: Performant and Predicate-Agnostic Search Over Vector Embeddings and Structured Data](https://arxiv.org/abs/2403.04871) — Liana Patel, Peter Kraft, Carlos Guestrin, Matei Zaharia. *arXiv preprint, 2024 (Proceedings of the ACM on Management of Data, 2024 per Crossref).*
  `patel2024acorn` · accessed: 2026-12-14 · owns: the description of pre-filtering and post-filtering for hybrid vector-and-predicate search and their limits
- [FRAGE: Frequency-Agnostic Word Representation](https://arxiv.org/abs/1809.06858) — Chengyue Gong, Di He, Xu Tan, Tao Qin, Liwei Wang, Tie-Yan Liu. *arXiv preprint, 2018 ("To appear in NIPS 2018" per the arXiv comments).*
  `gong2018frage` · accessed: 2026-12-14 · owns: word embeddings encode word frequency: frequent and rare words occupy different regions of the space
- [Towards Backward-Compatible Representation Learning](https://arxiv.org/abs/2003.11942) — Yantao Shen, Yuanjun Xiong, Wei Xia, Stefano Soatto. *arXiv preprint, 2020 ("Accepted to CVPR 2020 as oral" per the arXiv page).*
  `shen2020backward` · accessed: 2026-12-14 · owns: new embeddings cannot be directly compared with old ones without backfilling; backward-compatible training
- [DeepLog: Anomaly Detection and Diagnosis from System Logs through Deep Learning](https://doi.org/10.1145/3133956.3134015) — Min Du, Feifei Li, Guineng Zheng, Vivek Srikumar. *Proceedings of the 2017 ACM SIGSAC Conference on Computer and Communications Security, 2017.*
  `du2017deeplog` · accessed: 2026-12-14 · owns: LSTM model of a system log as a natural-language sequence, deviation from learned normal patterns as the anomaly signal, online model update (abstract only, from the OpenAlex record; the full title is from the OpenAlex record, the Crossref title field reads "DeepLog")

### Datasets

none; dataset facts are owned by M1 (not yet written). LANL `[real]` is named as the spine only.

### Docs

PyTorch pages are from the versioned path `/docs/2.15/` (the unversioned "stable" path redirected there; titles read "PyTorch 2.15 documentation"). They carry no year, hence `nd` in the keys. Qdrant pages carry no version number; the newest "Available as of" note across them is v1.20.0, so they are read as the docs of the 1.20 line (the latest GitHub release at fetch time, v1.20.3, is not documentation and is used for no claim). Qdrant's old `/concepts/` paths now resolve to the paths below.

- [Linear](https://docs.pytorch.org/docs/2.15/generated/torch.nn.Linear.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndlinear` · accessed: 2026-12-14 · owns: `nn.Linear(in_features, out_features, bias=True)`, `y = xA^T + b`
- [ReLU](https://docs.pytorch.org/docs/2.15/generated/torch.nn.ReLU.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndrelu` · accessed: 2026-12-14 · owns: `nn.ReLU`, `max(0, x)` element-wise
- [Sequential](https://docs.pytorch.org/docs/2.15/generated/torch.nn.Sequential.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndsequential` · accessed: 2026-12-14 · owns: `nn.Sequential(*args: Module)` chains modules in order
- [MSELoss](https://docs.pytorch.org/docs/2.15/generated/torch.nn.MSELoss.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndmseloss` · accessed: 2026-12-14 · owns: `nn.MSELoss(reduction='mean'|'none'|'sum')`, the unreduced squared error, `backward()` in its example
- [Adam](https://docs.pytorch.org/docs/2.15/generated/torch.optim.Adam.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndadam` · accessed: 2026-12-14 · owns: `torch.optim.Adam(params, lr=0.001, ...)`, `step()`, `zero_grad()`
- [no_grad](https://docs.pytorch.org/docs/2.15/generated/torch.no_grad.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndnograd` · accessed: 2026-12-14 · owns: `torch.no_grad` disables gradient calculation for inference
- [torch.sum](https://docs.pytorch.org/docs/2.15/generated/torch.sum.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndsum` · accessed: 2026-12-14 · owns: `torch.sum(input, dim, keepdim=False)`
- [Embedding](https://docs.pytorch.org/docs/2.15/generated/torch.nn.Embedding.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndembedding` · accessed: 2026-12-14 · owns: `nn.Embedding` as a lookup table from indices to vectors
- [torch.nn.functional.cosine_similarity](https://docs.pytorch.org/docs/2.15/generated/torch.nn.functional.cosine_similarity.html) — The PyTorch contributors. *PyTorch 2.15 documentation, 2026 fetch.*
  `pytorchndcosine` · accessed: 2026-12-14 · owns: the formula and `eps=1e-8` default of cosine similarity in PyTorch
- [Collections](https://qdrant.tech/documentation/manage-data/collections/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026collections` · accessed: 2026-12-14 · owns: distance metrics, Cosine as dot product over normalised vectors normalised on upload, `VectorParams`, collection aliases and the atomic switch
- [Points](https://qdrant.tech/documentation/manage-data/points/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026points` · accessed: 2026-12-14 · owns: point = id + vector + payload, ids as unsigned integers or UUIDs, upsert, idempotence and overwrite by id, write-ahead log, delete by filter
- [Filtering](https://qdrant.tech/documentation/search/filtering/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026filtering` · accessed: 2026-12-14 · owns: `must`, `should`, `must_not`, match and datetime-range conditions, payload indexes before ingesting
- [Indexing](https://qdrant.tech/documentation/manage-data/indexing/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026indexing` · accessed: 2026-12-14 · owns: payload index types, tenant index, filterable HNSW, rebuild after a late index, ACORN mode, HNSW parameters and `full_scan_threshold`, payload indexes persisted to disk
- [Storage](https://qdrant.tech/documentation/manage-data/storage/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026storage` · accessed: 2026-12-14 · owns: vectors kept in a memory-mapped file on disk, segments
- [Search](https://qdrant.tech/documentation/search/search/) — Qdrant. *Qdrant documentation, 2026.*
  `qdrant2026search` · accessed: 2026-12-14 · owns: `query_points`, `query_filter`, `SearchParams(hnsw_ef, exact)`, `indexed_only`, query planning, cosine normalised on insert

### Owned elsewhere

- `scikitlearn2026pca` -> owned by M3 (PCA reconstruction error, `transform` then `inverse_transform`; the linear counterpart of the autoencoder)
- `sommer2010closedworld` -> owned by M3 (detection results versus operational meaning; anomalous is not malicious, F7)

In-repo notes (linked, not keyed, not fetched): [PCA](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/PCA/README.md), the linear baseline. The owner's notes mention embeddings only in passing.

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes.**
- `t_setup = 3`, `t_review = 2`, `L = 10`, `N_inv = 6` (section 10); derived `t_inv = 23`, `C = 138`, and the `L = 5` variant (`13`, `78`).
- Decision-record inputs (section 11): 20,000 entities, 30 daily vectors each, `n = 600,000`, `r = 64` float32 (so `p > 64`), six queries a day, `L = 10`.
- Code illustrations: `p = 12`, `r = 3`, 8 hidden units, `size=3`, the sample vector, `hnsw_ef=128`, `limit=10` (`lr=0.001` is the Adam docs' default). Toy token vectors (section 3) and count vectors (section 5).
- The opening scene's invented numbers: ten results, twenty minutes, two months, "that week".

**Own reasoning stated without a located source.**
- Mean pooling of token vectors into an entity vector, a token as an action class, a window trained as a set, leaving zero-event windows out of the index.
- The point id rule (deterministic UUID from `entity_id` and `window_start`), the model version carried by the collection name, retained input rows for re-embedding, the query-side model switching with the alias, `m` equal to the paper's `M`, 30-day retention by a delete on `window_start`.
- Raw-count vectors may encode volume (by analogy with word frequency in `gong2018frage`, which is about words); a one-hot identifier lets the network memorise an entity; the scale-up and nearest-neighbour tests and their cures; proportions remove volume.
- Cosine removes volume exactly when volume is the vector's length (raw counts, pooled sums); a mean of token vectors is already volume-free; whether a learned nonlinear `z` behaves so is untested here.
- Reconstruction error as the squared residual summed over columns; `nn.MSELoss` equals `err(x)/p` averaged; a bottleneck as wide as the input can fit anything; a trained network leaves nonzero error on normal rows; the toy curve was chosen so the autoencoder wins.
- A recall loss is silent; `(1 - recall) x L` neighbours hidden per query; the metric is tested on known pairs.
- Retrieval is pulled, an alert pushed; `t_inv = t_setup + L x t_review`, latency excluded, `t_review` constant.
- Rotation ambiguity (`steck2024cosine`, regularised linear models) is assumed to carry over to retrained networks; the 90 degree cosine of 0 is exact for that rotation only.
- The two-line derivation of `P(level >= l) = m^(-l)`; that the layer figures are the paper's, not Qdrant's.
- The exact versus approximate decision: full-scan arithmetic, raw-vector memory (graph, payload and indexes not estimated), the switch rule, its dependence on an unmeasured latency.
- Stack facts no page read states: time for a new point to become searchable; the Python enum for a datetime payload index; whether `exact=True` on a filtered query uses payload indexes, and its cost under a filter; `must_not` with a point id.
- The linear equivalence of a linear autoencoder and PCA is a textbook result, not fetched, not relied on.

---

**Verification note:** status written, not verified. Draft, simplification rules and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Docs fetched and listed: 9 PyTorch 2.15 pages (Linear, ReLU, Sequential, MSELoss, Adam, no_grad, sum, Embedding, cosine_similarity) and 6 Qdrant pages with no version number shown, newest "Available as of" note v1.20.0 (collections, points, filtering, indexing, storage, search); three more PyTorch pages (Module, Optimizer.zero_grad, Optimizer.step) were read but are neither cited nor listed. Papers fetched: 10, matching the Sources list (`sakurada2014autoencoders` and `du2017deeplog` as abstract only; publisher pages refuse automated fetches, so claims on them stop at the abstract). Qdrant claims were checked one by one (section 8 table); the indexing page was re-read in Step 8 for the `full_scan_threshold` sentence, with no new source. Not fetched: the 2002 replicator-neural-network paper, the Baldi-Hornik linear-autoencoder result and Hamilton et al. on embedding alignment; none is cited. Step 8: one memory-less verifier round run on the survey text (findings: 18 unstated assumptions, 12 skipped steps, 20 inconsistencies, 10 ambiguities; 53 fixed in the text, 7 resolved as a stated assumption, 0 rejected, one sub-point on `lr` answered by the Adam docs); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Residual risks: (1) volume in a learned nonlinear `z` rests on a word-frequency analogy and an untested scale-up test; (2) the exact-versus-approximate decision depends on latencies nobody has measured, including exact search under a filter; (3) rotation ambiguity between retrained spaces is sourced for regularised linear models only; (4) `m` equal to the paper's `M` and the layer counts are the paper's, not shown for Qdrant; (5) the snippet (alias creation, `uuid5` ids, three keyword indexes) was not run against a live Qdrant.

**Next module:** [M6 · Supervised triage with scarce, noisy labels](../06-supervised-triage/README.md): how to train a classifier when labels are few, biased and late.
