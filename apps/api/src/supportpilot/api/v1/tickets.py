"""`POST /api/v1/tickets/analyze` (docs/api/tickets-analyze.md).

The handler only translates HTTP to the use case and back: validation happens in the request
model, orchestration in `supportpilot.application.analyze_ticket`, error mapping in
`supportpilot.api.errors`.
"""

import time
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from supportpilot.api.dependencies import get_interpretation_provider
from supportpilot.api.errors import ERROR_RESPONSES
from supportpilot.api.v1.schemas import (
    AnalysisMeta,
    AnalyzeTicketRequest,
    AnalyzeTicketResponse,
    InterpretationSection,
    LatencyMs,
)
from supportpilot.application.analyze_ticket import analyze_ticket
from supportpilot.domain.models import TicketText
from supportpilot.domain.ports import InterpretationProvider
from supportpilot.domain.taxonomy import TAXONOMY_VERSION

router = APIRouter(tags=["tickets"])


@router.post("/tickets/analyze", responses=ERROR_RESPONSES)
def analyze(
    request: AnalyzeTicketRequest,
    provider: Annotated[InterpretationProvider, Depends(get_interpretation_provider)],
) -> AnalyzeTicketResponse:
    started = time.perf_counter()
    # The provider sees the ticket text only: no email, no booking reference field.
    analysis = analyze_ticket(TicketText(subject=request.subject, body=request.body), provider)

    return AnalyzeTicketResponse(
        analysis_id=str(uuid.uuid4()),
        external_id=request.external_id,
        interpretation=InterpretationSection(**analysis.interpretation.model_dump()),
        warnings=analysis.warnings,
        meta=AnalysisMeta(
            model=analysis.model,
            prompt_version=analysis.prompt_version,
            taxonomy_version=TAXONOMY_VERSION,
            latency_ms=LatencyMs(
                total=round((time.perf_counter() - started) * 1000),
                llm=analysis.llm_latency_ms,
            ),
            # Token usage and cost arrive with the OpenAI provider; replay uses neither.
            usage=None,
            estimated_cost_usd=None,
        ),
    )
