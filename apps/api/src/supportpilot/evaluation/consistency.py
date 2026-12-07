"""Operational evaluation: consistency across repeated runs, latency and reliability.

    uv run python -m supportpilot.evaluation.consistency --live [--repetitions 3]
        [--subset PATH] [--results-dir PATH] [--max-calls 60]
    uv run python -m supportpilot.evaluation.consistency --from EXPERIMENT_DIR

The first form runs every ticket of a fixed subset (`data/evaluation/consistency-subset-v1.json`)
through the configured OpenAI model and prompt, `--repetitions` times, one request at a time.
Each repetition goes through the evaluation runner (`evaluate`), so the provider sees only the
ticket text, replay is refused, and 3 provider errors in a row stop the experiment. Without
`--live` nothing is called. `--max-calls` refuses an experiment that would make more calls.
Nothing is retried: every attempt, failed or not, is one line in `attempts.jsonl`.

The second form recomputes the report from a stored experiment, without calling anything. The
analysis is a pure function of the stored attempts, so it always gives the same report.

Definitions (fields: category, subcategory, intent, sentiment, priority suggestion):

- A ticket is **complete** when all its repetitions succeeded. Only complete tickets enter the
  agreement rates; tickets with a failed attempt are listed as incomplete, never dropped.
- **Agreement** for a field = complete tickets whose repetitions all gave the same value, divided
  by complete tickets. A ticket is **identical** when every field agrees.
- **Latency** is the wall time of each attempt, reported separately for successful and failed
  attempts: count, mean, p50 and p95 (nearest rank: an observed value), min and max.
- **Reliability** rates are over all attempts and add up to 1: success, provider error
  (`unavailable`), refusal, truncated response, and invalid structured output (not JSON, or
  JSON that breaks the output contract).
"""

import argparse
import hashlib
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from supportpilot.domain.ports import InterpretationProvider
from supportpilot.domain.taxonomy import TAXONOMY_VERSION
from supportpilot.evaluation.dataset import Dataset, load_dataset
from supportpilot.evaluation.metrics import percentile
from supportpilot.evaluation.runner import (
    CaseResult,
    EvaluationAborted,
    EvaluationError,
    check_provider,
    evaluate,
)
from supportpilot.evaluation.storage import new_run_id, prediction_record

DEFAULT_SUBSET = (
    Path(__file__).resolve().parents[5] / "data" / "evaluation" / "consistency-subset-v1.json"
)
FIELDS = ("category", "subcategory", "intent", "sentiment", "priority")
DEFAULT_REPETITIONS = 3
DEFAULT_MAX_CALLS = 60
FAILURE_KINDS = ("unavailable", "refusal", "truncated", "invalid_structured_output")

LIMITATIONS = [
    "Three repetitions per ticket can show that labels change, not how often: a ticket that "
    "agreed three times may still flip on a fourth run.",
    "The 15 tickets were chosen to cover categories, priorities and edge cases, not at random, "
    "and the dataset has no long messages (the longest is 121 characters).",
    "All attempts ran one after another in a few minutes from one machine. Latency includes the "
    "network and varies with OpenAI's load at the time; it isn't a service-level measurement.",
    "The model's default sampling settings were used (the provider sets no temperature), as in "
    "production. Summary wording isn't compared: it is expected to vary.",
]


class SubsetError(Exception):
    """The subset file doesn't match the dataset."""


@dataclass(frozen=True)
class Subset:
    name: str
    dataset: Dataset  # only the selected cases, in the subset file's order
    reasons: dict[str, str]
    sha256: str


def load_subset(path: Path, dataset: Dataset) -> Subset:
    raw = path.read_bytes()
    data = json.loads(raw)
    if data.get("dataset") != dataset.name or data.get("dataset_version") != dataset.version:
        raise SubsetError(
            f"{path.name} is for {data.get('dataset')} version {data.get('dataset_version')}, "
            f"not {dataset.name} version {dataset.version}"
        )
    by_id = {case.case_id: case for case in dataset.cases}
    ids = [entry["case_id"] for entry in data["cases"]]
    unknown = [case_id for case_id in ids if case_id not in by_id]
    if unknown or len(set(ids)) != len(ids) or not ids:
        raise SubsetError(f"{path.name}: unknown, duplicate or no case IDs ({unknown})")
    return Subset(
        name=data["name"],
        dataset=Dataset(
            name=dataset.name,
            version=dataset.version,
            cases=tuple(by_id[case_id] for case_id in ids),
        ),
        reasons={entry["case_id"]: entry["why"] for entry in data["cases"]},
        sha256=hashlib.sha256(raw).hexdigest(),
    )


# Running


def attempt_record(result: CaseResult, provider: str, attempt: int, repetition: int) -> dict:
    """One stored attempt: the evaluation prediction line plus where it falls in the run."""
    return {"attempt": attempt, "repetition": repetition, **prediction_record(result, provider)}


def run_repetitions(
    subset: Subset,
    provider: InterpretationProvider,
    provider_name: str,
    repetitions: int,
    on_attempt: Callable[[dict], None],
    clock: Callable[[], float] | None = None,
) -> None:
    """Runs the subset `repetitions` times, sequentially; each attempt goes to `on_attempt`
    as soon as it finishes. Raises `EvaluationAborted` after 3 provider errors in a row."""
    check_provider(provider)
    count = 0
    for repetition in range(1, repetitions + 1):

        def record(result: CaseResult, repetition: int = repetition) -> None:
            nonlocal count
            count += 1
            on_attempt(attempt_record(result, provider_name, count, repetition))

        kwargs = {"clock": clock} if clock else {}
        evaluate(subset.dataset, provider, on_result=record, **kwargs)


# Analysis (pure: stored attempts in, report data out)


def _labels(prediction: dict[str, Any]) -> dict[str, str]:
    return {
        "category": prediction["category"],
        "subcategory": prediction["subcategory"],
        "intent": prediction["intent"],
        "sentiment": prediction["sentiment"],
        "priority": prediction["priority_suggestion"]["level"],
    }


def _failure_kind(attempt: dict[str, Any]) -> str | None:
    if attempt["status"] == "ok":
        return None
    if attempt["status"] == "unavailable":
        return "unavailable"
    kind = (attempt.get("error") or {}).get("kind")
    return kind if kind in ("refusal", "truncated") else "invalid_structured_output"


def _latency(values: list[int]) -> dict[str, Any]:
    if not values:
        return {
            "count": 0,
            "mean_ms": None,
            "p50_ms": None,
            "p95_ms": None,
            "min_ms": None,
            "max_ms": None,
        }
    return {
        "count": len(values),
        "mean_ms": round(mean(values)),
        "p50_ms": percentile(values, 50),
        "p95_ms": percentile(values, 95),
        "min_ms": min(values),
        "max_ms": max(values),
    }


def analyse(subset: Subset, attempts: list[dict[str, Any]], repetitions: int) -> dict[str, Any]:
    by_ticket: dict[str, list[dict[str, Any]]] = {case.case_id: [] for case in subset.dataset.cases}
    for attempt in sorted(attempts, key=lambda a: a["attempt"]):
        by_ticket[attempt["case_id"]].append(attempt)

    tickets, complete = [], []
    for case in subset.dataset.cases:
        runs = by_ticket[case.case_id]
        labels = [_labels(a["prediction"]) if a["status"] == "ok" else None for a in runs]
        is_complete = len(runs) == repetitions and all(labels)
        changed = [f for f in FIELDS if len({lab[f] for lab in labels}) > 1] if is_complete else []
        ticket = {
            "case_id": case.case_id,
            "why": subset.reasons[case.case_id],
            "expected": {
                "category": case.expected.category,
                "subcategory": case.expected.subcategory,
                "intent": case.expected.intent,
                "sentiment": case.expected.sentiment,
                "priority": case.expected.priority,
            },
            "complete": is_complete,
            "changed_fields": changed,
            "runs": [
                {
                    "repetition": a["repetition"],
                    "attempt": a["attempt"],
                    "status": a["status"],
                    "labels": lab,
                    "failure": _failure_kind(a),
                }
                for a, lab in zip(runs, labels, strict=True)
            ],
        }
        tickets.append(ticket)
        if is_complete:
            complete.append(ticket)

    agreement = {
        field: {
            "agreeing": sum(field not in t["changed_fields"] for t in complete),
            "complete": len(complete),
            "rate": (sum(field not in t["changed_fields"] for t in complete) / len(complete))
            if complete
            else None,
        }
        for field in FIELDS
    }

    ordered = sorted(attempts, key=lambda a: a["attempt"])
    failures = {kind: [a for a in ordered if _failure_kind(a) == kind] for kind in FAILURE_KINDS}
    total = len(ordered)
    successes = [a for a in ordered if a["status"] == "ok"]
    usages = [a["usage"] for a in ordered if a.get("usage")]

    def rate(count: int) -> float | None:
        return count / total if total else None

    return {
        "tickets": tickets,
        "consistency": {
            "agreement": agreement,
            "identical": [t["case_id"] for t in complete if not t["changed_fields"]],
            "differing": [t["case_id"] for t in complete if t["changed_fields"]],
            "incomplete": [t["case_id"] for t in tickets if not t["complete"]],
        },
        "latency": {
            "successful": _latency([a["latency_ms"] for a in successes]),
            "failed": _latency([a["latency_ms"] for a in ordered if a["status"] != "ok"]),
        },
        "reliability": {
            "attempts": total,
            "model_calls": sum(a.get("attempts") or 1 for a in ordered),
            "retried": sum((a.get("attempts") or 1) > 1 for a in ordered),
            "successful": len(successes),
            "success_rate": rate(len(successes)),
            **{f"{kind}_count": len(found) for kind, found in failures.items()},
            **{f"{kind}_rate": rate(len(found)) for kind, found in failures.items()},
        },
        "usage": {
            "attempts_reporting_usage": len(usages),
            "input_tokens": sum(u["input_tokens"] for u in usages) if usages else None,
            "output_tokens": sum(u["output_tokens"] for u in usages) if usages else None,
        },
        "failures": [
            {
                "attempt": a["attempt"],
                "repetition": a["repetition"],
                "case_id": a["case_id"],
                "kind": _failure_kind(a),
                "error": a.get("error"),
                "latency_ms": a["latency_ms"],
            }
            for a in ordered
            if a["status"] != "ok"
        ],
        "limitations": LIMITATIONS,
    }


def read_attempts(directory: Path) -> list[dict[str, Any]]:
    lines = (directory / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def build_report(directory: Path, subset: Subset) -> dict[str, Any]:
    """The full report for a stored experiment: its manifest plus the analysis."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    attempts = read_attempts(directory)
    return {
        "experiment": {
            **manifest,
            "answering_models": sorted({a["model"] for a in attempts if a.get("model")}),
        },
        **analyse(subset, attempts, manifest["repetitions"]),
    }


def write_report(directory: Path, report: dict[str, Any]) -> None:
    from supportpilot.evaluation.consistency_report import render_consistency

    (directory / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (directory / "report.md").write_text(render_consistency(report), encoding="utf-8")


# Command line


def main(argv: list[str] | None = None) -> int:
    from supportpilot.evaluation.run import (
        DEFAULT_DATASET,
        DEFAULT_RESULTS_DIR,
        PROVIDERS,
        _code_version,
    )

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live", action="store_true", help="allow paid OpenAI calls")
    parser.add_argument("--from", dest="stored", type=Path, help="re-analyse a stored experiment")
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--subset", type=Path, default=DEFAULT_SUBSET)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    args = parser.parse_args(argv)

    subset = load_subset(args.subset, load_dataset(args.dataset))
    if args.stored:
        write_report(args.stored, build_report(args.stored, subset))
        print(f"Report: {args.stored / 'report.md'}", file=sys.stderr)
        return 0

    calls = len(subset.dataset.cases) * args.repetitions
    if args.repetitions < 2:
        print("Refusing: consistency needs at least 2 repetitions.", file=sys.stderr)
        return 2
    if calls > args.max_calls:
        print(
            f"Refusing: {calls} calls is more than --max-calls {args.max_calls}.", file=sys.stderr
        )
        return 2
    if not args.live:
        print(
            f"Refusing: this makes {calls} paid OpenAI calls "
            f"({len(subset.dataset.cases)} tickets x {args.repetitions}). Add --live to run it.",
            file=sys.stderr,
        )
        return 2

    setup = PROVIDERS["openai"]()
    try:
        check_provider(setup.provider)
    except EvaluationError as error:
        print(f"Refusing: {error}", file=sys.stderr)
        return 2

    started = datetime.now(UTC)
    experiment_id = new_run_id(f"consistency-{setup.label}", started)
    directory = args.results_dir / experiment_id
    directory.mkdir(parents=True)
    manifest = {
        "experiment_id": experiment_id,
        "kind": "consistency",
        "provider": "openai",
        **setup.details,
        "taxonomy_version": TAXONOMY_VERSION,
        "dataset": {"name": subset.dataset.name, "version": subset.dataset.version},
        "subset": {
            "name": subset.name,
            "sha256": subset.sha256,
            "case_ids": [case.case_id for case in subset.dataset.cases],
        },
        "repetitions": args.repetitions,
        "planned_calls": calls,
        "concurrency": 1,
        "code": _code_version(),
        "started_at": started.isoformat(timespec="seconds"),
        "outcome": "running",
    }
    _write_json(directory / "manifest.json", manifest)
    attempts_file = directory / "attempts.jsonl"
    attempts_file.touch()

    def save(attempt: dict) -> None:
        with attempts_file.open("a", encoding="utf-8") as file:
            file.write(json.dumps(attempt, ensure_ascii=False) + "\n")

    outcome, code = "completed", 0
    try:
        run_repetitions(subset, setup.provider, "openai", args.repetitions, save)
    except EvaluationAborted as error:
        outcome, code = f"aborted: {error}", 1

    manifest.update(outcome=outcome, finished_at=datetime.now(UTC).isoformat(timespec="seconds"))
    _write_json(directory / "manifest.json", manifest)
    write_report(directory, build_report(directory, subset))
    print(f"{outcome}\nReport: {directory / 'report.md'}", file=sys.stderr)
    return code


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
