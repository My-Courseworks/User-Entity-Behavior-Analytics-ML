# User Entity Behavior Analytics ML

A self-study course on building **User and Entity Behavior Analytics**: baselining normal user, identity and entity activity, and detecting anomalous behaviour with statistical and machine-learning models over large, messy security datasets from many integrations. It covers baselining, unsupervised anomaly detection, peer-group clustering, embeddings and retrieval, supervised triage under scarce labels, and evaluation without ground truth.

It is written for an ML-literate engineer who is new to security telemetry. It builds on, and links to, existing notes on ensembles, clustering, PCA, feature engineering and imbalanced classification instead of re-teaching them.

## Start here

| If you want to... | Go to |
|---|---|
| See the plan, scope decisions, module sketches, failure-mode codes and bibliography format | [syllabus.md](syllabus.md) |
| Read the course | `modules/` (empty: nothing is written yet) |

## The course (8 modules, all planned)

| # | Module | Question it answers |
|---|---|---|
| M1 | The User and Entity Behavior Analytics problem and its data | What is an event, an entity and an identity, and what does an attacker look like in them? |
| M2 | Baselines and statistical detection | What is "normal" for one entity, and how far from it is too far? |
| M3 | Unsupervised anomaly detectors | Which detector for which data shape, and what is a score worth? |
| M4 | Peer groups | Compared with whom is an entity unusual? |
| M5 | Representations: embeddings and retrieval | Can behaviour be put in a vector so that "similar" is searchable? |
| M6 | Supervised triage with scarce, noisy labels | How do you train a classifier when labels are few, biased and late? |
| M7 | Evaluating without ground truth, and drift | How do you know it works, and keep knowing it, with no labels? |
| M8 | Capstone: end-to-end design | Do the parts compose into one design that fits an alert budget? |

Every module follows one fixed anatomy and three threads: failure modes (coded F1 to F15), a tradeoff ledger, and an alert budget. Each ends with a paper-based design exercise.

## Stack

scikit-learn (pinned to 1.9.1, as in the author's other notes) for classical detectors and metrics, PyTorch for small deep models, Qdrant for filtered vector retrieval, and DuckDB over Parquet for event windows. No LLM or model provider is used.

## Honest caveats

- **This is a blueprint.** No module is written. Every module is `planned`.
- **Nothing is verified.** Stack claims (especially Qdrant's) are recalled from memory until each piece is checked against its own docs. Dataset details are unchecked until fetch time.
- **Labs are deferred.** Modules will carry code examples and paper exercises only, so every number will come from cited literature or be a labelled hand-computed illustration. Measured results wait for the lab phase.
- **Data.** The primary dataset candidate is real; the secondary one (CERT Insider Threat) is simulated and is always labelled as such.
- Reused notes live in other repositories by the same author; their links are listed in the syllabus and have not been link-checked.
