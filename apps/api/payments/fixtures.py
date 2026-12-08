"""Mock payment and refund services over the synthetic fixtures. The fixtures are loaded and
checked together by `bookings.fixtures.load_business_fixtures`, because every payment and
refund points at a booking."""

from bookings.fixtures import BusinessFixtures, fail_if_simulated
from payments.models import PaymentRecord, RefundRecord


class FixturePaymentLookup:
    """A `PaymentLookup` over the fixtures."""

    def __init__(self, fixtures: BusinessFixtures) -> None:
        self._fixtures = fixtures

    def payment_for(self, booking_id: str) -> PaymentRecord | None:
        fail_if_simulated(
            "payment_service", self._fixtures.simulations.payment_service.get(booking_id)
        )
        return self._fixtures.payments.get(booking_id)


class FixtureRefundLookup:
    """A `RefundLookup` over the fixtures."""

    def __init__(self, fixtures: BusinessFixtures) -> None:
        self._fixtures = fixtures

    def refunds_for(self, booking_id: str) -> tuple[RefundRecord, ...]:
        fail_if_simulated(
            "refund_service", self._fixtures.simulations.refund_service.get(booking_id)
        )
        return self._fixtures.refunds.get(booking_id, ())
