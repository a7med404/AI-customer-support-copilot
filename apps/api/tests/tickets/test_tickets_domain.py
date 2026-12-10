"""Ticket rules: status, preview and inbox order (docs/api/tickets-inbox.md)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from interpretation.models import Interpretation
from tests.support.decision import decision_with_final
from tests.support.investigation import an_investigation
from tickets.models import (
    AnalysisRecord,
    Ticket,
    TicketStatus,
    TicketSubmission,
    inbox_order,
    preview,
)

INVESTIGATION = an_investigation()
T0 = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)


def ticket(ticket_id: str, minutes: int, priority: str | None, valid_output: dict) -> Ticket:
    analysis = None
    if priority:
        output: dict[str, Any] = {
            **valid_output,
            "priority_suggestion": {"level": priority, "reason": "r"},
        }
        analysis = AnalysisRecord(
            analysis_id="a",
            interpretation=Interpretation.model_validate(output),
            investigation=INVESTIGATION,
            decision=decision_with_final(priority),
            warnings=(),
            model="m",
            prompt_version="p",
            taxonomy_version="1",
            total_latency_ms=1,
            llm_latency_ms=1,
        )
    submission = TicketSubmission(
        channel="email",
        body="b",
        customer_email="a@example.com",
        received_at=T0 + timedelta(minutes=minutes),
    )
    return Ticket(ticket_id, submission, created_at=T0, latest_analysis=analysis)


def test_status_follows_the_latest_analysis(valid_output: dict) -> None:
    assert ticket("t", 0, None, valid_output).status == TicketStatus.NEW
    assert ticket("t", 0, "low", valid_output).status == TicketStatus.ANALYSED


def test_inbox_order(valid_output: dict) -> None:
    tickets = [
        ticket("low-early", 0, "low", valid_output),
        ticket("urgent-late", 50, "urgent", valid_output),
        ticket("new-late", 40, None, valid_output),
        ticket("high", 10, "high", valid_output),
        ticket("urgent-early", 20, "urgent", valid_output),
        ticket("new-early", 30, None, valid_output),
        ticket("normal", 5, "normal", valid_output),
    ]

    assert [t.ticket_id for t in inbox_order(tickets)] == [
        "new-early",  # new first, oldest first: urgency unknown
        "new-late",
        "urgent-early",  # then by priority, oldest first within a level
        "urgent-late",
        "high",
        "normal",
        "low-early",
    ]


def test_inbox_order_is_stable_for_ties(valid_output: dict) -> None:
    a, b = ticket("a", 0, None, valid_output), ticket("b", 0, None, valid_output)
    later = replace(a, created_at=T0 + timedelta(seconds=1))

    assert [t.ticket_id for t in inbox_order([b, a])] == ["a", "b"]
    assert [t.ticket_id for t in inbox_order([later, b])] == ["b", "a"]


def test_preview_collapses_whitespace_and_cuts_at_160() -> None:
    assert preview("  Hello\n\n  there\tfriend ") == "Hello there friend"
    assert preview("x" * 160) == "x" * 160
    assert preview("x" * 161) == "x" * 160 + "…"
