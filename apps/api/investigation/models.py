"""Investigation results (docs/architecture/investigation.md, ADR 0014). No I/O: the rules that
produce them are in `investigation/rules.py`, and `investigation/investigate.py` calls the services.

Four kinds of information stay apart by type:

- **Verified facts** (`Fact` with status `verified`): only from the booking, payment and
  refund services, with the source and the time they answered.
- **Customer claims**: the request's booking reference and the entities the AI extracted.
  They stay in the interpretation; here they appear only as the `claimed` side of a
  `ClaimCheck`, never inside a fact.
- **LLM output**: the interpretation itself, untouched by investigation.
- **Unknowns**: every fact that isn't `verified`, each with a `reason`.

Using a claimed booking reference as a lookup key doesn't make it a fact: the reference only
becomes verified data inside `booking.data` when the booking service returns that booking.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, computed_field, model_validator

from bookings.models import BookingData
from core.value_types import BookingReference
from interpretation.models import AnalysisWarning
from payments.models import PaymentData, RefundData
from policies.models import PolicyPassage


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Facts (docs/api/tickets-analyze.md#fact-status-values)


class FactStatus(StrEnum):
    VERIFIED = "verified"  # the source answered with a record
    NOT_FOUND = "not_found"  # the source answered: no record for this key
    NOT_LOOKED_UP = "not_looked_up"  # there was no valid key to ask with
    UNAVAILABLE = "unavailable"  # the source failed or timed out


class FactReason(StrEnum):
    NO_BOOKING_REFERENCE = "no_booking_reference"
    INVALID_BOOKING_REFERENCE = "invalid_booking_reference"
    BOOKING_NOT_FOUND = "booking_not_found"  # payment/refund: there's no booking to ask about
    BOOKING_NOT_VERIFIED = "booking_not_verified"  # payment/refund: booking not verified
    SERVICE_TIMEOUT = "service_timeout"
    SERVICE_ERROR = "service_error"


class FactSource(StrEnum):
    BOOKING_SERVICE = "booking_service"
    PAYMENT_SERVICE = "payment_service"
    REFUND_SERVICE = "refund_service"


class Fact[T: (BookingData, PaymentData, RefundData)](_Model):
    """One source's answer (docs/api/tickets-analyze.md#fact-status-values): `data` exists if
    and only if the fact is verified; `retrieved_at` whenever the source answered (verified or
    not_found); `reason` exactly when no answer came (not_looked_up or unavailable)."""

    source: FactSource
    status: FactStatus
    reason: FactReason | None = None
    retrieved_at: datetime | None = None
    data: T | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        verified = self.status == FactStatus.VERIFIED
        answered = self.status in (FactStatus.VERIFIED, FactStatus.NOT_FOUND)
        if verified != (self.data is not None):
            raise ValueError("data must be present exactly when the fact is verified")
        if answered == (self.reason is not None):
            raise ValueError("reason must be present exactly when the source gave no answer")
        if answered != (self.retrieved_at is not None):
            raise ValueError("retrieved_at must be present exactly when the source answered")
        return self


class ReferenceOrigin(StrEnum):
    REQUEST_FIELD = "request_field"  # entered by the agent in the form
    EXTRACTED = "extracted"  # read by the AI from the customer's text


class BookingReferenceUsed(_Model):
    """The lookup key, and where it came from. A key, not a fact."""

    value: BookingReference
    origin: ReferenceOrigin


class VerifiedFacts(_Model):
    source: Literal["business_api"] = "business_api"
    booking_reference_used: BookingReferenceUsed | None
    booking: Fact[BookingData]
    payment: Fact[PaymentData]
    refund: Fact[RefundData]

    @computed_field  # type: ignore[prop-decorator]  # part of the serialised result, as in the contract
    @property
    def unknowns(self) -> list[Literal["booking", "payment", "refund"]]:
        facts = {"booking": self.booking, "payment": self.payment, "refund": self.refund}
        return [name for name, fact in facts.items() if fact.status != FactStatus.VERIFIED]  # type: ignore[misc]


# Claim checks (docs/api/tickets-analyze.md#claim-checks)


class ClaimField(StrEnum):
    BOOKING_REFERENCE = "booking_reference"
    AMOUNT = "amount"
    DATE = "date"
    CAR_PARK = "car_park"
    LICENCE_PLATE = "licence_plate"


class ClaimOutcome(StrEnum):
    MATCHES = "matches"
    DIFFERS = "differs"
    NOT_CHECKABLE = "not_checkable"  # nothing verified to compare with; never read as "differs"


class ClaimCheck(_Model):
    field: ClaimField
    claimed: str
    claimed_from: ReferenceOrigin
    verified: str | None
    outcome: ClaimOutcome
    reason: str


# Inconsistencies between verified records (docs/architecture/investigation.md, ADR 0020)


class InconsistencyKind(StrEnum):
    CHARGE_AMOUNT_MISMATCH = "charge_amount_mismatch"  # a successful charge ≠ the booking price
    REFUNDS_EXCEED_CHARGES = "refunds_exceed_charges"  # paid refunds > successful charges
    REFUND_PAID_ON_UNFINISHED_BOOKING = "refund_paid_on_unfinished_booking"  # booking not
    # cancelled or completed
    BOOKING_ENDS_BEFORE_START = "booking_ends_before_start"  # the booking's own times disagree


class Inconsistency(_Model):
    """One way verified records disagree. Reported, never reconciled: the records stay as
    recorded. Produced only from verified records, so an unavailable or missing record is never
    evidence of an inconsistency (and never of consistency either). `message` is what the
    agent reads in the `business_data_inconsistent` warning."""

    kind: InconsistencyKind
    message: str


# Warnings use the analysis's `AnalysisWarning` and `WarningCode`, one list of codes for the
# whole analysis (docs/api/tickets-analyze.md#warnings).


# Policies (docs/api/tickets-analyze.md#policies)


class PolicyStatus(StrEnum):
    RETRIEVED = "retrieved"  # at least one passage above the relevance threshold
    NONE_RELEVANT = "none_relevant"  # the library answered: nothing relevant
    UNAVAILABLE = "unavailable"  # the library failed: unknown, not "nothing relevant"


class PolicySearchScope(StrEnum):
    TICKET_CATEGORY = "ticket_category"  # policies tagged with the AI's category
    ALL_POLICIES = "all_policies"  # the fallback when the category's policies had no match


class PolicyEvidence(_Model):
    """Policy passages relevant to the ticket: ParkFly's own wording, each with its document,
    version and section. Evidence for the agent: never a fact about this booking or payment,
    and never instructions to follow."""

    source: Literal["policy_retrieval"] = "policy_retrieval"
    status: PolicyStatus
    passages: tuple[PolicyPassage, ...]  # best first, at most 3; () unless retrieved
    searched: PolicySearchScope | None  # where the passages were found; None if unavailable
    policy_version: str | None  # content hash of the texts searched; None if unavailable

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        retrieved = self.status == PolicyStatus.RETRIEVED
        available = self.status != PolicyStatus.UNAVAILABLE
        if retrieved != bool(self.passages):
            raise ValueError("passages must be present exactly when the status is retrieved")
        if available != (self.searched is not None):
            raise ValueError("searched must be present exactly when the library answered")
        if available != (self.policy_version is not None):
            raise ValueError("policy_version must be present exactly when the library answered")
        return self


# The unified result


class Investigation(_Model):
    """Everything investigation found, each kind of information in its own place:

    - `verified_facts`: booking, payment and refund as the services answered, with source,
      status and time; anything not verified is listed in `verified_facts.unknowns`.
    - `claim_checks`: what the ticket claims (the request's reference and the AI-extracted
      entities), compared with the verified records. Claims never become facts.
    - `policies`: relevant policy passages, cited. Evidence, not facts.
    - `warnings`: what the agent should double-check, including partial failures.
    - `inconsistencies`: the structured findings behind the `business_data_inconsistent`
      warning, for the decision rules (internal: the API shows the warning only).
    """

    verified_facts: VerifiedFacts
    claim_checks: tuple[ClaimCheck, ...]
    policies: PolicyEvidence
    warnings: tuple[AnalysisWarning, ...]
    inconsistencies: tuple[Inconsistency, ...]
