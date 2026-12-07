"""OpenAI interpretation provider (docs/adr/0004-grounding-and-untrusted-input.md).

The only module that imports the OpenAI SDK. It turns one ticket into one Responses API call
and the reply into a `ProviderResult`, or into one of the provider errors in
`supportpilot.domain.errors`:

| What happened | Raised |
|---|---|
| Timeout or connection failure | `ProviderUnavailableError` |
| OpenAI returned an error status (401, 429, 5xx, ...) | `ProviderUnavailableError` |
| Response incomplete, not JSON, or breaks the output contract | `InvalidProviderOutputError` |

Error messages carry the error type, HTTP status and OpenAI request ID, never the SDK's own
message: OpenAI's 401 message repeats part of the API key. The SDK exception is not chained
(`from None`) for the same reason, so a logged traceback can't include it.

Not here yet: structured output, the analysis prompt, retries (the client is built with
`max_retries=0`, so no call is retried behind our back), token usage and cost.
"""

import json

import openai
from openai import OpenAI

from supportpilot.ai.prompts import Prompt, render_ticket
from supportpilot.domain.errors import InvalidProviderOutputError, ProviderUnavailableError
from supportpilot.domain.interpretation import parse_provider_output
from supportpilot.domain.models import TicketText
from supportpilot.domain.ports import ProviderResult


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

        if response.status != "completed":
            raise InvalidProviderOutputError(
                f"OpenAI response is {response.status}, not completed (response {response.id})."
            )
        try:
            data = json.loads(response.output_text)
        except json.JSONDecodeError:
            raise InvalidProviderOutputError(
                f"OpenAI output is not JSON (response {response.id})."
            ) from None
        if not isinstance(data, dict):
            raise InvalidProviderOutputError(
                f"OpenAI output is not a JSON object (response {response.id})."
            )

        return ProviderResult(
            interpretation=parse_provider_output(data),
            # The exact model snapshot that answered, which can be more specific than the
            # configured name.
            model=response.model,
            prompt_version=self._prompt.version,
        )
