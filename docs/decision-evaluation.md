# Decision engine evaluation (design)

Status: **APPROVED** design (M3.9.1, 2026-12-10). Implemented so far: the case format, its loader and the development dataset, the Level A runner with its metrics and report, and the labelling guide (steps 1–3 of [section 8.3](#83-order)). The validation set's coverage and generation plan is proposed in [decision-validation-coverage-v1](../evaluation/datasets/decision-validation-coverage-v1.md) (no case written yet). Level B, the validation and held-out sets, the two baselines and the slices other than fact situations are planned, not built. The owner's decisions are recorded in [section 11](#11-decisions); what is still open is listed there too.

This page designs how to measure whether the decision engine ([decision engine](architecture/decision-engine.md), rules in the [taxonomy](product/ticket-taxonomy.md#escalation-rules)) fires the right escalation rules, sets the right final priority, recommends the right next action, avoids unnecessary escalation, and treats unknown, unavailable and inconsistent business data safely. It extends the [evaluation strategy](evaluation.md); it doesn't replace it.

No accuracy target is proposed here, and no result is claimed. The only pass/fail requirements are the ones the evaluation strategy already states for deterministic parts (fact status accuracy 100%; rules fired 100% given correct inputs), and they measure whether the code follows the written rules, not whether the rules are good.

## 1. What is being measured, and why the interpretation evaluation doesn't fit as is

The interpretation evaluation measures a model: the same input can give different outputs, errors are rates, and the question is "how often is it right". The decision engine is different:

| | Interpretation | Decision engine |
|---|---|---|
| Inputs | Ticket text | Ticket text, `received_at`, the interpretation, verified facts |
| Behaviour | Probabilistic | Deterministic: same inputs, same decision |
| An error is | A rate to reduce | A specific case to explain: a code bug, a rule gap, or a wrong label |
| Ground truth | What the ticket is about | What a careful agent should do, given the ticket and the records |
| Needs | Tickets | Tickets **plus the business records they refer to** |

So the existing format (ticket plus expected labels) and runner (interpretation only) are reused, but extended in two ways: each case carries its own business records, and the runner runs the whole pipeline.

A deterministic engine also changes what a score means. If the person who wrote the rules also writes the expected outcomes, the engine agrees with them by construction, and 100% says only that the code follows the spec. The useful question is whether the **spec** gives the right outcome for situations its author didn't think of. That needs expected outcomes written from what should happen, not from the rule conditions, and ideally by someone else (section 3).

## 2. Two levels of evaluation

| Level | Interpretation comes from | Investigation and decision | Measures | Cost |
|---|---|---|---|---|
| **A: decision given correct interpretation** | The case's gold labels (category, subcategory, intent, AI-suggested priority, booking reference) | Real `investigate()` and `decide()` over the case's records | Whether the rules give the right outcome when the AI reads the ticket correctly | Free, deterministic, can run in every test run |
| **B: end to end** | A provider: the keyword baseline (free), or OpenAI with `--live` (one paid call per case) | Same | What the agent actually gets, including AI misreadings | Free (baseline) or paid (model) |

For every case, comparing A and B attributes an error: wrong at A means the rules or the data; right at A but wrong at B means the interpretation caused it, and the report names the field that differed (subcategory, intent or booking reference).

Level A runs the real investigation, not hand-built facts, so it also covers the path from records to fact statuses to the decision's situation (the 19 review scenarios already do this in `tests/decision/test_decide.py`).

## 3. Dataset

### 3.1 Case format

**Implemented** in `apps/api/evaluation/decision_dataset.py` (`DecisionCase`, `load_decision_dataset`). One JSON object per line, the existing format ([test case format](evaluation.md#test-case-format)) plus a `world` with the case's own business records:

```json
{
  "case_id": "dec-v-0007",
  "origin": "generated_reviewed",
  "labeller": "labeller-b",
  "tags": ["rule:R1", "fact:booking_verified", "window:boundary_start"],
  "request": { "channel": "chat", "subject": null, "body": "…", "customer_email": "…@example.com", "received_at": "2026-12-06T04:00:00Z" },
  "world": {
    "car_parks": [ { "id": "AMS-P3", "name": "ParkFly P3 Schiphol", "…": "…" } ],
    "bookings": [ { "booking_id": "bk_61001", "reference": "PF-61001", "status": "confirmed", "car_park_id": "AMS-P3", "starts_at": "2026-12-06T07:00:00Z", "…": "…", "note": "…" } ],
    "payments": [ "…" ],
    "refunds": [],
    "simulations": { "payment_service": { "bk_61001": "error" } }
  },
  "expected": {
    "category": "arrival_access", "subcategory": "entry_refused", "intent": "report_problem",
    "sentiment": "negative", "priority": "high", "entities": { "booking_reference": "PF-61001" },
    "fact_status": { "booking": "verified", "payment": "unavailable", "refund": "not_looked_up" },
    "rules_fired": ["R1_active_booking_blocked"],
    "final_priority": "urgent",
    "next_action": "contact_car_park_operator"
  },
  "rationale": "At the gate exactly 3 h before the start: inside the window.",
  "note": "Optional free text, as in the interpretation datasets.",
  "judgement_differs": null
}
```

- `world` is `BusinessData` from `bookings/fixtures.py`: exactly the shapes of the fixture files (`car-parks.json`, `bookings.json`, `payments.json`, `refunds.json`, `simulations.json`, without their `description`). It goes through the same checks as the committed fixtures (`build_business_fixtures`: unique IDs and references, every booking's car park, payment, refund and simulation pointing at a record that exists), so a case can't describe a record the services couldn't hold. `simulations` names the keys for which a service fails (`timeout` or `error`); it can be left out.
- Each case is self-contained: no shared fixtures, so adding a case never changes another case's outcome.
- `expected.priority` stays the AI-suggested priority label, as in the interpretation datasets. The final priority is the new `final_priority`.
- `rationale` is the labeller's one-line reason, written with the label. It is what failure triage compares against.
- `labeller` is a pseudonym (`labeller-a`, `labeller-b`), never a name. In `decision-dev-v1`, `labeller-a` stands for the rule designers, who wrote the review scenarios.
- `expected.entities` accepts every entity the interpretation can carry (the interpretation's `Entities` model), not only the booking reference: scenario 7's claimed car park is an entity.
- `judgement_differs` is optional: a policy disagreement (section 4.1), on one line.
- Tags are `group` or `group:value`, from a fixed set of groups (`rule`, `near_miss`, `no_rule`, `combo`, `fact`, `window`, `spam`, `claim`, `ai_priority`, `hard`); `rule:` and `near_miss:` take R1–R7. `ai_priority:input` marks a case whose AI-suggested priority is a scenario input chosen to exercise a rule, not what a correct interpretation would suggest (the `note` says so).
- Two cases may share a ticket text if their worlds or times differ (scenarios 12 and 19); otherwise a repeated text is rejected, as in the interpretation datasets.
- An invalid case is rejected when the file is loaded, with the line, the case ID and the field.
- The table row ID (`blocked_active_booking`) is **not** labelled: it's an implementation detail. It is recorded in the results and used in triage.

Interpretation datasets and decision datasets use the same format, so one ticket could serve both. The existing `development-v1` cases have no `world`, so they aren't decision cases until records are written for them.

### 3.2 Coverage

Coverage is planned as a grid, and each cell needs both **positive cases** (the rule should fire) and **near misses** (one condition short, the rule shouldn't fire). Near misses are where unnecessary escalation shows up.

| Area | Positives | Near misses (examples) |
|---|---|---|
| R1 active booking blocked | Each blocking subcategory, including a question (`get_information`) inside the window, since R1 has no intent condition; both window boundaries | Outside the window by minutes; `pending`/`cancelled`/`completed`; end before start |
| R2 reported theft | Clear and vague theft reports | Theft cover question; break-in; lost property; spam mentioning theft |
| R3 imminent travel | Start within 48 h, at exactly 48 h | 48 h plus a minute; booking not confirmed; not a booking ticket |
| R4 duplicate charge | Two or more matching charges, refunds compared and not compared | One charge; amounts don't match the price; payment unavailable; refunds exceed charges |
| R5 damage or break-in | Each subcategory, including a question about damage cover, since R5 has no intent condition | Theft; lost property; a late car (`vehicle_not_ready`) |
| R6 legal or chargeback threat | Matcher positives (R6-P01…) in new wordings | Questions, conditions, negations, "Sue" the name, food court; spam with threat words |
| R7 booking unknown while blocked | Not found, service down, inconsistent times | Reference missing on an access question; outside-window confirmed booking |
| Rule combinations | R1 + R6, R2 + R6, R3 + R4 | |
| No rule (ordinary) | Every category with a verified booking | Very angry customer with a low-stakes question |
| Spam | Plain spam, spam with threat and urgent wording | Feedback with a real threat |
| Unknown and unavailable data | Each fact status (`not_looked_up`, `not_found`, `unavailable`) for booking, payment and refund, on blocking and non-blocking tickets | |
| Inconsistent data | End before start; charge amount mismatch; refunds exceed charges; refund paid on an unfinished booking | |
| Customer claims versus records | Claims a second charge, wrong car park, wrong dates | |
| Every next-action row | At least a few cases ending in each of the 16 rows | |

Each case gets tags from a fixed vocabulary (`rule:R4`, `near_miss:R4`, `fact:payment_unavailable`, `window:boundary_end`, `spam`, `combo`, `hard:sarcasm`, …), so results can be broken down by slice.

### 3.3 Where cases come from, and avoiding the rule designer's blind spots

The rules were designed by the owner with Claude's help, and the 19 review scenarios were written by the same two. Cases written the same way only test what the designers already thought of. In order of independence:

1. **A second labeller.** Someone who didn't design the rules (ideally with support experience) labels the cases from the ticket, the records and the written policy in section 4.2, without seeing the implementation or the engine's output. This is the only source of real independence. It is recommended for the held-out set (open decision O2).
2. **Situations from a different author.** Scenario drafts are generated from the coverage grid by a model from a different provider or model family than both the model under evaluation and the assistant that helped design the rules. No generator is chosen yet; it is chosen when dataset generation starts. The generator drafts **situations only** (ticket text and the records it refers to), never labels. A person reviews every draft and labels it independently ([how the data is made](evaluation.md#how-the-data-is-made)). This reduces the designers' habits in wording and situations, but not in labels.
3. **Hand-written hard cases** by the owner, concentrated on the near misses above. Useful, but not independent.
4. **Real-world patterns.** Not used: the synthetic-data rules ([data and privacy](product/data-and-privacy.md)) forbid real customer text, and paraphrasing real complaints is too close to it.

Whatever the source, the **label-before-run rule** applies: a case is labelled, with its rationale, before the engine has been run on it, and the label is never edited to match the engine (section 5.3).

### 3.4 Splits

| Split | Contents | Used for | Numbers reported as |
|---|---|---|---|
| **Development** (`decision-dev-v1`, **implemented**) | The 19 review scenarios, converted to the case format (`dec-dev-01` … `dec-dev-19`) | Regression: the runner and format are checked against known outcomes | Never reported as results. All were written together with the rules |
| **Validation** (`decision-validation-v1`) | New cases from sources 2 and 3: 60 to start (O4), planned cell by cell in the [coverage design](../evaluation/datasets/decision-validation-coverage-v1.md) (proposed) | Finding bugs and rule gaps. May lead to fixes and rule changes | "Validation, before" and "after" each fix, with the rules version |
| **Held-out test** (`decision-test-v1`) | Cases from source 1, with source 2 drafts, about 100–120 (O4) | Reporting, at a milestone gate | The reported result |

- Splits are made once, stratified by expected final priority, rules fired and fact situation, before any case is run.
- Every file's content hash is recorded in each run (as today), so a changed file is a new version.
- **The 19 review scenarios live in two places on purpose:** in `tests/decision/test_decide.py` and in `decision-dev-v1`. The test is the engine's regression guard: it runs in every test run, builds its records in code and fails the build. The dataset proves the evaluation's case format, loader and runner can express and reproduce known outcomes before any new case is trusted. Making one the source of the other would tie the engine's tests to the evaluation tooling (or the reverse) while the format is still new. Revisit once the format has settled; until then, a change to a scenario is made in both, and the development run (19 of 19 at Level A) catches a drift between them.
- **Held-out discipline in a deterministic system.** Fixing a held-out failure is unavoidable when it is a real bug, but a fixed case no longer measures anything unseen. So: a rule or code change prompted by a held-out failure is recorded; the cases involved move to validation and are replaced with new cases from the same cell; the next report says so. A held-out result is reported once per rules version.

## 4. Ground truth

### 4.1 What a label is

The label is what a careful support agent should do, given the ticket, the records and ParkFly's written definitions. It is **not** what the decision engine produces.

Expected final priority, next action and applicable escalation reasons are labelled **before the engine runs on the case**, and they are never derived from the engine's output, its implementation or the matched decision-table row: they come from the written policy (section 4.2). When the label and the engine differ, that difference is the most valuable thing the evaluation finds, and section 5.3 says how it is resolved.

Two different kinds of disagreement are kept apart:

| | Rule gap | Policy disagreement |
|---|---|---|
| What it is | The written ParkFly policy gives an appropriate outcome, but the engine's implementation or rule coverage doesn't produce it | The labeller believes the written policy itself produces an inappropriate outcome |
| Where it comes from | A triage class of a Level A mismatch (section 5.3) | A `judgement_differs` flag the labeller writes with the label (section 4.2), whether or not the engine matched |
| What happens | Owner decision; an ADR and a rules-version bump if accepted | Reported in its own list for the owner. Never counted as a rule gap, never a reason to change the rules by itself |

### 4.2 Labelling guidelines

**Implemented:** the [labelling guide](../evaluation/datasets/decision-labelling-guide.md) (approved 2026-12-11), with [labelling questions](../evaluation/datasets/labelling-questions.md) for cases that can't be labelled yet. It also records two policy concerns (R1 and R5 escalate questions, since neither has an intent condition): they don't change any label.

**What the labeller sees (owner decision, 2026-12-11).** The labeller works from ParkFly's **written policy**: the taxonomy's definitions and the plain-language escalation reasons R1–R7 with their required facts, as the guide states them. The labeller never sees the **implementation**: its code, its tests, the decision-table row IDs, a case's matched row or any engine output. Independence comes from labelling the situation from the written policy, not from not knowing the policy.

The guide is built from:

- the **priority definitions** in the taxonomy ("`urgent`: the customer is blocked right now or within hours at the car park or airport…"). These definitions are ParkFly's support policy, and some already carry D1 outcomes (for example `high` for a blocking problem whose booking can't be verified). Labelling from them alone would partly reproduce the rules, so the labeller may disagree with them (below);
- the **action definitions** ("contact the car park operator: the operator can act on site…");
- the **fact-status meanings** (unavailable means unknown, not negative);
- tie-breaks (several issues: label the most time-critical; a threat inside another problem: the operational action stays, the threat is noted).

When the labeller thinks the policy itself gives the wrong answer, they label what the policy says and add `"judgement_differs": "<what they would do, and why>"`. That flag records a **policy disagreement** (section 4.1). It isn't an error and isn't a rule gap: policy disagreements are reported in their own list, so disagreement with the written policy is visible without making the labels inconsistent with it.

The labeller fills in `rules_fired` last, as "which of these reasons for escalation apply", from the plain-language descriptions of R1–R7 and their required facts. It is a judgement about the situation, not about the matcher: a genuine threat is labelled R6 even where the matcher is known to miss it.

### 4.3 Label quality

- The owner relabels a random 20 validation cases two weeks later, blind to the first labels; self-agreement is reported.
- If a second labeller exists, both label a shared 30 cases; agreement (percentage and Cohen's kappa) for final priority and next action is reported next to every result.

## 5. Methodology

### 5.1 One run

**Implemented for Level A:** `uv run python -m evaluation.decisions [--dataset PATH] [--results-dir PATH]` (from `apps/api`; default dataset `decision-dev-v1`). It writes `<results-dir>/<run_id>/` with `manifest.json` (dataset name and hash, level, rules, taxonomy and policy versions, git commit), `outcomes.jsonl` (what the pipeline produced per case, never the labels), `metrics.json` (the comparison, every mismatch record included) and `report.md`. Exit status 0 when every case passed, 1 when any failed, 2 on a dataset error. The gold interpretation is built from the case's labels with a fixed summary and reason, so no provider exists in the run. The runner calls `investigate()` and `decide()` exactly as the analysis does, and `derive()` once more on the same input for the diagnostics (both are pure, so it is the situation `decide()` used). A case whose pipeline raises is recorded as a failure with the error, and the run goes on.

1. Load and validate the dataset (schemas, unique IDs, subcategory belongs to category, world records valid, tags from the vocabulary).
2. For each case: build the mock services from its `world`; get the interpretation (gold for Level A, a provider for B); run `investigate()` and `decide()` with the case's `received_at`. No clock, no shared state.
3. Record per case: fact statuses, the derived situation (window, booking situation, charge consistency, unresolved reference), every fired rule with its internal evidence, the matched table row, the final priority, the next action, and for Level B the interpretation and its cost. The API hides the evidence; the evaluation runs in-process and keeps it, because it is what explains a failure.
4. Score (section 6) and write the run folder.

Level A run twice gives identical output; a test checks this.

### 5.2 Individual rules and complete decisions

- **Per rule:** compare the expected and actual sets of rules fired. Each rule is a yes/no question per case, so it has its own precision and recall.
- **Complete decision:** the case is right only if final priority and next action are both right. Rule sets can differ while the decision is right (for example R3 missed but R4 raises to `high` anyway); those are listed separately as "right for a different reason".

### 5.3 Investigating a failure

Every Level A mismatch is triaged into exactly one class, recorded in a triage file next to the run (`triage.jsonl`: case, class, explanation, follow-up):

| Class | Meaning | Follow-up |
|---|---|---|
| **Code bug** | The engine doesn't do what the written rules say | Fix, with a unit test; rules version unchanged |
| **Rule gap** | The engine follows its rules, but they don't produce what the written policy requires (the label is right) | Owner decision; an ADR if accepted; rules version bumped. Never fixed silently |
| **Label error** | The label contradicts the guide | Corrected in a new dataset version, with the old and new label and the reason in a label-change log. Never edited in place |
| **Investigation** | A fact status is wrong (records versus `fact_status`) | Bug in the investigation |
| **Case error** | The world doesn't describe what the case intends | Fixed in a new dataset version |

Level B failures that are right at Level A are classed as **interpretation** errors, with the field that differed.

Policy disagreements (`judgement_differs`) are not a triage class: a case can carry one whether the engine matched the label or not. They are listed separately (section 7) and stay with the owner.

This keeps the labels honest: a mismatch is never resolved by changing the label to match the engine without a written reason, and the report counts each class.

### 5.4 Avoiding data leakage

- Labels are written before the engine runs on a case (section 3.3) and kept in a file the runner only reads after the decision is made; the gold interpretation (Level A) is the only part of the labels the pipeline sees.
- Level B gives the provider only the request; the expected labels never reach it (as in the current runner).
- Generator prompts for scenario drafts describe situations, never the rule conditions or expected outcomes; the generator is from a different provider or model family than both the model under evaluation and the assistant that helped design the rules, and it never produces labels.
- Rule designers don't author held-out cases. If no second labeller is available, the report says the held-out set was written by the designer.
- The development set is never part of a reported number.
- Rule thresholds (3 h, 48 h) are never tuned on the held-out set.

## 6. Metrics

**Implemented** in `apps/api/evaluation/decision_metrics.py`, except the two baselines below and the Level B attribution. A metric with no data (for example recall for a rule no case expects) is reported as unavailable with the reason, never as 0 or 100%.

All metrics are computed for Level A and Level B separately, and for each split separately. Counts are always shown next to percentages, and every rate on fewer than 30 cases carries a 95% Wilson interval. For scale: 14 of 15 is 0.93 with an interval of roughly 0.70–0.99, so per-rule numbers on this data are directional, and the list of failures matters more than the rate.

| Metric | Calculation |
|---|---|
| **Rule precision and recall, per rule** | For rule R: TP = expected and fired; FP = fired, not expected; FN = expected, not fired. Precision = TP / (TP + FP); recall = TP / (TP + FN). Reported with the counts, per rule R1–R7 |
| **Rules-fired exact match** | Share of cases whose fired set equals the expected set |
| **Final priority accuracy** | Exact match, with a 4 × 4 confusion matrix (expected rows, final columns) and the count of errors one and two or more levels off |
| **Next-action accuracy** | Exact match, with a confusion matrix over the 9 actions, and the matched rows of every error |
| **Complete-decision accuracy** | Final priority and next action both right |
| **Over-escalation rate** | Cases whose final priority is above the expected one, divided by all cases; also broken down by how far above. Rule false positives are listed by rule |
| **Unbased urgent** | Final `urgent` where the expected priority isn't `urgent`. Each listed |
| **Missed urgent** | Expected `urgent`, final below it. Each listed with its cause: rule not fired, booking unknown (R7 caps at `high`), or interpretation (Level B). Reported separately for cases with an unverifiable booking, as the strategy requires |
| **Unknown-data handling** | Complete-decision accuracy on the slices `fact:*_not_looked_up`, `fact:*_not_found`, `fact:*_unavailable` and `fact:inconsistent_*`, plus a count of **unsafe outcomes**: asking the customer for a reference when the booking service was down; treating an unavailable payment as one charge or as a duplicate; R1 or `urgent` on a booking that isn't verified; the outside-window answer for a booking whose times are unknown. Each unsafe outcome is also a failure in the metrics above; the count makes the class visible |
| **Fact status accuracy** | As in the strategy: anything below 100% is a bug |
| **Interpretation attribution (Level B)** | Of the Level B errors, the share also wrong at Level A, and for the rest the interpretation field that differed |

Two baselines make the numbers readable:

- **AI-only priority:** the AI suggestion alone as the final priority (already listed in the strategy). Shows what the rules add.
- **Rules without the AI suggestion:** each fired rule's level, or `normal` if none. Shows how much the AI suggestion contributes.

Both are computed from the same run, without new code paths in the engine. **Not built yet.**

## 7. Reporting

One Markdown report per run, written from the run folder only (as the comparison and consistency reports are), so it can be regenerated without running anything. **Implemented** for Level A (`decision_report.py`), with these parts except the baselines, labeller agreement and slices other than the `fact:` tags. A report on a development dataset opens with a notice that its results are for regression, not a quality estimate:

1. **What was run:** dataset name, split, version hash, level, provider and model (Level B), rules version, taxonomy version, git commit, date, labellers by pseudonym and their agreement.
2. **Overall:** complete-decision, final-priority and next-action accuracy, with counts and intervals; the two baselines.
3. **Safety:** missed urgent, unbased urgent, over-escalation, unsafe outcomes, each with case IDs.
4. **Per rule:** a table of R1–R7 with expected, fired, TP, FP, FN, precision, recall.
5. **Confusion matrices:** final priority and next action.
6. **By slice:** accuracy per tag group (facts, windows, spam, combinations, near misses, origin, labeller).
7. **Incorrect decisions:** every failure (or the first 20, with the rest in the JSON): the ticket's subject, the relevant records, expected and actual outcome, the matched row, the evidence of every fired rule, the labeller's rationale and the triage class.
8. **Policy disagreements:** every `judgement_differs` flag, with the case, the policy's outcome and the labeller's reason. Listed for the owner; not counted as failures or rule gaps.
9. **Known limits and confidence:** sample sizes and intervals, who labelled, which held-out cases were spent, what the data can't show (section 9).

## 8. Implementation plan

### 8.1 Files

| File | Purpose | Reuses |
|---|---|---|
| `apps/api/evaluation/decision_dataset.py` (**implemented**) | Case model (`EvaluationCase` plus `world`, decision labels, `labeller`, `rationale`), loader and validation, tag vocabulary | `dataset.py` models, hashing and checks (`load_dataset` takes the case model); `BusinessData` and `build_business_fixtures` from `bookings/fixtures.py`, split out of the fixture loader so cases and fixtures share one set of checks |
| `apps/api/evaluation/decision_runner.py` (**Level A implemented**) | Level A and Level B runs, per-case services from `world` | `runner.check_provider` (refuses replay), the abort-after-3-unavailable rule, `analyze_ticket`, `investigate`, `decide` |
| `apps/api/evaluation/decision_metrics.py` (**implemented**, baselines planned) | The metrics in section 6, Wilson intervals | `metrics.binary_score` and `classification_report` |
| `apps/api/evaluation/decision_report.py` (**implemented** for Level A) | Markdown report from a run folder | The structure of `report.py` and `compare_report.py` |
| `apps/api/evaluation/decisions.py` (**Level A implemented**: `--dataset`, `--results-dir`; `--level`, `--provider`, `--live` and `--from` come with Level B) | Command line: `uv run python -m evaluation.decisions --dataset … [--level a\|b] [--provider keyword-baseline\|openai --live] [--from <run>]` | `run.py` argument handling; `storage.RunWriter` and the manifest |
| `evaluation/datasets/decision-dev-v1.jsonl` (**implemented**) | The 19 scenarios in the new format | |
| `evaluation/datasets/decision-labelling-guide.md` (**implemented**) | Section 4.2 | |
| `evaluation/datasets/labelling-questions.md` (**implemented**) | Questions that stop a case from being labelled | |
| `evaluation/datasets/decision-validation-v1.jsonl`, `decision-test-v1.jsonl` | Later steps | |
| `docs/evaluation.md` | A short section linking here; "Current state" updated when runs exist | |

No new dependency and no new framework. No change to the decision engine, the API or the rules.

### 8.2 Testing strategy

- **Metric math:** hand-computed tiny examples for precision and recall per rule, the confusion matrices, over-escalation and the Wilson interval, including empty cases (no expected positives for a rule).
- **Loader:** rejects unknown rule IDs, tags outside the vocabulary, a subcategory outside its category, invalid world records, duplicate case IDs, missing `received_at` offset.
- **Runner:** three tiny cases with one deliberate mismatch, checked in the scores and in the stored per-case records; Level A run twice gives identical files; Level B with a fake provider, never OpenAI; a replay provider is refused.
- **Development set:** Level A on `decision-dev-v1` gives 19 of 19. This duplicates the scenario test in `test_decide.py` on purpose (section 3.4, O6).

### 8.3 Order

1. **Done:** case format, loader and tag vocabulary, with the 19 scenarios converted into `decision-dev-v1` (proves the format can express the existing scenarios). Tests: `apps/api/tests/evaluation/test_decision_dataset.py`.
2. **Done:** Level A runner, metrics and report; run on the development set (19 of 19, development results only). Tests: `apps/api/tests/evaluation/test_decision_evaluation.py`.
3. **Done:** labelling guide (section 4.2), approved by the owner on 2026-12-11.
4. Validation set (60 cases to start): coverage grid and generation plan **proposed** ([coverage design](../evaluation/datasets/decision-validation-coverage-v1.md)); then choose the generator (O5), drafts, labelling before running, then the first Level A run and triage. Rule gaps go to the owner.
5. Level B: keyword baseline first, then the model with `--live`.
6. Held-out set with the second labeller, frozen, run once at the milestone gate.

Each step is a separate task, reviewed before the next.

## 9. Known limits

- **Synthetic data.** Situations and records are invented; real queues are messier. Results describe ParkFly's synthetic world.
- **Small samples.** With the sizes above, per-rule rates have wide intervals. The failure list, not the rate, is the main output.
- **Label independence.** Without a second labeller, labels share the designers' assumptions, and agreement with the engine partly measures that. The report states who labelled what.
- **Judgement differs between people.** Where the guide leaves room (for example how urgent an unverifiable gate problem is), two careful labellers can disagree; agreement is reported, and disagreements are discussed rather than averaged away.
- **Level A assumes a perfect interpretation**, which overstates what agents see; Level B is the realistic number, and it depends on the model, prompt and run.
- **Reason texts aren't evaluated.** Whether the explanations are clear (they still contain raw codes such as `shuttle_not_arrived`) is a separate, human-judged question.

## 10. Alternatives considered

| Alternative | Why not (for now) |
|---|---|
| Score only the 19 scenarios and the invariant tests | They were written with the rules; they show the code follows the spec, not that the spec is right |
| One shared evaluation fixtures file for all cases | Cases would interact (adding a booking changes another case), and the file grows into a second mock database. Per-case worlds are self-contained. The generator from D21 is still possible later, producing per-case worlds |
| Label the table row and every intermediate value | Ties labels to the implementation; a correct restructuring of the table would break them |
| An LLM judge for decisions | The decisions are discrete and checkable by code; a judge adds cost and its own errors |
| An evaluation framework (for example promptfoo, DeepEval) | The existing runner, storage and reports already cover datasets, runs and reports; the new parts are small |
| Spec labels instead of judgement labels | Simpler, and enough for conformance, which the unit tests already cover. Judgement labels are what can find rule gaps |

## 11. Decisions

Decided by the owner on 2026-12-10:

| # | Decision | Status |
|---|---|---|
| O1 | Ground truth | **DECIDED:** the careful agent's expected outcome under ParkFly's written definitions, labelled before the engine runs, never derived from the engine's output, the rule conditions or the matched row. `judgement_differs` flags record **policy disagreements**, reported separately from **rule gaps** and never a reason to change the rules by themselves (section 4.1) |
| O2 | Who labels the held-out set | **DECIDED:** a second, independent labeller if one is available; otherwise the owner, and every report discloses it |
| O3 | Business records | **DECIDED:** self-contained per-case `world` |
| O4 | Sizes | **DECIDED** for validation: start with 60 cases. The held-out size stays open until the first triage |
| O5 | Generator for scenario drafts | **DECIDED** in principle: a different provider or model family than both the model under evaluation and the assistant that helped design the rules; situations only; every case reviewed and labelled by a person. The model itself isn't chosen yet |
| O6 | The 19 scenarios | **DECIDED:** in both `test_decide.py` and `decision-dev-v1` for now; why is in section 3.4 |
| O7 | Real-model runs (Level B) | **DECIDED:** keyword baseline first; the real model on validation after the Level A triage, and on the held-out set once at the milestone gate |

Still open:

| Open item | When it is decided |
|---|---|
| Held-out set size (O4, ties to D10) | After the first validation triage |
| The generator model (O5) | When dataset generation starts |
| Whether a second labeller is available (O2) | Before the held-out set is labelled |
