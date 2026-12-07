"""Command line: evaluate a provider on a dataset.

    uv run python -m supportpilot.evaluation.run \\
        [--provider keyword-baseline] [--dataset PATH] [--report PATH] [--results-dir PATH]

Prints the Markdown report, or writes it to --report. Raw per-case results go to
--results-dir (default: <repo>/eval-results, git-ignored).
"""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from supportpilot.domain.ports import InterpretationProvider
from supportpilot.evaluation.baseline import KeywordBaselineProvider
from supportpilot.evaluation.dataset import load_dataset
from supportpilot.evaluation.report import render_markdown, results_as_json
from supportpilot.evaluation.runner import evaluate

_REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_DATASET = _REPO_ROOT / "data" / "evaluation" / "development-v1.jsonl"
DEFAULT_RESULTS_DIR = _REPO_ROOT / "eval-results"

# Replay is deliberately absent (ADR 0008); OpenAI arrives in a later task.
PROVIDERS: dict[str, Callable[[], InterpretationProvider]] = {
    "keyword-baseline": KeywordBaselineProvider,
}

KEYWORD_BASELINE_NOTES = """\
## How to read these numbers

**Treat them as an optimistic upper bound, not a measure of keyword classification.** The same
person wrote these 50 tickets and the keyword rules, at the same time. The rules follow the
taxonomy's definitions and weren't adjusted case by case, but they inevitably reflect the
wording of tickets the author had just written. Real customers paraphrase far more. Expect much
lower scores on tickets written or labelled by someone else; the generated-and-reviewed tickets
planned for the larger development set, and the held-out test set (Milestone 5), are the real
test. Don't tune the rules to these cases: that would make the overfitting worse.

## Known limitations of keyword classification

Each limitation below is demonstrated by a test in `tests/unit/test_keyword_baseline.py`.

- **Paraphrase:** a rule only fires on the words it lists. "Nobody came to pick us up at the
  airport car park" means the shuttle didn't arrive, but matches no shuttle rule.
- **Negation:** "I don't want to cancel, I want to move my dates" matches the cancel rule.
- **First match wins:** with several issues or shared words in one ticket, rule order decides.
  "The payment said failed but the money left my account" matched *lost property* ("left my").
- **Topic words in a different role:** "money back" and "refund" in a question about
  cancellation terms are read as a refund request.
- **Time and urgency** come from crude cues ("now", "tomorrow"); the baseline can't really tell
  a problem happening now from a question about next month.
- **Typos and other languages** fall through to `unclassifiable` unless a keyword survives.
"""

_NOTES = {"keyword-baseline": KEYWORD_BASELINE_NOTES}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="keyword-baseline")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--report", type=Path, help="write the Markdown report here")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    args = parser.parse_args(argv)

    run = evaluate(load_dataset(args.dataset), PROVIDERS[args.provider]())
    report = render_markdown(run, notes=_NOTES.get(args.provider))

    args.results_dir.mkdir(parents=True, exist_ok=True)
    results_path = (
        args.results_dir / f"{args.provider}-{run.dataset_name}-{run.dataset_version}.json"
    )
    results_path.write_text(json.dumps(results_as_json(run), indent=2) + "\n", encoding="utf-8")

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8")
        print(f"Report: {args.report}\nResults: {results_path}", file=sys.stderr)
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
