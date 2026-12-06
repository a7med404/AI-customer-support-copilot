"""Validation rules of the analyze request (docs/api/tickets-analyze.md#request)."""

from datetime import timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from supportpilot.api.v1.schemas import AnalyzeTicketRequest, Channel

# The contract's example request.
CONTRACT_EXAMPLE: dict[str, Any] = {
    "external_id": "T-10293",
    "channel": "email",
    "subject": "Shuttle not here!!",
    "body": (
        "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for "
        "40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!"
    ),
    "customer_email": "sam.devries@example.com",
    "received_at": "2026-12-06T07:42:00Z",
    "booking_reference": None,
}

REQUIRED_ONLY: dict[str, Any] = {
    "channel": "chat",
    "body": "Where is my refund?",
    "customer_email": "alex@example.org",
    "received_at": "2026-12-06T07:42:00+00:00",
}

_OMIT = object()


def request_with(**changes: Any) -> dict[str, Any]:
    """The contract example with some fields changed, or removed when set to _OMIT."""
    data = {**CONTRACT_EXAMPLE, **changes}
    return {key: value for key, value in data.items() if value is not _OMIT}


def error_for(data: dict[str, Any], field: str) -> dict[str, Any]:
    with pytest.raises(ValidationError) as exc_info:
        AnalyzeTicketRequest.model_validate(data)
    errors = [error for error in exc_info.value.errors() if error["loc"] == (field,)]
    assert errors, f"expected an error on {field!r}, got {exc_info.value.errors()}"
    return errors[0]


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(CONTRACT_EXAMPLE, id="contract example"),
        pytest.param(REQUIRED_ONLY, id="required fields only"),
        pytest.param(request_with(channel="web_form"), id="channel web_form"),
        pytest.param(request_with(channel="chat"), id="channel chat"),
        pytest.param(request_with(external_id=None, subject=None), id="optional fields null"),
        pytest.param(request_with(external_id="a" * 64), id="external_id 64 chars"),
        pytest.param(request_with(external_id="ticket_42-b"), id="external_id underscore hyphen"),
        pytest.param(request_with(subject="s" * 200), id="subject 200 chars"),
        pytest.param(request_with(body="x" * 5000), id="body 5000 chars"),
        pytest.param(request_with(body="   " + "x" * 5000 + "\n"), id="body 5000 after trim"),
        pytest.param(request_with(received_at="2026-12-06T08:42:00+01:00"), id="positive offset"),
        pytest.param(request_with(received_at="2026-12-06T07:42:00.250Z"), id="fractional secs"),
        pytest.param(request_with(booking_reference="PF-48213"), id="booking_reference"),
    ],
)
def test_valid_requests_are_accepted(data: dict[str, Any]) -> None:
    AnalyzeTicketRequest.model_validate(data)


@pytest.mark.parametrize(
    ("data", "field", "error_type"),
    [
        # Required fields
        pytest.param(request_with(channel=_OMIT), "channel", "missing", id="channel missing"),
        pytest.param(request_with(body=_OMIT), "body", "missing", id="body missing"),
        pytest.param(
            request_with(customer_email=_OMIT), "customer_email", "missing", id="email missing"
        ),
        pytest.param(
            request_with(received_at=_OMIT), "received_at", "missing", id="received_at missing"
        ),
        # Unknown fields, including the nested shape the contract no longer uses
        pytest.param(
            request_with(priority="urgent"), "priority", "extra_forbidden", id="unknown field"
        ),
        pytest.param(
            {"ticket": CONTRACT_EXAMPLE}, "ticket", "extra_forbidden", id="nested ticket wrapper"
        ),
        # channel
        pytest.param(request_with(channel="phone"), "channel", "enum", id="channel unknown"),
        pytest.param(request_with(channel="EMAIL"), "channel", "enum", id="channel wrong case"),
        # body
        pytest.param(request_with(body=""), "body", "string_too_short", id="body empty"),
        pytest.param(
            request_with(body="  \n\t "), "body", "string_too_short", id="body whitespace only"
        ),
        pytest.param(request_with(body="x" * 5001), "body", "string_too_long", id="body too long"),
        pytest.param(request_with(body=12345), "body", "string_type", id="body not a string"),
        # subject
        pytest.param(
            request_with(subject="s" * 201), "subject", "string_too_long", id="subject too long"
        ),
        # customer_email
        pytest.param(
            request_with(customer_email="not-an-email"),
            "customer_email",
            "value_error",
            id="email invalid",
        ),
        # received_at
        pytest.param(
            request_with(received_at="2026-12-06T07:42:00"),
            "received_at",
            "time_zone_required",
            id="received_at without offset",
        ),
        pytest.param(
            request_with(received_at="2026-12-06"),
            "received_at",
            "time_zone_required",
            id="received_at date only",
        ),
        pytest.param(
            request_with(received_at=1765006920),
            "received_at",
            "date_time_text_required",
            id="received_at unix timestamp",
        ),
        pytest.param(
            request_with(received_at="yesterday"),
            "received_at",
            None,
            id="received_at not a date",
        ),
        # booking_reference
        pytest.param(
            request_with(booking_reference="PF-4821"),
            "booking_reference",
            "booking_reference_format",
            id="booking_reference 4 digits",
        ),
        pytest.param(
            request_with(booking_reference="PF-482130"),
            "booking_reference",
            "booking_reference_format",
            id="booking_reference 6 digits",
        ),
        pytest.param(
            request_with(booking_reference="pf-48213"),
            "booking_reference",
            "booking_reference_format",
            id="booking_reference lowercase",
        ),
        pytest.param(
            request_with(booking_reference="PF48213"),
            "booking_reference",
            "booking_reference_format",
            id="booking_reference no hyphen",
        ),
        pytest.param(
            request_with(booking_reference="PF-4821３"),
            "booking_reference",
            "booking_reference_format",
            id="booking_reference non-ASCII digit",
        ),
        # external_id
        pytest.param(
            request_with(external_id=""),
            "external_id",
            "external_id_format",
            id="external_id empty",
        ),
        pytest.param(
            request_with(external_id="a" * 65),
            "external_id",
            "external_id_format",
            id="external_id too long",
        ),
        pytest.param(
            request_with(external_id="T 10293"),
            "external_id",
            "external_id_format",
            id="external_id with space",
        ),
        pytest.param(
            request_with(external_id="T/10293"),
            "external_id",
            "external_id_format",
            id="external_id with slash",
        ),
    ],
)
def test_invalid_requests_are_rejected(
    data: dict[str, Any], field: str, error_type: str | None
) -> None:
    error = error_for(data, field)
    if error_type is not None:
        assert error["type"] == error_type


def test_body_is_stored_trimmed() -> None:
    request = AnalyzeTicketRequest.model_validate(request_with(body="  Where is my car?  \n"))
    assert request.body == "Where is my car?"


def test_received_at_keeps_its_offset() -> None:
    request = AnalyzeTicketRequest.model_validate(
        request_with(received_at="2026-12-06T08:42:00+01:00")
    )
    assert request.received_at.utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("booking_reference", "PF-4821", "Must be PF- followed by 5 digits."),
        ("received_at", "2026-12-06T07:42:00", "Must include a time zone offset."),
    ],
)
def test_format_errors_have_clear_messages(field: str, value: str, message: str) -> None:
    assert error_for(request_with(**{field: value}), field)["msg"] == message


def test_channel_values_match_the_contract() -> None:
    assert [channel.value for channel in Channel] == ["email", "web_form", "chat"]
