"""Ticket endpoints: the stateless analysis (docs/api/tickets-analyze.md) and the stored
tickets behind the inbox (docs/api/tickets-inbox.md).

Handlers only translate HTTP to the use cases and back: validation happens in the request
model, orchestration in `tickets.use_cases` and `interpretation.analyze`, error mapping in
`core.http_errors`. Each handler is named after the use case it calls.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from core.http_errors import ERROR_RESPONSES, TICKET_ERROR_RESPONSES, ErrorResponse
from decision.models import Decision
from interpretation.provider_interface import InterpretationProvider
from investigation.investigate import BusinessServices
from policies.library import PolicyLibrary
from tickets import use_cases
from tickets.models import AnalysisRecord, Ticket, TicketSubmission, preview
from tickets.schemas import (
    AnalysisMeta,
    AnalyzeTicketRequest,
    AnalyzeTicketResponse,
    ClaimChecksSection,
    DecisionPrioritySection,
    DecisionSection,
    InboxPriority,
    InboxResponse,
    InboxTicket,
    InterpretationSection,
    LatencyMs,
    NextActionSection,
    PoliciesSection,
    PolicyPassageSection,
    RuleFiredSection,
    TicketResponse,
    Usage,
)
from tickets.store import TicketStore

# The provider and store are chosen once, in `create_app`.


def get_interpretation_provider(request: Request) -> InterpretationProvider:
    return request.app.state.interpretation_provider


def get_ticket_store(request: Request) -> TicketStore:
    return request.app.state.ticket_store


def get_business_services(request: Request) -> BusinessServices:
    return request.app.state.business_services


def get_policy_library(request: Request) -> PolicyLibrary:
    return request.app.state.policy_library


router = APIRouter(tags=["tickets"])

Provider = Annotated[InterpretationProvider, Depends(get_interpretation_provider)]
Store = Annotated[TicketStore, Depends(get_ticket_store)]
Services = Annotated[BusinessServices, Depends(get_business_services)]
Policies = Annotated[PolicyLibrary, Depends(get_policy_library)]


@router.post("/tickets/analyze", responses=ERROR_RESPONSES)
def analyze_ticket_text(
    request: AnalyzeTicketRequest, provider: Provider, services: Services, policies: Policies
) -> AnalyzeTicketResponse:
    """Analyses a ticket without storing it: the AI's interpretation, then the investigation
    (verified facts, claim checks, policies)."""
    record = use_cases.record_analysis(submission_from(request), provider, services, policies)
    return analysis_response(record, request.external_id)


@router.post(
    "/tickets",
    status_code=status.HTTP_201_CREATED,
    responses={
        422: ERROR_RESPONSES[422],
        409: {"model": ErrorResponse, "description": "ticket_store_full"},
    },
)
def create_ticket(request: AnalyzeTicketRequest, store: Store) -> TicketResponse:
    return ticket_response(use_cases.create_ticket(submission_from(request), store))


@router.get("/tickets")
def list_inbox(store: Store) -> InboxResponse:
    return InboxResponse(tickets=[_inbox_ticket(ticket) for ticket in use_cases.list_inbox(store)])


@router.get("/tickets/{ticket_id}", responses=TICKET_ERROR_RESPONSES)
def get_ticket(ticket_id: str, store: Store) -> TicketResponse:
    return ticket_response(use_cases.get_ticket(store, ticket_id))


@router.post(
    "/tickets/{ticket_id}/analysis", responses={**ERROR_RESPONSES, **TICKET_ERROR_RESPONSES}
)
def analyze_stored_ticket(
    ticket_id: str, store: Store, provider: Provider, services: Services, policies: Policies
) -> AnalyzeTicketResponse:
    """Analyses a stored ticket and keeps the result, investigation included, as its latest
    analysis."""
    ticket = use_cases.analyze_stored_ticket(store, ticket_id, provider, services, policies)
    assert ticket.latest_analysis is not None
    return analysis_response(ticket.latest_analysis, ticket.submission.external_id)


# Translation between domain objects and the contract's bodies


def submission_from(request: AnalyzeTicketRequest) -> TicketSubmission:
    return TicketSubmission(
        channel=request.channel.value,
        body=request.body,
        customer_email=str(request.customer_email),
        received_at=request.received_at,
        subject=request.subject,
        external_id=request.external_id,
        booking_reference=request.booking_reference,
    )


def analysis_response(record: AnalysisRecord, external_id: str | None) -> AnalyzeTicketResponse:
    found = record.investigation
    return AnalyzeTicketResponse(
        analysis_id=record.analysis_id,
        external_id=external_id,
        interpretation=InterpretationSection(**record.interpretation.model_dump()),
        verified_facts=found.verified_facts,
        claim_checks=ClaimChecksSection(checks=list(found.claim_checks)),
        policies=PoliciesSection(
            status=found.policies.status,
            passages=[
                PolicyPassageSection(
                    document_id=p.policy_id,
                    title=p.policy_title,
                    passage_id=p.passage_id,
                    text=p.text,
                    score=p.score,
                )
                for p in found.policies.passages
            ],
        ),
        decision=decision_section(record.decision),
        # The interpretation's warnings first, then the investigation's, each in its own order.
        warnings=[*record.warnings, *found.warnings],
        meta=AnalysisMeta(
            model=record.model,
            prompt_version=record.prompt_version,
            taxonomy_version=record.taxonomy_version,
            latency_ms=LatencyMs(total=record.total_latency_ms, llm=record.llm_latency_ms),
            usage=(
                Usage(
                    input_tokens=record.usage.input_tokens,
                    output_tokens=record.usage.output_tokens,
                )
                if record.usage
                else None
            ),
            estimated_cost_usd=record.estimated_cost_usd,
            policy_version=found.policies.policy_version,
            rules_version=record.decision.rules_version,
        ),
    )


def decision_section(decision: Decision) -> DecisionSection:
    """The contract's fields only: evidence, ai_counted_as and r6_noted stay internal."""
    return DecisionSection(
        priority=DecisionPrioritySection(
            final=decision.priority.final,
            ai_suggestion=decision.priority.ai_suggestion,
            rules_fired=[
                RuleFiredSection(rule_id=r.rule_id, raised_to=r.raised_to, reason=r.reason)
                for r in decision.priority.rules_fired
            ],
        ),
        next_action=NextActionSection(
            action=decision.next_action.action,
            rule_id=decision.next_action.rule_id,
            reason=decision.next_action.reason,
        ),
    )


def ticket_response(ticket: Ticket) -> TicketResponse:
    s = ticket.submission
    analysis = ticket.latest_analysis
    return TicketResponse(
        ticket_id=ticket.ticket_id,
        external_id=s.external_id,
        channel=s.channel,
        subject=s.subject,
        body=s.body,
        customer_email=s.customer_email,
        received_at=s.received_at,
        booking_reference=s.booking_reference,
        created_at=ticket.created_at,
        status=ticket.status,
        latest_analysis=analysis_response(analysis, s.external_id) if analysis else None,
    )


def _inbox_ticket(ticket: Ticket) -> InboxTicket:
    s = ticket.submission
    analysis = ticket.latest_analysis
    interpretation = analysis.interpretation if analysis else None
    return InboxTicket(
        ticket_id=ticket.ticket_id,
        external_id=s.external_id,
        channel=s.channel,
        subject=s.subject,
        preview=preview(s.body),
        customer_email=s.customer_email,
        received_at=s.received_at,
        status=ticket.status,
        category=interpretation.category if interpretation else None,
        subcategory=interpretation.subcategory if interpretation else None,
        # The final priority, after the escalation rules (docs/api/tickets-inbox.md).
        priority=(
            InboxPriority(level=analysis.decision.priority.final, source="rules")
            if analysis
            else None
        ),
    )
