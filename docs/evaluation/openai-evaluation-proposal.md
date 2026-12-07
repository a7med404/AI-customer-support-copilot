# Proposal: evaluating the OpenAI provider against the keyword baseline

Status: **PROPOSED** (2026-12-07). Inspection and plan only; nothing here is implemented yet, except the prototype noted under [Current state](#1-current-state).

## 1. Current state

```
data/evaluation/development-v1.jsonl ──► load_dataset() ──► Dataset (content hash = version)
                                                               │
             provider (keyword-baseline | openai) ──► evaluate() ──► analyze_ticket() per case
                                                               │       (same use case as the API)
                                                               ▼
                                         CaseResult(case, prediction | None, error type)
                                                               │
                                       score() ──► Metrics ──► render_markdown() / results_as_json()
                                                               │
                         docs/evaluation-reports/*.md (committed)   eval-results/*.json (git-ignored)
```

- **Runner** (`evaluation/runner.py`): runs every case through `analyze_ticket`, the same use case as the API, so normalisation and validation are what agents would see. An `InterpretationError` becomes a missing prediction and the run continues.
- **Metrics** (`evaluation/metrics.py`): accuracy; per-label precision, recall and F1; macro-F1 over labels with support; confusion matrix with a `(none)` column; binary urgent recall and precision; exact-match rate. A missing prediction is wrong for every label.
- **Baseline** (`evaluation/baseline.py`): `KeywordBaselineProvider`, an `InterpretationProvider` like the OpenAI one; rules version `keyword-rules-v1` is reported as its prompt version.
- **Prototype, uncommitted:**
  - `run.py` has a `--provider openai` option, built from the settings with the `analyze-v2` prompt.
  - One run exists: [report](../evaluation-reports/openai-gpt-6-luna-development-v1.md). Category 94%, urgent recall 8 of 8, no failures, 1 min 46 s.
  - It was done on request before this review. Section 9 says what to keep.

## 2. Answers to the review questions

| # | Question | Answer | Gap |
|---|---|---|---|
| 1 | Can different providers run on exactly the same dataset? | **Yes.** Both runs load the same file and report the same content hash (`8c3b1cb7763b`). | No check that two runs being compared share a dataset version: comparison is by eye across two reports. |
| 2 | Are expected labels independent of predictions? | **Structurally yes.** Labels come from the JSONL file, are validated on load, and nothing writes them back. | Same-author bias: the same author (Claude, in one session) wrote the 50 cases, the taxonomy wording and the prompt. The prompt was not tuned on cases, but it isn't independent of them. Three OpenAI "errors" (ev-027, ev-045, ev-050) look like debatable labels. Relabelling them after seeing predictions would be leakage: a label change needs a new dataset version and a written reason. |
| 3 | Can every prediction be preserved? | **Partly.** `results_as_json` stores the normalised interpretation per case. | (a) The file name has no run ID, so a rerun **overwrites** the previous results. (b) Warnings (dropped entities) are lost. (c) Errors keep only the type name. (d) Latency is measured by `analyze_ticket` but dropped. (e) Raw files are git-ignored, so a committed report can't be checked against its predictions. |
| 4 | Is each prediction tied to model, prompt and taxonomy versions? | **Only per run.** The run takes `model` and `prompt_version` from the *last successful case*; the taxonomy version is a constant. | Per-case model snapshot and prompt version aren't stored. If every case fails, the model is `None`. Not recorded: git commit, prompt file hash, SDK version, timeout setting. |
| 5 | How should failures and invalid outputs count? | Today a failure is a missing prediction, wrong for every label; the report shows only a count. | No split between invalid output and provider unavailable, and no rates. A misconfigured run (bad key, no credit: every case `llm_unavailable`) "completes" with near-zero scores instead of stopping. |
| 6 | How is replay prevented? | The runner raises `EvaluationError` when a successful result's model starts with `replay:`, and the CLI doesn't offer replay. | **A real hole:** the check only runs after a *successful* case. The dataset tickets have no recordings, so replay raises `NoReplayRecordingError` on every case. Each becomes a missing prediction, and the run finishes with 0% scores instead of refusing. The check also relies on a string prefix. |
| 7 | Are runs reproducible? | Dataset hash, prompt version, taxonomy version and the answering model snapshot (`response.model`) are recorded. | LLM output varies between runs; one run is one sample. Nothing records the code version or prompt content, and nothing repeats runs to measure stability. |
| 8 | Which metrics exist? | See the table in section 4. | Missing: failure rates, latency, tokens and cost, run-to-run stability, booking reference precision and recall, subcategory macro-F1. |

## 3. Proposed execution flow

1. **Preflight**, before any paid call:
   - Load the dataset and record its hash.
   - Build the provider. Refuse a replay provider by type (`isinstance`), keeping the `replay:` prefix check as a second guard.
   - Write a run manifest (section 5).
2. **Run each case** through `analyze_ticket`, exactly as today. Record a per-case result: status, latency, model, prompt version, warnings, normalised interpretation.
3. **Stop early instead of scoring garbage:**
   - Abort on `NoReplayRecordingError`.
   - Abort after **3 consecutive** `ProviderUnavailableError`s (bad key, no credit, wrong model). The manifest records the abort and its reason.
   - Isolated failures still count as wrong answers.
4. **Write predictions as you go**, one JSONL line per case, so a crash keeps what was paid for.
5. **Score and report:**
   - Compute metrics from the stored predictions file, not from memory, so scoring can be rerun without new paid calls.
   - Render the Markdown report.
6. **Compare** (later step): a command that takes two run folders, refuses if dataset versions differ, and shows the metric differences and the cases whose labels changed between runs.

The runner keeps calling the production use case. It adds no retries of its own: the evaluation measures what the API does, so retries arrive when AI-1.3 adds them to the provider.

## 4. Metric definitions

N = number of cases. A failed case counts as wrong unless stated otherwise.

| Metric | Definition | Status |
|---|---|---|
| Category accuracy, macro-F1, per-label precision/recall/F1, confusion matrix | As implemented in `metrics.py`; macro-F1 averages labels with support > 0 | Exists |
| Subcategory accuracy | Correct / N | Exists. Add macro-F1 (28 labels, 1–3 cases each: report it, don't rely on it) |
| Intent and sentiment accuracy and macro-F1 | As category | Exists |
| Priority accuracy and confusion matrix | Model's `priority_suggestion.level` vs expected | Accuracy exists; add the confusion matrix (an under-call matters more than an over-call) |
| Urgent recall / precision | Caught urgent ÷ expected urgent; correctly flagged ÷ flagged urgent. A failure on an urgent case is a miss | Exists |
| Booking reference exact match | Expected value (or null) equals the normalised prediction | Exists |
| Booking reference precision / recall | Over the 7 cases with a reference: recall = correct ÷ 7; precision = correct ÷ predicted non-null. Report as counts (for example 7 of 7), not percentages | **Add** |
| Other entity metrics | — | **Can't be measured:** the dataset has gold labels only for `booking_reference`. Needs gold entities in a new dataset version (a separate task). `docs/evaluation.md` lists "entity precision and recall per type" for Milestone 2; that line needs correcting |
| Invalid-output rate | Cases ending in `InvalidProviderOutputError` ÷ N | **Add** |
| Provider error rate | Cases ending in `ProviderUnavailableError` ÷ N | **Add** |
| Answered-case accuracy | Category accuracy over successful cases only | **Add, labelled as secondary.** It separates "wrong" from "failed" and is never the headline |
| Latency p50 / p95 / max | Over successful cases, from `analyze_ticket`'s `llm_latency_ms`. Nearest-rank percentile; with N=50, p95 is about the 3rd-slowest case | **Add** |
| Tokens and estimated cost | Input and output tokens per case; cost = tokens × configured price | **Blocked:** `ProviderResult` doesn't carry usage. Needs AI-1.3 (a production change) and a price table per model (D5 cost ceiling) |
| Run-to-run stability | For R repeated runs: share of cases where all runs agree on category (and priority); spread (min–max) of each headline metric | **Add** (R = 3 for model selection) |

## 5. Prediction storage format

One folder per run, git-ignored by default:

```
eval-results/2026-12-07T150033Z-openai-gpt-6-luna/
├── manifest.json      # run metadata, written at start, completed at end
├── predictions.jsonl  # one line per case, appended as cases finish
└── metrics.json       # computed from predictions.jsonl
```

`manifest.json`:

```json
{
  "run_id": "2026-12-07T150033Z-openai-gpt-6-luna",
  "provider": "openai",
  "configured_model": "gpt-6-luna",
  "prompt_version": "analyze-v2",
  "prompt_sha256": "…",
  "taxonomy_version": "1",
  "dataset": { "name": "development-v1", "version": "8c3b1cb7763b", "cases": 50 },
  "code": { "git_commit": "1ab2802", "dirty": false, "openai_sdk": "3.65.0" },
  "settings": { "timeout_seconds": 30 },
  "started_at": "2026-12-07T15:00:33Z",
  "finished_at": "2026-12-07T15:02:19Z",
  "outcome": "completed"
}
```

`outcome` is `completed` or `aborted: <reason>`.

`predictions.jsonl`, one line per case:

```json
{"case_id": "ev-001", "status": "ok", "model": "gpt-6-luna", "prompt_version": "analyze-v2",
 "latency_ms": 2140, "usage": null, "warnings": [],
 "prediction": { "...normalised Interpretation..." : "" }, "error": null}
```

```json
{"case_id": "ev-019", "status": "invalid_output", "model": null, "prompt_version": null,
 "latency_ms": 3020, "usage": null, "warnings": [], "prediction": null,
 "error": {"type": "InvalidProviderOutputError", "detail": "OpenAI model refused (response resp_…)."}}
```

- `status` is `ok`, `invalid_output` or `unavailable`.
- `error.detail` is stored only for `ProviderUnavailableError` and the provider's own short messages, the same log-safe rule as the API. The contract-violation message can quote model output, so it is reduced to its error count.
- Expected labels are *not* copied into predictions. The scorer joins on `case_id` with the dataset version in the manifest, so labels have a single source.
- **Committing:** for a run cited in a committed report, also commit its `predictions.jsonl` and `manifest.json` next to the report. That is about 60 KB of synthetic data, and it makes the report checkable. Other runs stay ignored.

## 6. Failure handling

- **Headline metrics:** a failure counts as wrong. That is what an agent would see, and it stops a provider from scoring well by failing on hard tickets.
- **Reported separately:** the invalid-output rate, the provider error rate, and answered-case accuracy as a secondary figure.
- **Run-level:** the run aborts on replay, on `NoReplayRecordingError`, or on 3 consecutive unavailable errors. An aborted run produces no report, only the manifest and the predictions so far.
- **Logs and reports:** no API key and no model-output quotes in error details. Ticket text appears in reports, as today; it is synthetic.

## 7. Reproducibility

- **Pin the inputs:** dataset content hash; prompt version plus the prompt file's SHA-256 (catches an edited prompt that kept its version); taxonomy version; git commit and dirty flag; SDK version; timeout. Plus the model snapshot that actually answered, per case.
- **Repeat LLM runs:** for model selection, run each candidate **3 times** and report mean and min–max, plus stability. That is 150 calls per candidate. Cost is unknown until AI-1.3 tracks usage.
- **Re-score without re-calling:** metrics are a pure function of `predictions.jsonl` plus the dataset, so a metric fix doesn't need new paid calls.
- **Comparisons only within a dataset version:** the compare step refuses otherwise.
- **Paid runs stay opt-in:** only through `--provider openai`; tests never call OpenAI. (`docs/evaluation.md` says "an environment flag"; the CLI option plays that role. Correct the doc.)

## 8. Files likely to change

| File | Change |
|---|---|
| `apps/api/src/supportpilot/evaluation/runner.py` | Per-case status, latency, model, prompt version and warnings; replay preflight by type; abort rules |
| `apps/api/src/supportpilot/evaluation/metrics.py` | Failure rates, latency percentiles, booking reference precision/recall, stability |
| `apps/api/src/supportpilot/evaluation/storage.py` (new) | Manifest and predictions JSONL write and read |
| `apps/api/src/supportpilot/evaluation/report.py` | Reliability, latency and entity sections; "not measured" lines for cost and other entities |
| `apps/api/src/supportpilot/evaluation/run.py` | Run folders, `--repeat`, scoring from stored predictions; keep the prototype's `--provider openai` |
| `apps/api/src/supportpilot/evaluation/compare.py` (new) | Compare two runs on the same dataset version |
| `apps/api/tests/unit/test_evaluation_*.py` | Tests for each change, with fake providers only |
| `docs/evaluation.md` | Correct the entity-metrics and opt-in wording; describe storage |

Not changed: the dataset, the prompt, `analyze_ticket` and the API. Tokens and cost need `ProviderResult.usage` in production code: that is AI-1.3, not this work.

## 9. Implementation sequence

1. **EV-2.2: trustworthy single runs.**
   - Per-case records and the run folder.
   - Fix the replay hole; add the abort rules.
   - Failure rates, latency and booking reference precision/recall in the report.
   - Keep the prototype's `--provider openai` and include it here.
   - Re-run OpenAI and the baseline, then commit the report with its predictions.
2. **EV-2.3: comparison and stability.** The compare command, `--repeat 3`, the stability metric.
3. **AI-1.3, then EV-2.4: cost.** Usage capture in the provider, a price table, then cost per analysis in reports. This completes the D5 inputs together with a second candidate model.
4. **Separate dataset task:** independently written tickets, and gold entities beyond the booking reference, as a new dataset version.

## 10. Recommendation for EV-2.2

Implement **step 1 only**. Its core is the per-case record and the run folder, because every later metric (failure rates, latency, cost, stability, comparison) reads from them. Fix the replay hole in the same task: today a mistaken replay evaluation finishes quietly with 0% instead of refusing. Leave comparison, repeats and cost for later tasks, so EV-2.2 stays small and testable without paid calls.
