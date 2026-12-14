# M1 · The User and Entity Behavior Analytics problem and its data

> **Module question:** What is an event, an entity and an identity, and what does an attacker look like in them?
> **Cross-cutting threads:** Failure modes (F#) · Tradeoff ledger · Alert budget
> **Stack pieces used:** DuckDB over Parquet (docs version 2.0, see [Docs](#docs) and the Verification note)
> **Domain spine:** the primary spine, LANL "Comprehensive, Multi-Source Cyber-Security Events" `[real]`, and the secondary dataset, the CERT Insider Threat Test Dataset `[simulated]`, which is never joined to it. This module owns the dataset facts; every later module cites the keys in [Datasets](#datasets). **Numbers** here are cited from a fetched page; a `Hand-computed illustration (not measured)` with the arithmetic shown, whose inputs are cited, `ASSUMED:` or toy values; or `ASSUMED:`. Every assumed or toy value is listed in Unsupported; the opening scene's numbers are invented. Nothing is measured.

## Contents

Section numbers cited in the text are the numbers in this list.

- [Opening scene: two names, one person](#opening-scene-two-names-one-person)
- [The thought chain](#the-thought-chain)
- Section 1. [What an attacker looks like in the data](#what-does-an-attacker-look-like-in-the-data)
- Section 2. [The spine datasets and what they lack](#what-are-the-spine-datasets-and-what-do-they-lack)
- Section 3. [What a log line contains and leaves out](#what-does-a-log-line-contain-and-what-does-it-leave-out)
- Section 4. [Events and entities](#what-is-an-event-and-what-is-an-entity)
- Section 5. [Normalising is more than renaming](#why-is-normalising-more-than-renaming-fields)
- Section 6. [Which identifiers are the same entity](#which-identifiers-are-the-same-entity)
- Section 7. [When it happened, and what we could have known](#when-did-it-happen-and-what-could-we-have-known-then)
- Section 8. [What an alert costs](#what-does-an-alert-cost-and-what-does-unresolved-identity-do)
- Section 9. [What monitoring people constrains](#what-does-monitoring-people-constrain)
- [Worked example: two authentication lines through the schema](#worked-example-two-authentication-lines-through-the-schema)
- [Design exercise](#design-exercise)
- [Where the literature disagrees](#where-the-literature-disagrees)
- [Sources](#sources)

> **Terms, notation and codes** (defined once here). **Cut** (also called prediction time): the instant at which a row is built and scored. **Window**: one calendar day (`ASSUMED:`, so `W` is a per-day count); an **entity-window** is one entity in one window, and one alert is one flagged entity-window. **Notation:** `W` entity-windows scored per day; `q` the fraction flagged (fixed here); `N = q x W` alerts per day; `t` analyst minutes per alert; `C = N x t` analyst-minutes per day; `B` analyst capacity in minutes per day; `k = floor(B / t)` the longest alert list that fits. **Failure codes owned here:** F1 identity fragmentation (one person or machine appears as several entities, or several as one); F2 time leakage (information from after the cut reaches a feature, baseline or split); F3 integration skew (differences in schema, semantics, time zone or missingness across integrations are read as behaviour). **Probes:** Derive (from the text's numbers), Implement (write the query or schema), Defend (argue a choice against its alternative). **ADR**: a decision record (decision, alternatives, what would reverse it, the number it changes). Later modules (M2 to M7) are named only as pointers and carry no claim here.

---

## Opening scene: two names, one person

*An illustrative scene: every number in it is invented.*

The pilot went live on a Monday. One baseline per account name, one score per account per day. By Thursday the queue held three times the alerts the team had planned for, and the analysts had learned to recognise them: "first time this account has touched these servers". Priya Raman from finance appeared in the directory as `praman`, on the VPN gateway as `priya.raman@corp` and in the ticketing system by an employee number. Her directory account touched a dozen servers a day. Her VPN name touched two a week, so a day of remote work looked like a stranger arriving. Three names made three small, thin baselines, and each one alerted on what the other two already knew.

The other half of the failure was quieter. Five administrators shared one jump-host account. To the pipeline it was a single, very busy entity with a wide, steady baseline, and nothing any one of the five did could move it. When one of them was later found to have been copying files out at night, the account's score for that night was unremarkable, because the baseline was an average of five people.

The postmortem said "the model was wrong". The model was fine. It had been handed rows keyed by the wrong thing: the same person under three keys, five people under one.

> **Failure mode (the module in one line):** treating an identifier as an entity (F1), not "the model was wrong".

---

## The thought chain

**Root thought.** Every later module scores a row: one entity, one window, some numbers. Before any of them, somebody has to say what an event is, who the entity in the row is, and what the pipeline was allowed to know when it built the row. Those three decisions are made once, here, and every downstream number inherits them.

**The tree.**
- We want to catch credential misuse, lateral movement, exfiltration and insider misuse, so we need to know what each looks like in telemetry (section 1, beat: a compromised account logging on to a new machine).
- We need real data and its limits (section 2, beat: no email or web in the real one).
- A log line is not a fact about behaviour, so we need what each integration records and omits (section 3, beat: a flow record with bytes and no content).
- Raw lines must become one shape of event, with entities as a separate table (section 4, beat: one authentication line becomes one event row).
- A shared schema still hides different meanings: **integration skew** (section 5, F3, beat: failed logons that exist only for some accounts).
- Events carry identifiers, not entities, so we need **entity resolution** (section 6, F1, beat: `SYSTEM` on every host).
- Every row is cut at a moment, so we need event time, ingest time and the **as-of** discipline (section 7, F2, beat: a late event counted in a feature that could not have seen it).
- All of it changes how many alerts a person must read (section 8, beat: everyone under three identifiers).
- And it is data about people, so we need what that constrains (section 9).

---

## What does an attacker look like in the data?

*Plain question: which bad things are we trying to see, and which log lines would show them?*

The course's job is to baseline normal activity of users, identities and other entities and to flag departures from it. Its threat model is four threats: a **compromised credential**, **lateral movement**, **exfiltration**, and **insider misuse** (the choice of threats is this course's, not a source's). A fifth row, a covert channel over DNS, is included because the spine has DNS records.

Technique names come from MITRE ATT&CK (the tactics page shows "ATT&CK content v20.1") [mitre2026tactics]. A "signal" is a phrase from the technique page's detection text; which integration would carry it is this course's mapping from the field lists in section 3.

| Threat | ATT&CK technique and tactic | Signal the page names | Spine integration that carries it |
|---|---|---|---|
| Compromised credential | T1078 Valid Accounts (Stealth, Persistence, Privilege Escalation, Initial Access) [mitre2026validaccounts]; T1110 Brute Force (Credential Access) [mitre2026bruteforce] | "anomalous logon patterns, abnormal logon types, and inconsistent geographic or time-based activity"; "High volume of failed logon attempts followed by a successful one" | authentication |
| Lateral movement | T1021 Remote Services (Lateral Movement) [mitre2026remoteservices]; T1550 Use Alternate Authentication Material (Lateral Movement) [mitre2026alternateauth] | "Logon via RDP or WMI by a user account followed by uncommon command execution, file manipulation, or lateral network connections"; "logon sessions from accounts without expected interactive logon events" | authentication (source and destination computer), process, flow |
| Exfiltration over the network | T1048 Exfiltration Over Alternative Protocol (Exfiltration) [mitre2026altprotocol]; T1567 Exfiltration Over Web Service (Exfiltration) [mitre2026webservice] | "unusual outbound file transfer behavior"; "uncommonly high volume"; "high outbound-to-inbound data ratios" | flow, DNS; web `[simulated]` only |
| Insider misuse | T1052 Exfiltration Over Physical Medium (Exfiltration) [mitre2026physicalmedium]; T1567 again | "removable drive insertion followed by unusual file access, compression, or staging activity" | device, file, web `[simulated]` only |
| Covert channel over DNS | T1071.004 DNS, a sub-technique of T1071 (Command and Control) [mitre2026dns] | "clients issuing DNS queries with high volume, long subdomain lengths, encoded payload patterns" | DNS |

Two lessons. First, almost every signal is a **sequence or a ratio over a baseline** ("followed by", "high ratio", "unusual"), which is why the course is about baselines. Second, a signal can exist on the page and be absent from the data: the DNS signal needs query-name length, and section 3 shows the LANL DNS record lists only a source computer and a resolved computer. Likewise the exfiltration signals are outbound, and LANL's events come from inside one laboratory's network (section 2), so they are not testable there either (own reasoning).

> **Interview probe (Defend):** Your map says a covert DNS channel is detectable in principle, yet the real spine dataset gives you no way to test it. State exactly what is missing and what you would still be able to claim. *Follow-up:* which rows of the table can the real dataset exercise, and which can it not?

> **Spine:** the compromised-credential and lateral-movement rows are what the primary spine's authentication records can show; the red-team file's events are taken from the authentication data (section 2), and the page does not say which threat each one is. The decision this section changes is which integrations a design needs at all.

> **Tradeoff (the ledger entry):** a small threat map costs coverage (no cloud, no endpoint tampering rows); accepted because each row names a spine integration that carries it (the DNS and exfiltration rows are not testable on the real data, above).

> **Alert budget:** none yet; section 8 states the unit and the cost.

---

## What are the spine datasets, and what do they lack?

*Plain question: what data can the course use without inventing any, and where does it run out?*

Two datasets, two different organisations, one real and one simulated; they are **never merged into one stream** (this course's decision). Every mention elsewhere in the course carries `[real]` or `[simulated]`.

| | LANL "Comprehensive, Multi-Source Cyber-Security Events" `[real]` | CERT Insider Threat Test Dataset `[simulated]` |
|---|---|---|
| What it is | 58 consecutive days of de-identified events from five sources inside Los Alamos National Laboratory's internal network [kent2015lanl] | "a collection of synthetic insider threat test datasets that provide both background and malicious actor synthetic data" [sei2016insider; lindauer2020insider]; the generator is described in [glasser2013bridging] |
| Integrations | Windows authentication, process start/stop, DNS lookups, network flows, red-team events [kent2015lanl] | In the incident files of the answer key, five record types: logon, device, email, file, http [lindauer2020insider] (read from the archive `answers.tar.bz2`; the full per-release schema was not read) |
| Size | 1,648,275,307 events; 12,425 users, 17,684 computers, 62,974 processes; "approximately 12 gigabytes compressed" [kent2015lanl] | 14 files totalling 93,667,406,290 bytes: ten release archives, an answer key, a readme and two checksum files [lindauer2020insider] |
| Time | timestamps start at epoch 1, 1-second resolution; the calendar "timeframe used is not disclosed" [kent2015lanl] | date-time strings in the incident files (section 7) [lindauer2020insider] |
| Labels | `redteam.txt.gz`: events "taken from the authentication data", usable "as ground truth of bad behavior" [kent2015lanl] | an answer key: 191 incident rows, each naming a user and a start and end, with five scenario descriptions [lindauer2020insider] |
| Licence | the page states a waiver of copyright and related rights, with a CC0 link [kent2015lanl] | the SEI page states none; the repository record and the archive's licence file disagree (see [Where the literature disagrees](#where-the-literature-disagrees)) |

Hand-computed illustration (not measured): LANL averages 1,648,275,307 / 58, about 28.4 million events per day (28,418,539.8 before rounding). The page names 12,425 users and 17,684 computers, 12,425 + 17,684 = 30,109. `ASSUMED:` users and computers are the entities and each is active in every window, so `W` per day is at most 30,109 before resolution; the page does not say whether its user count includes `$` and well-known accounts.

**Four open questions, answered from the pages.**
- *Does LANL carry email or web?* No: its five sources are authentication, process, DNS, flow and red team [kent2015lanl], so email and web come from the `[simulated]` dataset only.
- *Can users, hosts and service accounts be told apart in LANL?* In part. The page's example lines show names like `U147@DOM1`, `C625$@DOM1`, `SYSTEM@C653` and computers like `C625`; the pseudonymiser leaves "SYSTEM, Local Service" un-de-identified and de-identifies well-known administrator accounts [kent2015lanl]. The page states no rule that a `U` prefix means a human or that a `$` suffix means a machine, and no label for service accounts. So the separation is a **design decision** made here from naming and account class (section 6); typing from behaviour needs baselines, which need entities, so it is deferred to M4 (a pointer).
- *What do the red-team labels cover?* Only authentication-derived compromise events; the page gives no count, and the file lists a time, a user, a source and a destination computer [kent2015lanl]. They cannot label process, flow or DNS records directly.
- *Which identifiers can be linked?* All entities are "de-identified as a unified set across all the data elements (e.g. U1 is the same U1 in all of the data)", so authentication and process records join on the pseudonym (this module's reading). The five sources include no directory or HR table, so "one person with several identifiers" cannot be checked in LANL (own reasoning).

**What CERT adds and lacks.** It supplies the email, web, device and file integrations LANL lacks, each record carrying an identifier, a date-time string, a user and a PC [lindauer2020insider]; but its incident files show no service-account column, and the answer key lists insider incidents only (read from `answers.tar.bz2`) [lindauer2020insider]. The generator paper's abstract describes "the benefits and limitations of synthetic insider threat data, the meaning of realism in this context" [glasser2013bridging], hence the `[simulated]` tag.

> **Spine:** the primary spine is LANL's four event integrations plus its red-team file; CERT supplies email, web, device and file, tagged `[simulated]` at each use. The decision this section changes is which module may use which dataset.

> **Tradeoff (the ledger entry):** keeping real and simulated data apart costs a unified demonstration; accepted because a merged stream would be data engineered to fit a claim.

> **Alert budget:** LANL's counts give `W` a ceiling of 30,109 per day before resolution, under the assumption above; the real `W` after resolution is unknown and section 8 treats it as a quantity that resolution moves.

---

## What does a log line contain, and what does it leave out?

*Plain question: for a reader who has never opened a log, what is in each kind of record, and what would you wish were there?*

LANL's field lists, as the page prints them `[real]` [kent2015lanl]:

| Integration | Fields in a record | What the field list does not contain |
|---|---|---|
| Authentication | time, source user@domain, destination user@domain, source computer, destination computer, authentication type, logon type, orientation (LogOn and so on), success or failure | no address, no location, no device identity beyond the computer name |
| Process | time, user@domain, computer, process name, start or end | no command line, no parent process |
| Flow | time, duration, source computer, source port, destination computer, destination port, protocol, packet count, byte count | no payload, no application name |
| DNS | time, source computer, computer resolved | no query-name string and so no name length; the page calls a record "a likely network connection" |
| Red team | time, user@domain, source computer, destination computer | no technique, no outcome |

Missing values are written `?` (and are not zero or false) [kent2015lanl]. The sources are collected at different places: authentication at computers and domain controllers, flows at key routers, DNS at the internal DNS servers [kent2015lanl]; each integration therefore has its own vantage point (own reasoning), a point section 5 returns to.

> **Spine:** one authentication line is one fact about one logon attempt, not about intent: a `Batch` logon to `C625` as `U147@DOM1` (the worked example's first line) says what happened, not whether it was normal. The decision this section changes is which fields a feature may use.

> **Tradeoff (the ledger entry):** reading only the listed fields costs richer features that the real logs might have held; accepted because the course may claim only what the page says is there.

> **Alert budget:** none at this stage; a record is not an alert.

---

## What is an event, and what is an entity?

*Plain question: what is the smallest unit we store, and what are the things the rows are about?*

An **event** is one thing that happened at one moment, recorded by one integration. An **entity** is a user, a host or a service account: the thing a baseline describes. An **identifier** is the string an integration uses for an entity (`U147@DOM1`, `C625$@DOM1`, a mailbox address). The central point of the module is that **events carry identifiers, not entities**: a separate **identity map** says which entity each identifier denotes, and when.

```mermaid
flowchart LR
  A[raw line from an integration] --> B[normalised event row]
  B -->|actor_identifier, event_time, cut| C[ASOF join to identity map]
  I[identity map: identifier, entity_id, valid_from, known_from] --> C
  C --> D[event with entity_id]
  D --> E[entity-window feature row]
```

The normalised event table the course uses (a design; section 7 shows how time columns are used):

| Column | Meaning | Note |
|---|---|---|
| `event_id` | unique per event | `ASSUMED:` a hash of integration, file and line number; a reload finds the same id and keeps its first `ingest_time` |
| `event_time` | when it happened, as an absolute instant | from the source's own clock; for a flow, its start (`ASSUMED:`) |
| `ingest_time` | when our pipeline stored it | never overwritten; for the spine an `ASSUMED:` stand-in (section 7) |
| `integration`, `event_type` | which tool and which record kind | keeps provenance |
| `actor_identifier`, `target_identifier` | identifiers, not entities | authentication: source user and destination user; process: its user as actor; flow and DNS carry no user, so source and destination computer (`ASSUMED:` mapping) |
| `actor_host`, `target_host` | computer identifiers | may be the same |
| `action`, `outcome` | what and success, failure or unknown | unknown is NULL, never "failure" |
| `attrs` | source-specific remainder | so no information is thrown away; an unknown value is a NULL under its key |

Entities live in a second table (`entity_id`, `entity_type` in {user, host, service account}); the identity map links the two, for computers as for accounts.

> **Interview probe (Implement):** Write the columns of a normalised authentication event for the LANL line format, and say which column holds an unknown logon type and what you store in it. *Follow-up:* why is `outcome` allowed a value that is neither success nor failure?

> **Spine:** the same table holds LANL authentication, process, flow and DNS rows, one schema and four `integration` values. The decision this section changes is that identifiers stay identifiers until the identity map resolves them.

> **Stack at a glance:** DuckDB reads Parquet in `FROM`, by glob or by `read_parquet(...)`, reading only the needed columns (projection pushdown) and skipping parts by filter (filter pushdown), and writes it with `COPY ... TO ... (FORMAT parquet)` [duckdb2026parquet].

> **Tradeoff (the ledger entry):** a single event table with an `attrs` remainder costs strict typing of source-specific fields; accepted because forcing every field into a column loses provenance and invites false equality.

> **Alert budget:** schema choice sets no `N` by itself; `W` is fixed by how entities are formed (section 6 and section 8).

---

## Why is normalising more than renaming fields?

*Plain question: if every tool's record is mapped to the same columns, what could still be wrong?*

Renaming gives equal column names, not equal meanings. This is **integration skew** (F3). Four differences (sourced where cited):

1. **A row present for some accounts and absent for others.** The page says "failed authentication events are only included for users that had a successful authentication event somewhere within the data set" [kent2015lanl], without saying whether "users" means source or destination users. An account with no success anywhere has no failure rows, though the brute-force text, "High volume of failed logon attempts followed by a successful one" [mitre2026bruteforce], needs failures. Hand-computed illustration (not measured): an account with 500 failures and no success has 0 failure rows, like an account never attacked, so a failure count reads 0 and quiet where the attack was loudest. The rule also depends on a success anywhere, including one after the cut, so a feature built at the cut from rows kept this way is selected on a later outcome: an F2-type hazard (the page does not say how the rule was applied in time).
2. **A different vantage point** (section 3): a host can be active in one integration and invisible in another for reasons unrelated to behaviour (own reasoning).
3. **A different thing recorded under one name.** A DNS record "represents a likely network connection" [kent2015lanl]: a lookup is evidence of an intended connection, not a connection.
4. **A different time encoding**: section 7.

Unknown values need one rule: the page's `?` for a missing value (section 3) is stored as NULL, as is any unknown value in `outcome` or inside `attrs`. Turning it into 0 or "failure" invents a behaviour.

> **Interview probe (Derive):** A feature `failed_count` is computed from LANL authentication. Using the page's inclusion rule for failures, what value does it take for an account attacked 500 times that never succeeded, and why can the feature not tell it from an account never attacked? *Follow-up:* the rule depends on a success anywhere in the data set; which failure code is that when the feature is built at a cut?

> **Spine:** on the spine, this is the question "can I trust a zero?": a zero failed-logon count may mean nothing happened or that the source dropped the rows. The decision this section changes is which columns M2's features may read without a caveat.

> **Tradeoff (the ledger entry):** recording per-integration semantics (a note per column) costs a data dictionary to maintain; accepted because an unlisted difference is read as behaviour (F3).

> **Alert budget:** a feature that reads a dropped-row zero as calm costs missed alerts, not extra ones; the cost shows up in recall (M6, M7), not in `N`.

---

## Which identifiers are the same entity?

*Plain question: given two identifiers, are they one person, one machine, or two things?*

**Two ways to be wrong (F1).** *Fragmentation*: one entity appears as several, so each baseline is thin and each alerts on what the others know (the opening scene's three names). *Merging*: several appear as one, so the baseline is an average (the shared account).

**Real examples.** `SYSTEM@C653` is a well-known account on one computer [kent2015lanl]; keyed on the part before `@`, every computer's `SYSTEM` would merge into one entity, keyed on the whole string each stays its own. `C625$@DOM1` sits beside computer `C625` in the page's lines [kent2015lanl]; whether they are one entity is a rule the pipeline must decide and record.

**Types** (own design). An identifier's type comes from its name and account class: `U` names are users, `$` names and computer names are hosts, well-known accounts such as `SYSTEM@C653` are service accounts. A type only forbids merges: `C625$@DOM1` and `C625` are both hosts and may merge (a decision for the exercise's ADR); `SYSTEM@C653` never merges with host `C653` or another computer's `SYSTEM`, and its link to its computer is the attribute `target_host`.

**Where the method comes from.** Deciding whether two records denote the same thing from agreement on their recorded characteristics is **record linkage**. Fellegi and Sunter's model compares a pair, gives a vector of coded agreements and disagreements `γ`, and defines `m(γ)` and `u(γ)`, the probabilities of seeing `γ` for matched and for unmatched pairs; the decision is a **link**, a **non-link** or a **possible link**, with two error types fixed in advance [fellegi1969linkage]. Their setting is two files; here it is one stream (see Where the literature disagrees). A pair in the **possible link** bucket goes to a review queue, so an unsure pair is decided by a person and not by a coin flip, at a cost in analyst minutes (not priced here). This module sets no thresholds and computes no `m` or `u`.

**The rule set this module uses** (own design; the exercise asks you to write and defend yours). *Merge* only on a stable shared key (an employee number in a directory export). *Never merge*: well-known accounts, shared accounts, identifiers of different types. *Conflict*: two entities claiming one identifier at the same moment is out of scope for the join and goes to the review queue; a later claim by another entity is a new map row. *Rename*: adds a row for the new identifier and keeps the old. Every map row carries `valid_from` (when the mapping began to be true) and `known_from` (when the pipeline learned it); section 7 gives the lookup rule. A **shared account** (the five administrators) cannot be separated by the map alone: that needs a field the spine lacks, such as source address or session, so it is kept unmerged and flagged.

> **Interview probe (Defend):** Why not key entities on the user name, and why not on the whole identifier string? Use `SYSTEM@C653`. *Follow-up:* what does each choice do to `W` and so to `N`? And why is "possible link" worth a bucket, and what does it cost?

> **Spine:** LANL's pseudonyms are one unified set across sources (the page's statement), so a string is the same string in every source; whether `C625$@DOM1` and `C625` are related stays open, and F1 within LANL cannot be tested because no directory table exists. The decision this section changes is the identity-map table and its rules.

> **Tradeoff (the ledger entry):** a versioned identity map with a review bucket costs storage, a queue and a stricter merge threshold; accepted because an overwritten or over-eager merge corrupts every baseline built on it.

> **Alert budget:** resolution moves `W`: see section 8, where a population in which every person has three identifiers triples `W` and `N` at a fixed `q`, if every identifier is active every window.

---

## When did it happen, and what could we have known then?

*Plain question: for a row built at a given moment, which events was the pipeline allowed to see?*

Two clocks matter. **Event time** is "the time at which the event itself actually occurred" and **processing time** is when it is observed in the pipeline; the paper states "we make no assumptions about clock synchronization within a distributed system", and the skew between the two domains is "dynamically changing" [akidau2015dataflow]. This course calls processing time at the collector **ingest time** (its own name; the concept is cited under the paper's). Leakage is "the introduction of information about the data mining target that should not be legitimately available to mine from" [kaufman2012leakage]. **Time leakage (F2)** is the time-ordered case: a feature at `cut` that uses what could not have been known at `cut` (an unsupervised detector has no target, so this is the sense used).

**Where `ingest_time` comes from.** A static download has no collection timestamp, so neither spine dataset has an `ingest_time`; it is a pipeline column. For the spine it is an `ASSUMED:` stand-in: `event_time` plus an assumed delay per integration, with one trustworthy pipeline clock and each stored event usable at once. **Time conventions**, one per dataset, both `ASSUMED:`: LANL `time` 1 is second 0 of the dataset, `event_time = T0 + (time - 1)` seconds with `T0` an arbitrary midnight in UTC, so a day is 86,400 seconds and no calendar rhythm is real; CERT's date-time strings, which carry no offset, are read as UTC.

Four ways time goes wrong, each with a tiny case (all `Hand-computed illustration (not measured)`):

| Problem | Case | What goes wrong |
|---|---|---|
| Clock skew | Host A's clock runs 5 minutes fast, B's is exact. A logon on A truly at 09:58 is stamped 10:03; a logon on B at 10:00 is stamped 10:00 | stamped order is B then A; the sequence "A then B" is inverted |
| Time zone | `2026-12-14 08:00:00+05:30` loaded as a DuckDB `TIMESTAMP` becomes `08:00`; as an instant it is 02:30 UTC, so next to a correct UTC integration the event sits 5.5 hours later than it was | a logon can cross the day and night boundary |
| Late arrival | an event at 09:55 reaches the pipeline at 10:20; `cut` is 10:00 | counting by event time includes an event that did not exist for the system at 10:00 |
| Identity as of today | `jdoe` was employee E7 until March, then reassigned to E9; today's map applied to February events, or a mapping learned after `cut` applied to events before it | February events credited to E9 |

The DuckDB docs say "When strings with UTC offsets are passed to a WITHOUT TIME ZONE type, the offsets or time zone specifications are ignored", while a `TIMESTAMPTZ` stores an absolute instant [duckdb2026timestamp]. Store `event_time` as an instant.

**Three DuckDB moves.** Moves 1 and 3 answer the identity and late-arrival rows; move 2 answers a different trap, tie peers. Skew and time zone need only an instant (events on different hosts closer than the skew cannot be ordered). Each toy was run on `duckdb` 2.0.1; no output is shown.

*1. Resolve the entity as of the event and the cut*, with an as-of join, which "produces at most one match" per left row and finds "the value of a varying property at a specific point in time" [duckdb2026asof]. The inequality may be `>=`, `>`, `<=` or `<`, and further conditions must be equalities [duckdb2026from]. **The rule:** an identifier resolves to the map row with the latest `valid_from` at or before `event_time`, among rows with `known_from` at or before `cut`.

```sql
SELECT e.event_id, e.actor_identifier, m.entity_id
FROM events e
ASOF LEFT JOIN (SELECT * FROM identity_map
                WHERE known_from <= TIMESTAMP '2026-03-05 10:00:00') m
  ON e.actor_identifier = m.identifier AND e.event_time >= m.valid_from;
```

With `ASOF JOIN` (inner) a row with no match is dropped; `ASOF LEFT JOIN` keeps it with NULLs [duckdb2026asof]. Toy map: `jdoe` to E7 from 1 January (known 1 January), to E9 from 1 March (known 2 March). A February event resolves to E7; an event on 4 March resolves to E9 at a cut of 5 March but to E7 at a cut of 1 March 12:00, because the E9 row was not yet known. An identifier with no map row, `newguy`, is dropped by the inner join and kept by the left join: silent dropping is how an unresolved identity disappears from `W` (section 8).

*2. A trailing window that excludes the current moment and its ties.* `RANGE` frames take interval bounds [duckdb2026window]. The trap: "the `CURRENT ROW` boundary value (but not the `CURRENT ROW` in the `EXCLUDE` clause) means the current row and all its peers", and of the `EXCLUDE` options, `CURRENT ROW` excludes just that row but `GROUP` excludes the row "and all its 'peers'" [duckdb2026window]. The table `entity_loads` has one row per entity per load batch and is ordered by `ingest_time`, as the cut rule below requires:

```sql
SELECT entity_id, ingest_time,
       sum(n) OVER (PARTITION BY entity_id ORDER BY ingest_time
                    RANGE BETWEEN INTERVAL 7 DAYS PRECEDING AND CURRENT ROW
                    EXCLUDE GROUP) AS n_prior_7d
FROM entity_loads;
```

Hand-computed illustration (not measured): rows `(E1, Mar 1, n=5)`, `(E1, Mar 2, n=7)`, `(E1, Mar 2, n=9)`, the last two being batches with one `ingest_time`. `ASSUMED:` rows at one timestamp are not ordered among themselves, so a feature cannot use its tie peer. With `EXCLUDE CURRENT ROW` the first Mar 2 row sums 5 + 9 = 14, using its peer; with `EXCLUDE GROUP` it sums 5.

*3. A feature as the system knew it at the cut*: filter on `WHERE ingest_time <= cut`, not on `event_time <= cut`. The `cut` here is a literal timestamp in the query.

Hand-computed illustration (not measured): event A at 09:10 and B at 09:40 (both ingested before 10:00), C at 09:55 (ingested 10:20) and D at 10:05 (ingested 10:30); `cut` is 10:00. Filtering on `event_time` counts A, B and C: 3; on `ingest_time` counts A and B: 2. Training with the first and serving with the second is the leak.

> **Interview probe (Implement):** Write the query that gives, for each event, the entity its identifier denoted at `event_time` as known at `cut`, keeping events with no match. *Follow-up:* what changes if you use the inner `ASOF JOIN`, and what does that do to the entity count?

> **Interview probe (Defend):** A window feature uses `RANGE BETWEEN INTERVAL 7 DAYS PRECEDING AND CURRENT ROW EXCLUDE CURRENT ROW`. Name the leak and the one-word fix. *Follow-up:* training is built by `event_time <= cut` while production scores with what has arrived; why will offline results flatter the system, and what is the smallest change to the training query?

> **Interview probe (Derive):** An integration's timestamps carry `+05:30` and are loaded into a `TIMESTAMP` column. By how much and in which direction are events shifted when compared with a correct UTC integration? *Follow-up:* which DuckDB type avoids it?

> **Spine:** for LANL the calendar is withheld and time is seconds from 1, so the conventions above are `ASSUMED:` and any calendar rhythm is M2's problem, not a fact here [kent2015lanl]. The decision this section changes is the cut rule: features use `ingest_time`; the identity lookup compares `valid_from` with `event_time` and `known_from` with `cut`.

> **Tradeoff (the ledger entry):** the as-of discipline costs an identity map with history (`valid_from`, `known_from`) and two time columns on every event; accepted because a feature that sees the future flatters offline evaluation and fails in production (F2).

> **Alert budget:** F2 inflates offline precision and so hides the true `N` until deployment, where `N` and `C = N x t` are larger than the offline estimate (own reasoning; the budget model is M7's).

---

## What does an alert cost, and what does unresolved identity do?

*Plain question: how many alerts does a person have to read, and how does getting the entities wrong change that?*

This module only shows how entity resolution moves `W`; the budget model is M7's.

*Hand-computed illustration (not measured), values `ASSUMED:`.* 1,000 people, `q = 0.01` fixed whatever the entities, `t = 10` minutes, and every identifier scored in every window.
- Resolved (one identifier each): `W = 1,000`, `N = 0.01 x 1,000 = 10`, `C = 10 x 10 = 100` minutes.
- Fragmented, in a population where every person has `s = 3` identifiers: `W = 3 x 1,000 = 3,000`, `N = 0.01 x 3,000 = 30`, `C = 30 x 10 = 300` minutes.
- Merged (five of the people share one identifier): `W = 1,000 - 4 = 996`, `N = 0.01 x 996 = 9.96`, an expected count, not an integer.

Under these assumptions fragmentation triples `N` by construction, since `N = q x W`; an identifier active in few windows would add few. The opening scene's mechanism is different: thin baselines raise `q` itself, so its "three times" is not this arithmetic. Merging moves `N` by 4 in 1,000, so the dashboard barely shows it; its cost is recall, because the shared account's baseline is an average (own reasoning, not derived).

> **Interview probe (Derive):** With `W = 1,000`, `q = 0.01`, `t = 10` and the assumptions above, what happens to `N` and `C` when every person is split over `s` identifiers, and what when five people share one? Which of the two is visible on the dashboard? *Follow-up:* if two analysts give 240 minutes each, what is `k`, and at which `s` does the day's alert list stop fitting?

> **Spine:** LANL's counts give `W` a ceiling of 30,109 (section 2), but whether 12,425 users are 12,425 people is exactly F1. The decision this section changes is that `W` is reported after resolution, with the resolution rule named.

> **Tradeoff (the ledger entry):** reporting `W` after resolution costs a dependency of every alert count on the identity map; accepted because otherwise the budget is measured in identifiers rather than entities.

> **Alert budget:** this module's cost: a resolution error multiplies `N` by up to `s` at a fixed `q` when every identifier is active every window; `t = 10` minutes and `q = 0.01` are `ASSUMED:`. M7 owns the budget model.

---

## What does monitoring people constrain?

*Plain question: given that these rows are about people, what must the design avoid or provide?*

A design constraint, not a legal survey. Four sourced points, with one regulation as the example regime (read from a third-party republication, not the Official Journal):
- "Personal data" is "any information relating to an identified or identifiable natural person" [intersoftndpseudonym]; an identity map that links accounts to a person is such data (own reading).
- Personal data is to be "collected for specified, explicit and legitimate purposes", not further processed incompatibly with them, and "adequate, relevant and limited to what is necessary" [intersoftndminimisation].
- Member States may "by law or by collective agreements" set more specific rules for employee data [intersoftndemployment]; so the rules for monitoring employees differ by place and this course does not state them.
- Pseudonymisation is a recognised design tool: LANL de-identifies users, computers and processes as one consistent set across files [kent2015lanl]; its definition in the regulation begins "processing of personal data in such a manner that the personal data can no longer be attributed" [intersoftndpseudonym].

Design consequences (this course's choices, Unsupported): features carry `entity_id`, not names; the identity map is a separate, access-controlled table, read only to resolve an alert, each read logged; features use the minimum fields a baseline needs; retention is set per table.

> **Spine:** the spine datasets are treated as having no real person to protect (`ASSUMED:`; LANL is de-identified by its owners, CERT is simulated). The tension: the definition above covers data that can no longer be attributed without additional information, and whether the LANL release meets it is not judged here. The constraint is practised in the table design. The decision this section changes is where the identity map lives.

> **Tradeoff (the ledger entry):** separating names from features costs a join and an access path on every investigation; accepted because the baseline then never needs to hold who a person is.

> **Alert budget:** none; the constraint adds analyst steps (a controlled lookup) to `t`, which this module does not size.

---

## Worked example: two authentication lines through the schema

*A design on the spine, with the page's own lines. Dataset: LANL `[real]`. No number below is a result.*

Two of the page's example authentication lines [kent2015lanl] (fields as in section 3):

```
1,C625$@DOM1,U147@DOM1,C625,C625,Negotiate,Batch,LogOn,Success
1,C653$@DOM1,SYSTEM@C653,C653,C653,Negotiate,Service,LogOn,Success
```

| Raw field | Normalised column | Decision |
|---|---|---|
| `1` | `event_time` | relative second, calendar withheld; `T0 + (1 - 1)` seconds under the section 7 convention |
| `C625$@DOM1` | `actor_identifier` | identifier; `$` suffix typed `host` by a naming rule (own design, section 6) |
| `U147@DOM1` | `target_identifier` | typed `user`, by the example's naming (not a documented rule) |
| `C625`, `C625` | `actor_host`, `target_host` | local logon: same computer |
| `Batch` / `Service` | `attrs.logon_type` | kept; a candidate signal for service-like use, not a label |
| `Success` | `outcome` | success; `?` would be NULL |
| `SYSTEM@C653` | `target_identifier` | well-known account, typed service account: never merged with host `C653` or another computer's `SYSTEM` (section 6) |

Decisions this forces: the first line's actor is a `$` identifier typed host and its target a user, which is neither "a user logging in" nor "a machine acting alone"; the second line's target `SYSTEM@C653` is a service account tied to host `C653` through `target_host`, not merged into it. Whether the `U` names are people, and how many entities exist after resolution, is not answerable from the five sources.

---

## Design exercise

> *Paper-based. Think, then write.*

**Task.** For LANL authentication and one more integration of your choice (process, flow or DNS) `[real]`, write the **normalised event schema** and the **entity-resolution rule set**, and write one ADR for the rule you are least sure of.

1. For each integration, list its raw fields (from section 3), the normalised column each maps to, the type, and what a missing value (`?`) becomes. Add the two time columns, say where each comes from for the spine (section 7), and which one every feature filter uses.
2. Write the identity-map columns and the rules: which identifiers merge and on what key; which never merge (name at least three classes); what happens when an identifier changes entity, and when two entities claim it at once; what a rename does.
3. Choose one rule you are least sure of (for example whether `C625$@DOM1` merges with computer `C625`). Write an ADR: the decision, the alternatives, what would make you reverse it, and the number it changes (`W`, then `N`, from section 8) under an `ASSUMED:` population.
4. State what you will do with the unresolved: inner or left as-of join, and where the count of unresolved identifiers is reported.

**Why this exercise matters.** Every other module silently inherits the schema and the rule set. The ADR makes you name the cost of being wrong in each direction, one of which is invisible on the dashboard.

---

## Where the literature disagrees

- **CERT licence.** This module treats the licence as unresolved. The SEI page states no licence; the KiltHub record (read through the repository's API) gives "CC BY 4.0"; the `license.txt` inside `answers.tar.bz2` is an "End User Agreement" from ExactData, LLC under which "the End User is prohibited from publishing, distributing via the Internet or other public computer based information system, creating derivative works", with an exception for "reports and research papers" that "only incorporate the Licensed Products to the minimal extent necessary" [sei2016insider; lindauer2020insider]. The course reproduces no CERT record and describes only field roles and counts; reuse beyond that needs the owner's check.
- **LANL size.** The page says "approximately 12 gigabytes compressed across the five data elements" and lists files of 7.2 G, 2.2 G, 1.1 G, 177 M and 4.8 K [kent2015lanl]; those sum to about 10.68 GB (hand-computed). The page does not explain the 1.3 GB difference; neither is used as the dataset size.
- **ATT&CK wording.** T1078's description says the technique gains "Initial Access, Persistence, Privilege Escalation, or Defense Evasion" while its tactic field lists "Stealth, Persistence, Privilege Escalation, Initial Access", and the tactics page lists both TA0005 Stealth and TA0112 Defense Impairment [mitre2026validaccounts; mitre2026tactics]. The module uses the tactic field and does not use the name "Defense Evasion".
- **Record linkage on one stream.** Fellegi and Sunter state the problem as "recognizing those records in two files which represent identical persons, objects or events" [fellegi1969linkage]. This module applies the same decision structure inside one stream of identifiers; that is an adaptation, not the paper's setting.
- **Leakage and time.** The leakage paper defines leakage by the target ("information about the data mining target that should not be legitimately available") and not by time [kaufman2012leakage]. F2 is the time-ordered case, and for an unsupervised detector it means information arriving after the cut; the paper is cited for the definition only. Likewise "ingest time" is the course's name for the paper's "processing time" [akidau2015dataflow].

---

## Sources

### Primary papers

ATT&CK entries are technique pages of a knowledge base, not papers; the three GDPR entries are legal text read from a third-party republication.

- [A Theory for Record Linkage](https://doi.org/10.1080/01621459.1969.10501049) — Ivan P. Fellegi, Alan B. Sunter. *Journal of the American Statistical Association, vol. 64, 1969.*
  `fellegi1969linkage` · accessed: 2026-12-14 · owns: record linkage as a decision among link, non-link and possible link, with `m(γ)` and `u(γ)` (abstract read from the OpenAlex record; the full text is paywalled and was not read; the Crossref record gives the bibliographic fields)
- [The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost in Massive-Scale, Unbounded, Out-of-Order Data Processing](https://doi.org/10.14778/2824032.2824076) — Tyler Akidau, Robert Bradshaw, Craig Chambers, Slava Chernyak, Rafael J. Fernández-Moctezuma, Reuven Lax, Sam McVeety, Daniel Mills, Frances Perry, Eric Schmidt, Sam Whittle. *Proceedings of the VLDB Endowment, vol. 8, 2015.*
  `akidau2015dataflow` · accessed: 2026-12-14 · owns: event time versus processing time, no clock-synchronisation assumption, varying skew (section 1.3; full text read)
- [Leakage in data mining: Formulation, detection, and avoidance](https://doi.org/10.1145/2382577.2382579) — Shachar Kaufman, Saharon Rosset, Claudia Perlich, Ori Stitelman. *ACM Transactions on Knowledge Discovery from Data, vol. 6, 2012.*
  `kaufman2012leakage` · accessed: 2026-12-14 · owns: the definition of leakage as target information that should not be legitimately available (abstract read from the OpenAlex record; the ACM page returned 403)
- [Bridging the Gap: A Pragmatic Approach to Generating Insider Threat Data](https://doi.org/10.1109/SPW.2013.37) — Joshua Glasser, Brian Lindauer. *2013 IEEE Security and Privacy Workshops, 2013.*
  `glasser2013bridging` · accessed: 2026-12-14 · owns: synthetic insider-threat data and the meaning of realism (abstract read from the OpenAlex record; the Crossref record gives the bibliographic fields; the full text was not read)
- [ATT&CK Enterprise tactics](https://attack.mitre.org/tactics/enterprise/) — The MITRE Corporation. *MITRE ATT&CK, 2026 (content v20.1 as shown on the page).*
  `mitre2026tactics` · accessed: 2026-12-14 · owns: tactic names and IDs, including Stealth (TA0005) and Defense Impairment (TA0112), and the version shown
- [T1078 Valid Accounts](https://attack.mitre.org/techniques/T1078/) — The MITRE Corporation. *MITRE ATT&CK, version 3.0, last modified 12 May 2026.*
  `mitre2026validaccounts` · accessed: 2026-12-14 · owns: T1078, its tactics and detection analytics on logon patterns
- [T1110 Brute Force](https://attack.mitre.org/techniques/T1110/) — The MITRE Corporation. *MITRE ATT&CK, version 2.8, last modified 03 November 2026.*
  `mitre2026bruteforce` · accessed: 2026-12-14 · owns: T1110 and its detection analytic on failed logons then a success
- [T1021 Remote Services](https://attack.mitre.org/techniques/T1021/) — The MITRE Corporation. *MITRE ATT&CK, version 1.6, last modified 03 November 2026.*
  `mitre2026remoteservices` · accessed: 2026-12-14 · owns: T1021 (Lateral Movement) and its detection analytic
- [T1550 Use Alternate Authentication Material](https://attack.mitre.org/techniques/T1550/) — The MITRE Corporation. *MITRE ATT&CK, version 2.0, last modified 12 May 2026.*
  `mitre2026alternateauth` · accessed: 2026-12-14 · owns: T1550 (Lateral Movement) and its detection analytic on sessions without interactive logons
- [T1048 Exfiltration Over Alternative Protocol](https://attack.mitre.org/techniques/T1048/) — The MITRE Corporation. *MITRE ATT&CK, version 1.6, last modified 03 September 2026.*
  `mitre2026altprotocol` · accessed: 2026-12-14 · owns: T1048 (Exfiltration) and its detection analytic on outbound volume
- [T1567 Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/) — The MITRE Corporation. *MITRE ATT&CK, version 1.5, last modified 12 May 2026.*
  `mitre2026webservice` · accessed: 2026-12-14 · owns: T1567 (Exfiltration) and its detection analytic on outbound-to-inbound ratios
- [T1052 Exfiltration Over Physical Medium](https://attack.mitre.org/techniques/T1052/) — The MITRE Corporation. *MITRE ATT&CK, version 1.4, last modified 03 September 2026.*
  `mitre2026physicalmedium` · accessed: 2026-12-14 · owns: T1052 (Exfiltration) and its detection analytic on removable drives
- [T1071.004 Application Layer Protocol: DNS](https://attack.mitre.org/techniques/T1071/004/) — The MITRE Corporation. *MITRE ATT&CK, version 1.4, last modified 03 September 2026.*
  `mitre2026dns` · accessed: 2026-12-14 · owns: T1071.004 (Command and Control) and its analytic on DNS volume and subdomain length
- [Art. 4 GDPR, Definitions](https://gdpr-info.eu/art-4-gdpr/) — intersoft consulting services AG (operator of the republishing site, as the page states). *General Data Protection Regulation text, gdpr-info.eu, n.d.*
  `intersoftndpseudonym` · accessed: 2026-12-14 · owns: definitions of "personal data" and "pseudonymisation" (opening words only)
- [Art. 5 GDPR, Principles relating to processing of personal data](https://gdpr-info.eu/art-5-gdpr/) — intersoft consulting services AG. *General Data Protection Regulation text, gdpr-info.eu, n.d.*
  `intersoftndminimisation` · accessed: 2026-12-14 · owns: purpose limitation and data minimisation, Article 5(1)(b) and (c)
- [Art. 88 GDPR, Processing in the context of employment](https://gdpr-info.eu/art-88-gdpr/) — intersoft consulting services AG. *General Data Protection Regulation text, gdpr-info.eu, n.d.*
  `intersoftndemployment` · accessed: 2026-12-14 · owns: Member States may set more specific rules for employee data (opening words only)

### Datasets

- [Comprehensive, Multi-Source Cyber-Security Events](https://csr.lanl.gov/data/cyber1/) — Alexander D. Kent (as the page cites it; Los Alamos National Laboratory). *Los Alamos National Laboratory, 2015, DOI 10.17021/1179829.*
  `kent2015lanl` · accessed: 2026-12-14 · owns: LANL authentication, process, DNS, flow and red-team files, their field lists, counts, sizes, de-identification; `[real]`; licence: "To the extent possible under law, Los Alamos National Laboratory has waived all copyright and related or neighboring rights" (the page links the CC0 legal tool)
- [Insider Threat Test Dataset](https://doi.org/10.1184/R1/12841247.v1) — Brian Lindauer. *Carnegie Mellon University KiltHub repository, 2020, DOI 10.1184/R1/12841247.v1.*
  `lindauer2020insider` · accessed: 2026-12-14 · owns: CERT release files, sizes, the answer key's incident list and scenarios, record types, and the end user agreement; `[simulated]`; licence: "CC BY 4.0" on the repository record, an ExactData "End User Agreement" in the archive's `license.txt` (the KiltHub web page returned 403; the record was read through the figshare API and the answer key by downloading `answers.tar.bz2`)
- [Insider Threat Test Dataset](https://www.sei.cmu.edu/library/insider-threat-test-dataset/) — Software Engineering Institute. *Carnegie Mellon University, 2016 (page date November 28, 2016).*
  `sei2016insider` · accessed: 2026-12-14 · owns: the description of the CERT dataset as synthetic and of its answer key; `[simulated]`; licence: none stated on the page

### Docs

All DuckDB pages are the versioned `/docs/2.0/` path (the unversioned `stable` path redirected there on this date); they show the minor version "2.0" and no patch number. The `duckdb` package on PyPI listed 2.0.1 as the latest release, and the toy queries in section 7 were run on it.

- [ASOF Join](https://duckdb.org/docs/2.0/guides/sql_features/asof_join.html) — DuckDB Foundation. *DuckDB 2.0 documentation, guides, 2026.*
  `duckdb2026asof` · accessed: 2026-12-14 · owns: the as-of join, at most one match, inner versus left behaviour
- [FROM and JOIN Clauses](https://duckdb.org/docs/2.0/sql/query_syntax/from.html) — DuckDB Foundation. *DuckDB 2.0 documentation, SQL, 2026.*
  `duckdb2026from` · accessed: 2026-12-14 · owns: the as-of join's inequality operators; other conditions must be equalities
- [Window Functions](https://duckdb.org/docs/2.0/sql/functions/window_functions.html) — DuckDB Foundation. *DuckDB 2.0 documentation, SQL, 2026.*
  `duckdb2026window` · accessed: 2026-12-14 · owns: `RANGE` interval bounds, peers, the `EXCLUDE` options
- [Parquet Files](https://duckdb.org/docs/2.0/data/parquet/overview.html) — DuckDB Foundation. *DuckDB 2.0 documentation, data, 2026.*
  `duckdb2026parquet` · accessed: 2026-12-14 · owns: reading Parquet in `FROM` and by `read_parquet`, globbing, projection and filter pushdown, writing with `COPY`
- [Timestamp Types](https://duckdb.org/docs/2.0/sql/data_types/timestamp.html) — DuckDB Foundation. *DuckDB 2.0 documentation, SQL, 2026.*
  `duckdb2026timestamp` · accessed: 2026-12-14 · owns: `TIMESTAMP` versus `TIMESTAMPTZ`, offsets ignored for `TIMESTAMP` input strings

### Owned elsewhere

No keys exist for the modules this one points to; each is a pointer by name and carries no claim: M2 (feature families, baselines, F4 to F6, written in parallel), M3 (detectors), M4, M6 (time-split evaluation) and M7 (budget model).

The owner's own notes this module reuses (in-repo sources from other repositories; linked, not re-taught; not fetched in this run):
- [Feature-Eng](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/Feature-Eng/README.md), `Feature-Eng/README.md`: generic feature engineering, the reuse for M2's feature families.
- [handling-outliers.ipynb](https://github.com/akshayDev17/Machine-Learning-Concepts/blob/master/src/handling-outliers.ipynb), `handling-outliers.ipynb`: outliers versus errors, relevant to what a dropped or `?` value is.
- Pointers, not taught: `pyspark-coursework` (Spark scale-up) and `bigquery-sql-revision` (SQL window and as-of patterns).

### Unsupported — this module's own synthesis (no located source)

**`ASSUMED:` magnitudes and conventions.**
- Section 8: 1,000 people, `s = 3`, `q = 0.01` fixed, `t = 10` minutes, every identifier active every window; two analysts of 240 minutes, so `B = 480`, `k = 48`. Section 4: the `event_id` hash, a flow's `event_time` as its start, flow and DNS actors and targets as computers. Section 7: the stand-in `ingest_time` (event time plus an assumed per-integration delay, one pipeline clock), LANL time 1 as second 0 from an arbitrary midnight `T0` in UTC, CERT strings as UTC, rows at one timestamp unordered. Elsewhere: a window is one calendar day; users and computers are the entities, all active daily (section 2); the spine datasets have no person to protect (section 9).
- Invented toy values: the opening scene's numbers; the 5-minute skew and its two logon times; the late-arrival times 09:10 to 10:30; the toy identity map and its dates; the window rows 5, 7 and 9; five people on one identifier; 500 failures.
- Hand-computed from fetched figures: about 28.4 million events per day, 30,109 users and computers, 10.68 GB of listed files, and the toy sums; each recomputed in Python.

**Own reasoning stated without a located source.**
- The four-threat choice and the insider-misuse row reusing exfiltration techniques; the "integration that carries it" column is this course's mapping from field lists; that the DNS and exfiltration signals are untestable on LANL (no query name; one internal network).
- That most detection signals are sequences or ratios over a baseline; that each integration's vantage point creates blind spots.
- That an identity map linking accounts to people is personal data; the design consequences in section 9; the rule set of section 6 (including `valid_from`, `known_from` and the as-of lookup rule), the typing by name and account class, and that a shared account cannot be separated by the map alone.
- That the page's failure-inclusion rule leaves an account with no success without failure rows, and that conditioning on a later success is an F2-type hazard (inferences from the page's rule).
- That merging costs recall rather than alerts, and that thin baselines raise `q`; neither is derived.
- The entity naming: `U` names as users and `$` suffixes as hosts are readings of the page's example lines; that LANL has no directory table (from the five-source list).
- The `EXCLUDE GROUP` semantics, the as-of join with a `known_from` filter and the toy queries were checked by running them on `duckdb` 2.0.1.
- CERT per-release schema was not read; only the record types in the answer key.

---

**Verification note:** status written, not verified. Draft, simplification rules and Step 7 survey run in one pass (lean pipeline agreed with the course owner). Stack pages fetched: DuckDB 2.0 docs (ASOF Join guide, FROM and JOIN, Window Functions, Parquet Files, Timestamp Types), `duckdb` 2.0.1 from PyPI used to run the toy queries. Sources fetched this pass: 24 cited (4 papers, of which 1 in full text and 3 by abstract record; 9 ATT&CK pages; 3 GDPR pages; 3 dataset entries; 5 DuckDB pages). Keys: fellegi1969linkage, akidau2015dataflow, kaufman2012leakage, glasser2013bridging, mitre2026tactics, mitre2026validaccounts, mitre2026bruteforce, mitre2026remoteservices, mitre2026alternateauth, mitre2026altprotocol, mitre2026webservice, mitre2026physicalmedium, mitre2026dns, intersoftndpseudonym, intersoftndminimisation, intersoftndemployment, kent2015lanl, lindauer2020insider, sei2016insider, duckdb2026asof, duckdb2026from, duckdb2026window, duckdb2026parquet, duckdb2026timestamp. The SEI page was read through the fetch tool only (a direct request was rejected), so its three cited facts rest on that single read. Not fetched / deferred: the KiltHub web page (403; replaced by the figshare API record and the downloaded answer key), the ACM page for Kaufman et al. (403) and the Taylor and Francis and JSTOR pages for Fellegi and Sunter (403 and a load error), the official-journal GDPR text (EUR-Lex returned no content), and Kent's 2016 book chapter (bibliographic record only; its content was not needed because the dataset page carries every cited fact). Step 8: one memory-less verifier round run on the survey text (findings: 5 arithmetic, 14 skipped steps, 13 unstated assumptions, 12 inconsistencies, 8 ambiguities; 48 fixed in the text, 4 settled by a stated assumption, 0 rejected); fixes applied; the fixed text was NOT re-audited, so the module stays `written`, not `verified`. Residual risks: (1) `ingest_time`, the time conventions and the typing by name are assumed stand-ins for the static spine; (2) the `valid_from` and `known_from` lookup rule is this module's own design, checked only by toy queries on `duckdb` 2.0.1; (3) section 8's arithmetic holds only under a fixed `q` and every identifier active every window, and the thin-baseline mechanism and the recall cost of merging are asserted, not derived; (4) the F2-type reading of the failure-inclusion rule is an inference from one quoted sentence; (5) the rewritten text has not been read by a memory-less reader.

**Next module:** [M2 · Baselines and statistical detection](../02-baselines-statistical-detection/README.md): what is "normal" for one entity, and how far from it is too far?
