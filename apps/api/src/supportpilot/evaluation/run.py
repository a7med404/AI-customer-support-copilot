"""Command line: evaluate a provider on a dataset.

    uv run python -m supportpilot.evaluation.run --provider keyword-baseline [--report PATH]
    uv run python -m supportpilot.evaluation.run --provider openai --live [--report PATH]

Options: --dataset PATH (default: the development set), --results-dir PATH (default:
<repo>/eval-results, git-ignored), --report PATH (otherwise the report is printed).

`openai` makes one paid API call per case, so it also needs `--live`; without it the command
stops before any call. It uses OPENAI_API_KEY and SUPPORTPILOT_OPENAI_MODEL from the settings
(environment or apps/api/.env), whatever SUPPORTPILOT_LLM_PROVIDER says. There is no replay
choice: replay results would only re-measure recorded answers (ADR 0008), and the runner
refuses a replay provider anyway.

Each run writes a folder `<results-dir>/<run_id>/` (see `supportpilot.evaluation.storage`):
`manifest.json` (dataset, provider, model, prompt and taxonomy versions, code version,
outcome), `predictions.jsonl` (one line per case, failures included) and `metrics.json`.
Exit status: 0 completed, 1 aborted, 2 refused before starting.
"""

import argparse
import hashlib
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openai

from supportpilot.ai.openai_provider import (
    CORRECTIVE_RETRIES,
    build_openai_client,
    build_openai_provider,
)
from supportpilot.ai.prompts import ANALYZE_PROMPT
from supportpilot.config import load_settings
from supportpilot.domain.ports import InterpretationProvider
from supportpilot.domain.taxonomy import TAXONOMY_VERSION
from supportpilot.evaluation.baseline import BASELINE_RULES_VERSION, KeywordBaselineProvider
from supportpilot.evaluation.dataset import load_dataset
from supportpilot.evaluation.report import render_markdown
from supportpilot.evaluation.runner import (
    EvaluationAborted,
    EvaluationError,
    check_provider,
    evaluate,
)
from supportpilot.evaluation.storage import RunWriter, new_run_id

_REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_DATASET = _REPO_ROOT / "data" / "evaluation" / "development-v1.jsonl"
DEFAULT_RESULTS_DIR = _REPO_ROOT / "eval-results"


@dataclass
class ProviderSetup:
    provider: InterpretationProvider
    label: str  # used in the run ID
    details: dict[str, Any] = field(default_factory=dict)  # recorded in the manifest
    paid: bool = False  # makes paid API calls: needs --live


def _keyword_baseline() -> ProviderSetup:
    return ProviderSetup(
        KeywordBaselineProvider(),
        label="keyword-baseline",
        details={"rules_version": BASELINE_RULES_VERSION},
    )


def _openai() -> ProviderSetup:
    settings = load_settings()
    if settings.openai_api_key is None or not settings.openai_model:
        raise SystemExit(
            "The openai provider needs OPENAI_API_KEY and SUPPORTPILOT_OPENAI_MODEL "
            "(environment or apps/api/.env)."
        )
    client = build_openai_client(
        settings.openai_api_key.get_secret_value(), settings.openai_timeout_seconds
    )
    prompt = ANALYZE_PROMPT
    prices = (settings.openai_price_input_per_1m, settings.openai_price_output_per_1m)
    return ProviderSetup(
        # The production provider, with its retries: the evaluation measures what agents get.
        # Every result records how many calls it took, so retries are never hidden.
        build_openai_provider(settings, client=client),
        label=f"openai-{settings.openai_model}",
        details={
            "configured_model": settings.openai_model,
            "prompt_version": prompt.version,
            "prompt_sha256": hashlib.sha256(prompt.instructions.encode("utf-8")).hexdigest(),
            "timeout_seconds": settings.openai_timeout_seconds,
            "transient_retries": settings.openai_max_retries,
            "corrective_retries": CORRECTIVE_RETRIES,
            "price_per_1m_usd": (
                {"input": str(prices[0]), "output": str(prices[1])}
                if prices[0] is not None
                else None
            ),
            "openai_sdk": openai.__version__,
        },
        paid=True,
    )


PROVIDERS = {"keyword-baseline": _keyword_baseline, "openai": _openai}


def _code_version() -> dict[str, Any]:
    """Git commit and whether tracked files had uncommitted changes (None outside git)."""

    def git(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", "-C", str(_REPO_ROOT), *args], capture_output=True, text=True, check=True
            )
        except (OSError, subprocess.CalledProcessError):
            return None
        return done.stdout.strip()

    commit = git("rev-parse", "HEAD")
    status = git("status", "--porcelain", "--untracked-files=no")
    return {"git_commit": commit, "uncommitted_changes": None if status is None else bool(status)}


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

OPENAI_NOTES = """\
## How to read these numbers

- **One run.** Model output varies between runs; small differences (one or two cases) between
  runs or models are noise at this dataset size.
- **Same author.** The same person wrote these 50 tickets and the taxonomy. The prompt was
  written from the taxonomy and not tuned on these cases, but scores on tickets written by
  someone else will likely be lower. Don't tune the prompt to these cases.
- **No retries yet.** A timeout or invalid reply counts as a missing prediction (a wrong answer
  for every label).
- **Priority is the model's suggestion only.** The deterministic escalation rules (Milestone 3)
  will raise it further; urgent recall here is the AI's part alone.
"""

_NOTES = {"keyword-baseline": KEYWORD_BASELINE_NOTES, "openai": OPENAI_NOTES}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="keyword-baseline")
    parser.add_argument("--live", action="store_true", help="allow paid API calls (openai)")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--report", type=Path, help="write the Markdown report here")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    args = parser.parse_args(argv)

    dataset = load_dataset(args.dataset)
    if args.provider == "openai" and not args.live:
        print(
            f"Refusing: --provider openai makes {len(dataset.cases)} paid OpenAI calls. "
            "Add --live to run it.",
            file=sys.stderr,
        )
        return 2

    setup = PROVIDERS[args.provider]()
    try:
        check_provider(setup.provider)
    except EvaluationError as error:
        print(f"Refusing: {error}", file=sys.stderr)
        return 2

    started = datetime.now(UTC)
    run_id = new_run_id(setup.label, started)
    writer = RunWriter(
        args.results_dir / run_id,
        manifest={
            "run_id": run_id,
            "provider": args.provider,
            **setup.details,
            "taxonomy_version": TAXONOMY_VERSION,
            "dataset": {
                "name": dataset.name,
                "version": dataset.version,
                "cases": len(dataset.cases),
            },
            "code": _code_version(),
            "started_at": started.isoformat(timespec="seconds"),
        },
        provider=args.provider,
    )

    try:
        run = evaluate(dataset, setup.provider, on_result=writer.record)
    except EvaluationAborted as error:
        writer.finish(f"aborted: {error}", cases_finished=len(error.results))
        print(f"Aborted: {error}\nPartial results: {writer.directory}", file=sys.stderr)
        return 1
    except EvaluationError as error:
        writer.finish(f"aborted: {error}")
        print(f"Aborted: {error}\nPartial results: {writer.directory}", file=sys.stderr)
        return 1

    writer.finish("completed", run.metrics, cases_finished=len(run.results))
    report = render_markdown(
        run, notes=_NOTES.get(args.provider), run_id=run_id, provider=args.provider
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8")
        print(f"Report: {args.report}\nResults: {writer.directory}", file=sys.stderr)
    else:
        print(report)
        print(f"Results: {writer.directory}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
