"""Runs a dataset through any `InterpretationProvider` and scores the results.

Each case goes through the same `analyze_ticket` use case the API uses, so the evaluation
measures what agents would see (including entity normalisation). A provider error on a case is
recorded as a missing prediction; the run continues.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from supportpilot.application.analyze_ticket import analyze_ticket
from supportpilot.domain.errors import InterpretationError
from supportpilot.domain.models import Interpretation
from supportpilot.domain.ports import InterpretationProvider
from supportpilot.domain.taxonomy import (
    TAXONOMY_VERSION,
    Category,
    Intent,
    Priority,
    Sentiment,
    Subcategory,
)
from supportpilot.evaluation.dataset import Dataset, EvaluationCase
from supportpilot.evaluation.metrics import (
    NO_PREDICTION,
    BinaryScore,
    ClassificationReport,
    binary_score,
    classification_report,
    exact_match_rate,
)


class EvaluationError(Exception):
    """The run can't produce meaningful results (for example, replay mode)."""


@dataclass(frozen=True)
class CaseResult:
    case: EvaluationCase
    prediction: Interpretation | None
    error: str | None = None  # error type when the provider failed


@dataclass(frozen=True)
class Metrics:
    category: ClassificationReport
    subcategory: ClassificationReport
    intent: ClassificationReport
    sentiment: ClassificationReport
    priority: ClassificationReport
    urgent: BinaryScore
    booking_reference_accuracy: float


@dataclass(frozen=True)
class EvaluationRun:
    dataset_name: str
    dataset_version: str
    taxonomy_version: str
    model: str | None
    prompt_version: str | None
    started_at: str
    results: tuple[CaseResult, ...]
    metrics: Metrics = field(repr=False)


def evaluate(dataset: Dataset, provider: InterpretationProvider) -> EvaluationRun:
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    results: list[CaseResult] = []
    model: str | None = None
    prompt_version: str | None = None

    for case in dataset.cases:
        try:
            analysis = analyze_ticket(case.ticket, provider)
        except InterpretationError as error:
            results.append(CaseResult(case, None, type(error).__name__))
            continue
        if analysis.model.startswith("replay:"):
            # ADR 0008: replay only re-measures recorded answers; its scores mean nothing.
            raise EvaluationError("Refusing to evaluate replay mode (ADR 0008).")
        model, prompt_version = analysis.model, analysis.prompt_version
        results.append(CaseResult(case, analysis.interpretation))

    return EvaluationRun(
        dataset_name=dataset.name,
        dataset_version=dataset.version,
        taxonomy_version=TAXONOMY_VERSION,
        model=model,
        prompt_version=prompt_version,
        started_at=started_at,
        results=tuple(results),
        metrics=score(results),
    )


def score(results: list[CaseResult] | tuple[CaseResult, ...]) -> Metrics:
    def predicted(attribute: str) -> list[str | None]:
        return [getattr(r.prediction, attribute) if r.prediction else None for r in results]

    def expected(attribute: str) -> list[str]:
        return [getattr(r.case.expected, attribute) for r in results]

    def report(attribute: str, labels: type) -> ClassificationReport:
        return classification_report(expected(attribute), predicted(attribute), list(labels))

    predicted_priority = [
        r.prediction.priority_suggestion.level if r.prediction else None for r in results
    ]
    return Metrics(
        category=report("category", Category),
        subcategory=report("subcategory", Subcategory),
        intent=report("intent", Intent),
        sentiment=report("sentiment", Sentiment),
        priority=classification_report(expected("priority"), predicted_priority, list(Priority)),
        urgent=binary_score(
            [r.case.expected.priority == Priority.URGENT for r in results],
            [None if p is None else p == Priority.URGENT for p in predicted_priority],
        ),
        booking_reference_accuracy=exact_match_rate(
            [r.case.expected.entities.booking_reference for r in results],
            # A missing prediction is wrong even when no reference was expected.
            [
                r.prediction.entities.booking_reference if r.prediction else NO_PREDICTION
                for r in results
            ],
        ),
    )
