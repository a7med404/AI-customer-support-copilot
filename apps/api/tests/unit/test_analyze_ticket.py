"""The analyze-ticket use case, with fake providers (no FastAPI)."""

from collections.abc import Iterator
from typing import Any

import pytest

from supportpilot.application.analyze_ticket import analyze_ticket
from supportpilot.domain.errors import InvalidProviderOutputError, ProviderUnavailableError
from supportpilot.domain.models import RawInterpretation, TicketText, WarningCode
from supportpilot.domain.ports import ProviderResult

TICKET = TicketText(subject="Shuttle", body="The shuttle hasn't come.")


class FixedProvider:
    def __init__(self, result: ProviderResult | Exception) -> None:
        self.result = result

    def interpret(self, ticket: TicketText) -> ProviderResult:
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def result_for(output: dict[str, Any]) -> ProviderResult:
    return ProviderResult(
        interpretation=RawInterpretation.model_validate(output),
        model="fake-model",
        prompt_version="analyze-v1",
    )


def ticking_clock(*times: float) -> Iterator[float]:
    return iter(times)


def test_returns_the_normalised_interpretation(valid_output: dict[str, Any]) -> None:
    valid_output["entities"]["booking_reference"] = "pf48213"

    analysis = analyze_ticket(TICKET, FixedProvider(result_for(valid_output)))

    assert analysis.interpretation.entities.booking_reference == "PF-48213"
    assert analysis.warnings == []
    assert analysis.model == "fake-model"
    assert analysis.prompt_version == "analyze-v1"


def test_dropped_entities_become_warnings(valid_output: dict[str, Any]) -> None:
    valid_output["entities"]["flight_time"] = "99:99"

    analysis = analyze_ticket(TICKET, FixedProvider(result_for(valid_output)))

    assert analysis.interpretation.entities.flight_time is None
    assert [w.code for w in analysis.warnings] == [WarningCode.INVALID_ENTITY_DROPPED]


def test_measures_provider_latency(valid_output: dict[str, Any]) -> None:
    clock = ticking_clock(10.0, 10.25)

    analysis = analyze_ticket(TICKET, FixedProvider(result_for(valid_output)), lambda: next(clock))

    assert analysis.llm_latency_ms == 250


@pytest.mark.filterwarnings(
    "ignore:Pydantic serializer warnings:UserWarning"
)  # deliberately invalid object
def test_revalidates_provider_output(valid_output: dict[str, Any]) -> None:
    broken = ProviderResult.model_construct(
        interpretation=RawInterpretation.model_construct(**(valid_output | {"category": "nope"})),
        model="faulty",
        prompt_version="analyze-v1",
    )

    with pytest.raises(InvalidProviderOutputError):
        analyze_ticket(TICKET, FixedProvider(broken))


@pytest.mark.parametrize(
    "error",
    [ProviderUnavailableError("timeout"), InvalidProviderOutputError("bad"), RuntimeError("bug")],
)
def test_provider_errors_propagate_unchanged(error: Exception) -> None:
    with pytest.raises(type(error)):
        analyze_ticket(TICKET, FixedProvider(error))
