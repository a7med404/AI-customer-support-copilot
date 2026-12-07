"""Runs a dataset through any `InterpretationProvider` and scores the results.

Each case goes through the same `analyze_ticket` use case the API uses, so the evaluation
measures what agents would see (including entity normalisation). The provider sees only the
ticket's subject and body (`EvaluationCase.ticket`), never the expected labels.

Every case produces a `CaseResult`, including failures: an invalid output or an unavailable
provider is recorded with its status and error, and counts as a wrong answer when scored.
Nothing is skipped. The run stops instead of scoring meaningless results when:

- the provider is the replay provider (ADR 0008: it would only re-measure recorded answers);
- a case has no replay recording (a replay provider slipped through);
- `MAX_CONSECUTIVE_UNAVAILABLE` cases in a row find the provider unavailable (a bad key, no
  credit or a wrong model name, which would otherwise "complete" with near-zero scores).
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.application.analyze_ticket import analyze_ticket
from supportpilot.domain.errors import (
    InvalidProviderOutputError,
    NoReplayRecordingError,
    ProviderUnavailableError,
)
from supportpilot.domain.models import AnalysisWarning, Interpretation
from supportpilot.domain.ports import InterpretationProvider, TokenUsage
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
    Reliability,
    binary_score,
    classification_report,
    exact_match_rate,
    reliability,
)

MAX_CONSECUTIVE_UNAVAILABLE = 3


class EvaluationError(Exception):
    """The run can't produce meaningful results (for example, replay mode)."""


class EvaluationAborted(EvaluationError):
    """The run stopped part-way. `results` holds the cases finished before it stopped."""

    def __init__(self, message: str, results: tuple["CaseResult", ...]) -> None:
        super().__init__(message)
        self.results = results


class CaseStatus(StrEnum):
    OK = "ok"
    INVALID_OUTPUT = "invalid_output"  # InvalidProviderOutputError
    UNAVAILABLE = "unavailable"  # ProviderUnavailableError


@dataclass(frozen=True)
class CaseResult:
    case: EvaluationCase
    prediction: Interpretation | None
    status: CaseStatus
    latency_ms: int  # wall time of the whole analysis, failures included
    model: str | None = None  # the model that answered (None when it failed)
    prompt_version: str | None = None
    usage: TokenUsage | None = None  # as reported by the provider; None if not reported
    attempts: int | None = None  # model calls, retries included (None: the provider didn't say)
    estimated_cost_usd: str | None = None
    warnings: tuple[AnalysisWarning, ...] = ()
    error: str | None = None  # error type when the provider failed
    error_kind: str | None = None  # InvalidProviderOutputError.kind (refusal, truncated, ...)
    error_detail: str | None = None  # its message (synthetic data only, so safe to keep)


@dataclass(frozen=True)
class Metrics:
    category: ClassificationReport
    subcategory: ClassificationReport
    intent: ClassificationReport
    sentiment: ClassificationReport
    priority: ClassificationReport
    urgent: BinaryScore
    booking_reference_accuracy: float
    reliability: Reliability


@dataclass(frozen=True)
class EvaluationRun:
    dataset_name: str
    dataset_version: str
    taxonomy_version: str
    model: str | None  # the model of the last successful case (each case records its own)
    prompt_version: str | None
    started_at: str
    results: tuple[CaseResult, ...]
    metrics: Metrics = field(repr=False)


def check_provider(provider: InterpretationProvider) -> None:
    """Refuses providers whose results would be meaningless. Call before any paid call."""
    if isinstance(provider, ReplayInterpretationProvider):
        raise EvaluationError("Refusing to evaluate the replay provider (ADR 0008).")


def evaluate(
    dataset: Dataset,
    provider: InterpretationProvider,
    on_result: Callable[[CaseResult], None] | None = None,
    clock: Callable[[], float] = time.perf_counter,
) -> EvaluationRun:
    """Runs every case. `on_result` sees each result as soon as it exists (to save it)."""
    check_provider(provider)
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    results: list[CaseResult] = []
    unavailable_in_a_row = 0

    for case in dataset.cases:
        result = _run_case(case, provider, clock)
        if result.model is not None and result.model.startswith("replay:"):
            # Second guard, for replay behind another wrapper.
            raise EvaluationAborted(
                "Refusing to evaluate replay output (ADR 0008).", tuple(results)
            )
        results.append(result)
        if on_result:
            on_result(result)

        unavailable_in_a_row = (
            unavailable_in_a_row + 1 if result.status == CaseStatus.UNAVAILABLE else 0
        )
        if unavailable_in_a_row >= MAX_CONSECUTIVE_UNAVAILABLE:
            raise EvaluationAborted(
                f"Provider unavailable for {unavailable_in_a_row} cases in a row "
                f"(last: {result.error_detail}). Check the key, credit and model.",
                tuple(results),
            )

    last_ok = next((r for r in reversed(results) if r.status == CaseStatus.OK), None)
    return EvaluationRun(
        dataset_name=dataset.name,
        dataset_version=dataset.version,
        taxonomy_version=TAXONOMY_VERSION,
        model=last_ok.model if last_ok else None,
        prompt_version=last_ok.prompt_version if last_ok else None,
        started_at=started_at,
        results=tuple(results),
        metrics=score(results),
    )


def _run_case(
    case: EvaluationCase, provider: InterpretationProvider, clock: Callable[[], float]
) -> CaseResult:
    started = clock()

    def elapsed_ms() -> int:
        return round((clock() - started) * 1000)

    try:
        # Only the ticket text goes in; the expected labels stay in `case`.
        analysis = analyze_ticket(case.ticket, provider)
    except NoReplayRecordingError as error:
        raise EvaluationError(
            "A case has no replay recording: the provider is replaying (ADR 0008)."
        ) from error
    except InvalidProviderOutputError as error:
        return _failed(case, CaseStatus.INVALID_OUTPUT, error, elapsed_ms())
    except ProviderUnavailableError as error:
        return _failed(case, CaseStatus.UNAVAILABLE, error, elapsed_ms())

    return CaseResult(
        case=case,
        prediction=analysis.interpretation,
        status=CaseStatus.OK,
        latency_ms=elapsed_ms(),
        model=analysis.model,
        prompt_version=analysis.prompt_version,
        usage=analysis.usage,
        attempts=analysis.attempts,
        estimated_cost_usd=analysis.estimated_cost_usd,
        warnings=tuple(analysis.warnings),
    )


def _failed(case: EvaluationCase, status: CaseStatus, error: Exception, latency: int) -> CaseResult:
    return CaseResult(
        case=case,
        prediction=None,
        status=status,
        latency_ms=latency,
        error=type(error).__name__,
        error_kind=getattr(error, "kind", None),
        attempts=getattr(error, "attempts", None),
        error_detail=str(error),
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
        reliability=reliability(
            [r.status.value for r in results],
            [r.latency_ms for r in results if r.status == CaseStatus.OK],
            [r.usage for r in results if r.status == CaseStatus.OK],
        ),
    )
