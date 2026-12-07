"""OpenAI interpretation provider (docs/adr/0004-grounding-and-untrusted-input.md).

The only module that imports the OpenAI SDK. It turns one ticket into one Responses API call
and the reply into a `ProviderResult`, or into one of the provider errors in
`supportpilot.domain.errors`:

| What happened | Raised |
|---|---|
| Timeout or connection failure | `ProviderUnavailableError` |
| OpenAI returned an error status (401, 429, 5xx, ...) | `ProviderUnavailableError` |
| The model refused, or the response was cut off | `InvalidProviderOutputError` |
| Output not JSON, or breaks the output contract | `InvalidProviderOutputError` |

Structured output: the request carries the output contract's JSON schema (generated from
`RawInterpretation`) in strict mode, so OpenAI constrains the reply to that shape. The schema
can't express every rule (a subcategory must belong to its category; entity formats), so the
reply is still validated in full here and again by the use case.

Error messages carry the error type, HTTP status and OpenAI request ID, never the SDK's own
message: OpenAI's 401 message repeats part of the API key. The SDK exception is not chained
(`from None`) for the same reason, so a logged traceback can't include it.

Token usage is passed on exactly as OpenAI reports it (the evaluation records it; the API's
`meta.usage` doesn't show it yet). Not here yet: retries (the client is built with
`max_retries=0`, so no call is retried behind our back) and cost.
"""

import json
from typing import Any

import openai
from openai import OpenAI
from openai.types.responses import Response

from supportpilot.ai.prompts import Prompt, render_ticket
from supportpilot.domain.errors import InvalidProviderOutputError, ProviderUnavailableError
from supportpilot.domain.interpretation import parse_provider_output
from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult, TokenUsage

OUTPUT_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "name": "ticket_interpretation",
    "schema": RawInterpretation.model_json_schema(),
    "strict": True,
}
"""The Responses API `text.format` for the output contract."""


def build_openai_client(api_key: str, timeout_seconds: float) -> OpenAI:
    """The SDK client: explicit key (not read from the environment here), and no SDK retries."""
    return OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=0)


class OpenAIInterpretationProvider:
    """An `InterpretationProvider` that asks an OpenAI model to read the ticket."""

    def __init__(self, client: OpenAI, model: str, prompt: Prompt) -> None:
        self._client = client
        self._model = model
        self._prompt = prompt

    def interpret(self, ticket: TicketText) -> ProviderResult:
        try:
            response = self._client.responses.create(
                model=self._model,
                instructions=self._prompt.instructions,
                input=render_ticket(ticket),
                text={"format": OUTPUT_FORMAT},
            )
        except openai.APITimeoutError:
            raise ProviderUnavailableError("OpenAI request timed out.") from None
        except openai.APIConnectionError:
            raise ProviderUnavailableError("Could not connect to OpenAI.") from None
        except openai.APIStatusError as error:
            # OpenAI's error code (e.g. insufficient_quota vs rate_limit_exceeded, both 429)
            # says what to fix; it is a short identifier, never the message or key.
            code = f", {error.code}" if error.code else ""
            raise ProviderUnavailableError(
                f"OpenAI returned HTTP {error.status_code} ({type(error).__name__}{code}, "
                f"request {error.request_id})."
            ) from None
        except openai.APIError as error:
            raise ProviderUnavailableError(
                f"OpenAI call failed ({type(error).__name__})."
            ) from None

        _check_finished(response)
        try:
            data = json.loads(response.output_text)
        except json.JSONDecodeError:
            raise InvalidProviderOutputError(
                f"OpenAI output is not JSON (response {response.id}).", kind="not_json"
            ) from None
        if not isinstance(data, dict):
            raise InvalidProviderOutputError(
                f"OpenAI output is not a JSON object (response {response.id}).", kind="not_json"
            )

        return ProviderResult(
            interpretation=parse_provider_output(data),
            # The exact model snapshot that answered, which can be more specific than the
            # configured name.
            model=response.model,
            prompt_version=self._prompt.version,
            usage=_usage(response),
        )


def _usage(response: Response) -> TokenUsage | None:
    """Token counts exactly as OpenAI reported them, or None when the response has none."""
    if response.usage is None:
        return None
    return TokenUsage(
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        total_tokens=response.usage.total_tokens,
    )


def _check_finished(response: Response) -> None:
    """A refusal or a cut-off reply is not an interpretation: say which it was."""
    for item in response.output:
        if item.type == "message" and any(part.type == "refusal" for part in item.content):
            # The refusal text isn't included: it can quote the ticket.
            raise InvalidProviderOutputError(
                f"OpenAI model refused (response {response.id}).", kind="refusal"
            )
    if response.status != "completed":
        reason = response.incomplete_details.reason if response.incomplete_details else None
        detail = f": {reason}" if reason else ""
        raise InvalidProviderOutputError(
            f"OpenAI response is {response.status}{detail} (response {response.id}).",
            kind="truncated",
        )
