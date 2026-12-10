"""Shared wording and evidence for decision reasons (docs/product/ticket-taxonomy.md, reason
templates). Reasons keep trust levels apart: what the records verified, what the customer
reports (as read by the AI), and what is unknown. Times are shown as "2026-12-06 06:00 UTC"."""

from datetime import UTC, datetime

from decision.models import Evidence
from decision.situation import BookingSituation, Situation
from investigation.models import FactReason, ReferenceOrigin


def utc(moment: datetime) -> str:
    return f"{moment.astimezone(UTC):%Y-%m-%d %H:%M} UTC"


ORIGIN_TEXT = {
    ReferenceOrigin.EXTRACTED: "from the customer's message",
    ReferenceOrigin.REQUEST_FIELD: "entered with the ticket",
}


def why_booking_is_unknown(s: Situation) -> str:
    """Why the booking can't be relied on, without guessing at a cause. Covers no reference,
    a malformed one, a reference that matches no booking, a service outage and inconsistent
    times, each in its own words."""
    if s.booking == BookingSituation.SERVICE_DOWN:
        return "the booking service is unavailable, so the booking is unknown"
    if s.booking == BookingSituation.NOT_FOUND:
        reference = s.reference_used
        assert reference is not None  # a lookup that found nothing always has its key
        return (
            f"booking reference {reference.value} ({ORIGIN_TEXT[reference.origin]}) "
            "matches no booking, so the booking can't be verified"
        )
    if s.booking == BookingSituation.MISSING_REFERENCE:
        if s.booking_fact.reason == FactReason.INVALID_BOOKING_REFERENCE:
            return "the booking reference given isn't valid, so the booking can't be verified"
        return "no booking reference was given, so the booking can't be verified"
    reference = s.booking_fact.data.reference if s.booking_fact.data else "the booking"
    return (
        f"booking {reference} is confirmed, but its times are inconsistent, "
        "so whether it's active is unknown"
    )


# Evidence builders


def label_evidence(s: Situation, *fields: str) -> tuple[Evidence, ...]:
    values = {"category": s.category, "subcategory": s.subcategory, "intent": s.intent}
    return tuple(
        Evidence(kind="ai_label", path=f"interpretation.{name}", value=str(values[name]))
        for name in fields
    )


def booking_lookup_evidence(s: Situation) -> tuple[Evidence, ...]:
    """How the booking lookup ended, and the key it used: provenance for the booking."""
    fact = s.booking_fact
    items = [Evidence(kind="lookup", path="verified_facts.booking.status", value=fact.status)]
    if fact.reason is not None:
        items.append(
            Evidence(kind="lookup", path="verified_facts.booking.reason", value=fact.reason)
        )
    if fact.retrieved_at is not None:
        items.append(
            Evidence(
                kind="lookup",
                path="verified_facts.booking.retrieved_at",
                value=utc(fact.retrieved_at),
            )
        )
    if s.reference_used is not None:
        # A lookup key, not a fact: typed by the agent (request) or read by the AI (ai_label).
        kind = "request" if s.reference_used.origin == ReferenceOrigin.REQUEST_FIELD else "ai_label"
        items.append(
            Evidence(
                kind=kind,
                path="verified_facts.booking_reference_used",
                value=f"{s.reference_used.value} ({s.reference_used.origin})",
            )
        )
    return tuple(items)


def booking_record_evidence(s: Situation, *fields: str) -> tuple[Evidence, ...]:
    data = s.booking_fact.data
    assert data is not None
    values = {
        "booking_status": str(data.booking_status),
        "starts_at": utc(data.starts_at),
        "ends_at": utc(data.ends_at),
        "reference": data.reference,
        "operator": data.car_park.operator,
    }
    paths = {"operator": "verified_facts.booking.data.car_park.operator"}
    return tuple(
        Evidence(
            kind="verified_fact",
            path=paths.get(name, f"verified_facts.booking.data.{name}"),
            value=values[name],
        )
        for name in fields
    )


def received_evidence(s: Situation) -> Evidence:
    return Evidence(kind="request", path="received_at", value=utc(s.received_at))


def policy_evidence(s: Situation) -> tuple[Evidence, ...]:
    """Retrieved passage IDs: ParkFly's wording for the agent, never proof of a fact."""
    return tuple(
        Evidence(kind="policy", path=f"policies.passages[{n}]", value=passage)
        for n, passage in enumerate(s.policy_passages)
    )
