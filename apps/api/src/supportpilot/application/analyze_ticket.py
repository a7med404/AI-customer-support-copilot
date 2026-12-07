"""Use case: analyse a ticket (Milestone 2 scope: interpretation only).

Steps, following docs/architecture/grounding.md and ADR 0007:
1. Ask the interpretation provider to read the ticket text (one call, text only).
2. Re-validate its output against the provider output contract.
3. Normalise entities; malformed ones are dropped with a warning.

Business lookups, policy retrieval, escalation rules and next actions join in Milestone 3.
Provider errors (`supportpilot.domain.errors`) propagate to the caller unchanged.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass

from supportpilot.domain.interpretation import normalize_interpretation, parse_provider_output
from supportpilot.domain.models import AnalysisWarning, Interpretation, TicketText
from supportpilot.domain.ports import InterpretationProvider, TokenUsage


@dataclass(frozen=True)
class TicketAnalysis:
    interpretation: Interpretation
    warnings: list[AnalysisWarning]
    model: str
    prompt_version: str
    llm_latency_ms: int
    usage: TokenUsage | None = None
    attempts: int = 1
    estimated_cost_usd: str | None = None


def analyze_ticket(
    ticket: TicketText,
    provider: InterpretationProvider,
    clock: Callable[[], float] = time.perf_counter,
) -> TicketAnalysis:
    started = clock()
    result = provider.interpret(ticket)
    llm_latency_ms = round((clock() - started) * 1000)

    # Providers promise contract-valid output; check again so a faulty provider can't slip an
    # invalid interpretation through (raises InvalidProviderOutputError).
    raw = parse_provider_output(result.interpretation.model_dump(mode="json"))
    interpretation, warnings = normalize_interpretation(raw)

    return TicketAnalysis(
        interpretation=interpretation,
        warnings=warnings,
        model=result.model,
        prompt_version=result.prompt_version,
        llm_latency_ms=llm_latency_ms,
        usage=result.usage,
        attempts=result.attempts,
        estimated_cost_usd=result.estimated_cost_usd,
    )
