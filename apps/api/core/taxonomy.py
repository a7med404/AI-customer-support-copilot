"""Ticket labels, as defined in docs/product/ticket-taxonomy.md (the single source).

Any change to these values is a taxonomy change: update the document, bump TAXONOMY_VERSION,
and regenerate replay recordings.
"""

from enum import StrEnum

TAXONOMY_VERSION = "1"


class Category(StrEnum):
    BOOKING = "booking"
    CANCELLATION = "cancellation"
    REFUND = "refund"
    PAYMENT = "payment"
    ARRIVAL_ACCESS = "arrival_access"
    VEHICLE_RETURN = "vehicle_return"
    DAMAGE_INCIDENT = "damage_incident"
    GENERAL = "general"
    OTHER = "other"


class Subcategory(StrEnum):
    CHANGE_DATES = "change_dates"
    CHANGE_CAR_PARK = "change_car_park"
    CONFIRMATION_MISSING = "confirmation_missing"
    BOOKING_DETAILS = "booking_details"
    CANCEL_REQUEST = "cancel_request"
    CANCELLATION_TERMS = "cancellation_terms"
    REFUND_STATUS = "refund_status"
    REFUND_REQUEST = "refund_request"
    REFUND_AMOUNT_DISPUTE = "refund_amount_dispute"
    DOUBLE_CHARGE = "double_charge"
    PAYMENT_FAILED = "payment_failed"
    WRONG_AMOUNT = "wrong_amount"
    INVOICE_REQUEST = "invoice_request"
    CANNOT_FIND_CAR_PARK = "cannot_find_car_park"
    SHUTTLE_NOT_ARRIVED = "shuttle_not_arrived"
    ENTRY_REFUSED = "entry_refused"
    VEHICLE_NOT_READY = "vehicle_not_ready"
    KEYS_ISSUE = "keys_issue"
    EXTRA_CHARGE_ON_RETURN = "extra_charge_on_return"
    VEHICLE_DAMAGE = "vehicle_damage"
    VEHICLE_BREAK_IN = "vehicle_break_in"
    VEHICLE_THEFT = "vehicle_theft"
    LOST_PROPERTY = "lost_property"
    GENERAL_QUESTION = "general_question"
    ACCOUNT_ACCESS = "account_access"
    FEEDBACK = "feedback"
    UNCLASSIFIABLE = "unclassifiable"
    SPAM = "spam"


S = Subcategory
SUBCATEGORIES: dict[Category, frozenset[Subcategory]] = {
    Category.BOOKING: frozenset(
        {S.CHANGE_DATES, S.CHANGE_CAR_PARK, S.CONFIRMATION_MISSING, S.BOOKING_DETAILS}
    ),
    Category.CANCELLATION: frozenset({S.CANCEL_REQUEST, S.CANCELLATION_TERMS}),
    Category.REFUND: frozenset({S.REFUND_STATUS, S.REFUND_REQUEST, S.REFUND_AMOUNT_DISPUTE}),
    Category.PAYMENT: frozenset(
        {S.DOUBLE_CHARGE, S.PAYMENT_FAILED, S.WRONG_AMOUNT, S.INVOICE_REQUEST}
    ),
    Category.ARRIVAL_ACCESS: frozenset(
        {S.CANNOT_FIND_CAR_PARK, S.SHUTTLE_NOT_ARRIVED, S.ENTRY_REFUSED}
    ),
    Category.VEHICLE_RETURN: frozenset(
        {S.VEHICLE_NOT_READY, S.KEYS_ISSUE, S.EXTRA_CHARGE_ON_RETURN}
    ),
    Category.DAMAGE_INCIDENT: frozenset(
        {S.VEHICLE_DAMAGE, S.VEHICLE_BREAK_IN, S.VEHICLE_THEFT, S.LOST_PROPERTY}
    ),
    Category.GENERAL: frozenset({S.GENERAL_QUESTION, S.ACCOUNT_ACCESS, S.FEEDBACK}),
    Category.OTHER: frozenset({S.UNCLASSIFIABLE, S.SPAM}),
}
del S


class Intent(StrEnum):
    GET_INFORMATION = "get_information"
    GET_STATUS = "get_status"
    CHANGE_BOOKING = "change_booking"
    CANCEL = "cancel"
    GET_REFUND = "get_refund"
    REPORT_PROBLEM = "report_problem"
    COMPLAIN = "complain"
    GET_DOCUMENT = "get_document"
    NONE = "none"


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    VERY_NEGATIVE = "very_negative"


class Priority(StrEnum):
    URGENT = "urgent"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class DateRole(StrEnum):
    START = "start"
    END = "end"
    TRAVEL = "travel"
    OTHER = "other"
