"""Compares two stored evaluation runs on the same dataset, without calling any provider.

    uv run python -m supportpilot.evaluation.compare RUN_A RUN_B \\
        [--dataset PATH] [--json PATH] [--report PATH]

RUN_A and RUN_B are run folders written by `supportpilot.evaluation.run` (manifest.json and
predictions.jsonl). Expected labels come only from the dataset file, joined by `case_id`; they
were never part of what a provider saw, and nothing here sends them anywhere.

Matching rules (any violation stops the comparison with `ComparisonError`):

- both runs and the dataset file have the same dataset version (content hash) and both runs the
  same taxonomy version;
- a run folder holds at most one prediction per case, and only for cases in the dataset;
- a prediction marked `ok` holds a valid interpretation.

A case with no prediction line is **missing** (the run stopped or lost it); a case whose line
has status `invalid_output` or `unavailable` is **failed**. Both are reported by case ID and
both count as wrong in every label metric: nothing is excluded or filled in.

The output depends only on the inputs (no generation time), so the same inputs always give the
same JSON and Markdown.
"""

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from supportpilot.domain.models import Interpretation
from supportpilot.domain.taxonomy import Category, Intent, Priority, Sentiment, Subcategory
from supportpilot.evaluation.dataset import Dataset, EvaluationCase, load_dataset
from supportpilot.evaluation.metrics import (
    BinaryScore,
    ClassificationReport,
    Reliability,
    binary_score,
    classification_report,
    reliability,
)

STATUSES = ("ok", "invalid_output", "unavailable")
MISSING = "missing"
PRIORITY_RANK = {Priority.LOW: 0, Priority.NORMAL: 1, Priority.HIGH: 2, Priority.URGENT: 3}

LIMITATIONS = [
    "Same-author bias in the keyword baseline: the same author wrote the 50 development "
    "tickets and the keyword rules, at the same time. The baseline's scores are an optimistic "
    "upper bound for keyword matching, not a fair measure of it, so the gap to the model is "
    "probably understated.",
    "Same-author dataset: the tickets, the labels, the taxonomy wording and the prompt share an "
    "author. The prompt was not tuned on these cases, but the model's scores will likely be "
    "lower on independently written tickets.",
    "Small sample: 50 cases, 1 to 3 per subcategory and 8 urgent. A difference of one or two "
    "cases is within noise; per-category scores rest on 3 to 8 cases each.",
    "One run per system: model output varies between runs, and this comparison doesn't measure "
    "how much.",
    "Priority is the model's suggestion only; the deterministic escalation rules (Milestone 3) "
    "will raise it further.",
    "Entity quality is not compared: the dataset has gold labels only for the booking reference.",
]


class ComparisonError(Exception):
    """The runs can't be compared as given (different datasets, bad or duplicate lines)."""


@dataclass(frozen=True)
class StoredRun:
    directory: Path
    manifest: dict[str, Any]
    lines: dict[str, dict[str, Any]]  # case_id -> prediction line
    predictions_sha256: str

    @property
    def label(self) -> str:
        model = self.manifest.get("configured_model")
        provider = self.manifest.get("provider", self.directory.name)
        return f"{provider} ({model})" if model else provider


def load_run(directory: Path) -> StoredRun:
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        raw = (directory / "predictions.jsonl").read_bytes()
    except (OSError, json.JSONDecodeError) as error:
        raise ComparisonError(f"{directory}: unreadable run folder: {error}") from error

    lines: dict[str, dict[str, Any]] = {}
    for number, text in enumerate(raw.decode("utf-8").splitlines(), start=1):
        if not text.strip():
            continue
        try:
            line = json.loads(text)
        except json.JSONDecodeError as error:
            raise ComparisonError(f"{directory.name} line {number}: not JSON") from error
        case_id = line.get("case_id")
        if case_id in lines:
            raise ComparisonError(f"{directory.name} line {number}: duplicate case_id {case_id}")
        if line.get("status") not in STATUSES:
            raise ComparisonError(
                f"{directory.name} line {number}: unknown status {line.get('status')!r}"
            )
        lines[case_id] = line
    return StoredRun(directory, manifest, lines, hashlib.sha256(raw).hexdigest())


def check_comparable(dataset: Dataset, run_a: StoredRun, run_b: StoredRun) -> None:
    case_ids = {case.case_id for case in dataset.cases}
    for run in (run_a, run_b):
        version = run.manifest.get("dataset", {}).get("version")
        if version != dataset.version:
            raise ComparisonError(
                f"{run.directory.name} was run on dataset version {version}, not {dataset.version}"
            )
        unknown = sorted(set(run.lines) - case_ids)
        if unknown:
            raise ComparisonError(f"{run.directory.name} has cases not in the dataset: {unknown}")
    taxonomies = {run.manifest.get("taxonomy_version") for run in (run_a, run_b)}
    if len(taxonomies) != 1:
        raise ComparisonError(f"The runs use different taxonomy versions: {sorted(taxonomies)}")


# One system's results, aligned with the dataset


@dataclass(frozen=True)
class Outcome:
    """One case for one system: its status and, when it answered, its interpretation."""

    status: str  # "ok", "invalid_output", "unavailable" or "missing"
    prediction: Interpretation | None
    error: str | None = None


def outcomes(dataset: Dataset, run: StoredRun) -> list[Outcome]:
    result = []
    for case in dataset.cases:
        line = run.lines.get(case.case_id)
        if line is None:
            result.append(Outcome(MISSING, None))
        elif line["status"] == "ok":
            try:
                prediction = Interpretation.model_validate(line["prediction"])
            except ValidationError as error:
                raise ComparisonError(
                    f"{run.directory.name} {case.case_id}: invalid prediction: {error}"
                ) from error
            result.append(Outcome("ok", prediction))
        else:
            error = (line.get("error") or {}).get("type")
            result.append(Outcome(line["status"], None, error))
    return result


@dataclass(frozen=True)
class SystemMetrics:
    category: ClassificationReport
    category_macro_precision: float
    category_macro_recall: float
    subcategory: ClassificationReport
    intent: ClassificationReport
    sentiment: ClassificationReport
    priority: ClassificationReport
    urgent: BinaryScore
    reliability: Reliability
    missing: int


def macro_average(report: ClassificationReport, attribute: str) -> float:
    """Mean of a per-label score over labels that occur in the expected data (as macro-F1)."""
    values = [getattr(s, attribute) for s in report.per_label if s.support > 0]
    return sum(values) / len(values) if values else 0.0


def system_metrics(cases: list[EvaluationCase], results: list[Outcome]) -> SystemMetrics:
    def report(attribute: str, labels: type) -> ClassificationReport:
        return classification_report(
            [getattr(c.expected, attribute) for c in cases],
            [getattr(r.prediction, attribute) if r.prediction else None for r in results],
            list(labels),
        )

    predicted_priority = [
        r.prediction.priority_suggestion.level if r.prediction else None for r in results
    ]
    category = report("category", Category)
    return SystemMetrics(
        category=category,
        category_macro_precision=macro_average(category, "precision"),
        category_macro_recall=macro_average(category, "recall"),
        subcategory=report("subcategory", Subcategory),
        intent=report("intent", Intent),
        sentiment=report("sentiment", Sentiment),
        priority=classification_report(
            [c.expected.priority for c in cases], predicted_priority, list(Priority)
        ),
        urgent=binary_score(
            [c.expected.priority == Priority.URGENT for c in cases],
            [None if p is None else p == Priority.URGENT for p in predicted_priority],
        ),
        reliability=reliability(
            [r.status for r in results],
            [],  # latency isn't compared here; it's in each run's own report
            [],
        ),
        missing=sum(r.status == MISSING for r in results),
    )


# Error analysis


def agreement(
    cases: list[EvaluationCase], a: list[Outcome], b: list[Outcome], attribute: str
) -> dict[str, list[str]]:
    """Case IDs by which system got `attribute` right. A failed or missing case is wrong."""

    def right(case: EvaluationCase, outcome: Outcome) -> bool:
        if outcome.prediction is None:
            return False
        if attribute == "priority":
            return outcome.prediction.priority_suggestion.level == case.expected.priority
        return getattr(outcome.prediction, attribute) == getattr(case.expected, attribute)

    buckets: dict[str, list[str]] = {
        "both_correct": [],
        "only_a": [],
        "only_b": [],
        "both_wrong": [],
    }
    for case, ra, rb in zip(cases, a, b, strict=True):
        key = {
            (True, True): "both_correct",
            (True, False): "only_a",
            (False, True): "only_b",
            (False, False): "both_wrong",
        }[(right(case, ra), right(case, rb))]
        buckets[key].append(case.case_id)
    return buckets


def priority_mistakes(cases: list[EvaluationCase], results: list[Outcome]) -> dict[str, list]:
    """Every priority error, by kind. Missed urgent tickets are the most serious: an agent might
    not look at a customer stuck at the car park in time. A failed case with an urgent label is
    a missed urgent ticket; other failed cases aren't priority errors (they are listed as failed).

    - missed_urgent: expected urgent, not predicted urgent;
    - false_urgent: predicted urgent, expected otherwise;
    - under_called / over_called: any other prediction lower / higher than expected, with the
      number of levels (2+ levels under is serious: for example high read as low).
    """
    found: dict[str, list] = {
        "missed_urgent": [],
        "false_urgent": [],
        "under_called": [],
        "over_called": [],
    }
    for case, outcome in zip(cases, results, strict=True):
        expected = Priority(case.expected.priority)
        got = Priority(outcome.prediction.priority_suggestion.level) if outcome.prediction else None
        entry = {
            "case_id": case.case_id,
            "expected": expected.value,
            "predicted": got.value if got else None,
            "status": outcome.status,
            "levels": None if got is None else PRIORITY_RANK[got] - PRIORITY_RANK[expected],
        }
        if expected == Priority.URGENT and got != Priority.URGENT:
            found["missed_urgent"].append(entry)
        elif got == Priority.URGENT and expected != Priority.URGENT:
            found["false_urgent"].append(entry)
        elif got is not None and got != expected:
            found["under_called" if entry["levels"] < 0 else "over_called"].append(entry)
    return found


# The comparison


def compare(dataset: Dataset, run_a: StoredRun, run_b: StoredRun) -> dict[str, Any]:
    """The full comparison as plain data (the JSON report)."""
    check_comparable(dataset, run_a, run_b)
    cases = list(dataset.cases)
    a, b = outcomes(dataset, run_a), outcomes(dataset, run_b)

    def system(run: StoredRun, results: list[Outcome]) -> dict[str, Any]:
        m = run.manifest
        metrics = system_metrics(cases, results)
        answered_models = sorted(
            {line["model"] for line in run.lines.values() if line.get("model")}
        )
        return {
            "label": run.label,
            "run_id": m.get("run_id", run.directory.name),
            "provider": m.get("provider"),
            "configured_model": m.get("configured_model"),
            "answering_models": answered_models,
            "prompt_version": m.get("prompt_version") or m.get("rules_version"),
            "prompt_sha256": m.get("prompt_sha256"),
            "taxonomy_version": m.get("taxonomy_version"),
            "started_at": m.get("started_at"),
            "finished_at": m.get("finished_at"),
            "outcome": m.get("outcome"),
            "code": m.get("code"),
            "predictions_sha256": run.predictions_sha256,
            "metrics": _metrics_json(metrics),
            "missing": [
                c.case_id for c, r in zip(cases, results, strict=True) if r.status == MISSING
            ],
            "failed": [
                {"case_id": c.case_id, "status": r.status, "error": r.error}
                for c, r in zip(cases, results, strict=True)
                if r.status in ("invalid_output", "unavailable")
            ],
            "priority_mistakes": priority_mistakes(cases, results),
        }

    def labels(outcome: Outcome) -> dict[str, Any]:
        p = outcome.prediction
        return {
            "status": outcome.status,
            "category": p.category if p else None,
            "subcategory": p.subcategory if p else None,
            "priority": p.priority_suggestion.level if p else None,
        }

    return {
        "dataset": {"name": dataset.name, "version": dataset.version, "cases": len(cases)},
        "systems": {"a": system(run_a, a), "b": system(run_b, b)},
        "agreement": {
            attribute: agreement(cases, a, b, attribute)
            for attribute in ("category", "subcategory", "priority")
        },
        "cases": [
            {
                "case_id": c.case_id,
                "expected": {
                    "category": c.expected.category,
                    "subcategory": c.expected.subcategory,
                    "priority": c.expected.priority,
                },
                "a": labels(ra),
                "b": labels(rb),
            }
            for c, ra, rb in zip(cases, a, b, strict=True)
        ],
        "limitations": LIMITATIONS,
    }


def _metrics_json(metrics: SystemMetrics) -> dict[str, Any]:
    data = asdict(metrics)
    data["reliability"]["invalid_output_rate"] = metrics.reliability.invalid_output_rate
    data["reliability"]["unavailable_rate"] = metrics.reliability.unavailable_rate
    for key in (
        "latency_p50_ms",
        "latency_p95_ms",
        "latency_max_ms",
        "usage_reported",
        "input_tokens",
        "output_tokens",
    ):
        del data["reliability"][key]  # not compared here; see each run's own report
    return data


def main(argv: list[str] | None = None) -> int:
    from supportpilot.evaluation.compare_report import render_comparison
    from supportpilot.evaluation.run import DEFAULT_DATASET

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--json", type=Path, help="write the JSON report here")
    parser.add_argument("--report", type=Path, help="write the Markdown report here")
    args = parser.parse_args(argv)

    dataset = load_dataset(args.dataset)
    try:
        result = compare(dataset, load_run(args.run_a), load_run(args.run_b))
    except ComparisonError as error:
        print(f"Can't compare: {error}", file=sys.stderr)
        return 2

    data = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    report = render_comparison(result, dataset)
    if args.json:
        args.json.write_text(data, encoding="utf-8")
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    if not (args.json or args.report):
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
