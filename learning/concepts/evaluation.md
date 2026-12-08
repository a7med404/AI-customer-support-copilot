# Evaluation

**In one line:** measure AI quality on a fixed, labelled dataset and compare it with a simple baseline, before believing any claim.

## What it is
- A **dataset** of tickets with the correct labels, written by a person.
- A **runner** that sends each ticket through the same pipeline as the API.
- **Metrics** that score the answers.
- A **baseline**: a simple non-AI system, to show what the AI adds.

## Why SupportPilot needs it
"The model seems good" isn't evidence. Model choice (D5), prompt changes and thresholds (D9) are all decided by measurement.

## Where it lives
- `evaluation/datasets/development-v1.jsonl`: 50 hand-written cases. Its version is a content hash.
- `apps/api/evaluation/`:
  - `runner.py`, `metrics.py`, `baseline.py` (the keyword classifier);
  - `compare.py` (two runs side by side) and `consistency.py` (repeat runs).
- `evaluation/results/` (machine-written run folders) and `evaluation/reports/` (readable reports).

## How it works here
- **Metrics:** accuracy, precision, recall, F1, macro-F1, urgent recall (missing an urgent ticket is the worst error), invalid-output and unavailable rates, and p50/p95 latency.
- **Safety:** the `--live` flag is required for paid runs, replay is refused, and the run stops after 3 provider errors in a row.
- **Results so far:**
  - `gpt-6-luna` with prompt `analyze-v2` reached 94% category accuracy, against 92% for the keyword baseline, and urgent recall of 8 of 8.
  - Across 3 repeat runs of 15 tickets, the category stayed the same every time.

  At 50 cases, a difference of one or two cases is noise.

## Common mistakes
- Testing on the examples used to write the prompt. Same-author data is optimistic, which the reports say.
- Reporting one number. Precision and recall per label show *which* tickets fail.

## Related
[Evaluation docs](../../docs/evaluation.md) · [Replay provider](replay-provider.md) · [Cost and tokens](cost-and-tokens.md)
