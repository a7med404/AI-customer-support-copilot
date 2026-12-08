"""OpenAI interpretation provider (docs/adr/0004-grounding-and-untrusted-input.md).

The only module that imports the OpenAI SDK. It turns one ticket into Responses API calls and
the reply into a `ProviderResult`, or into one of the provider errors in
`core.errors`:

| What happened | Retried | Then raised |
|---|---|---|
| Timeout, connection error, rate limit, 5xx | Up to 2 times, with backoff | Unavailable |
| Other status (401/403/404/400, quota used up) | No: retrying can't help | Unavailable |
| Output not JSON, or breaks the contract | Once, saying what was wrong | Invalid output |
| The model refused, or the reply was cut off | No | Invalid output |

Unavailable is `ProviderUnavailableError` (503 `llm_unavailable`); invalid output is
`InvalidProviderOutputError` (502 `llm_invalid_output`).

(The retry counts come from the architecture's failure table, docs/architecture/overview.md.)

Structured output: each request carries the output contract's JSON schema (generated from
`RawInterpretation`) in strict mode. The schema can't express every rule (a subcategory must
belong to its category; entity formats), so replies are still validated in full here and again
by the use case.

A result reports how many calls it took (`attempts`), the tokens of all of them added up, and
an estimated cost when a price for the model is configured (never guessed). A raised error
carries `attempts` too. Error messages carry the error type, HTTP status, OpenAI error code and
request ID, never the SDK's own message (OpenAI's 401 message repeats part of the API key); the
SDK exception is not chained (`from None`), so a logged traceback can't include it either.
"""

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import openai
from openai import OpenAI
from openai.types.responses import Response

from core.config import Settings
from core.errors import InvalidProviderOutputError, ProviderUnavailableError
from interpretation.models import RawInterpretation, TicketText
from interpretation.output_validation import parse_provider_output
from interpretation.prompts import ANALYZE_PROMPT, Prompt, render_ticket
from interpretation.provider_interface import ProviderResult, TokenUsage

OUTPUT_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "name": "ticket_interpretation",
    "schema": RawInterpretation.model_json_schema(),
    "strict": True,
}
"""The Responses API `text.format` for the output contract."""


def build_openai_client(api_key: str, timeout_seconds: float) -> OpenAI:
    """The SDK client: explicit key (not read from the environment here), and no SDK retries
    (this provider retries itself, by the rules above)."""
    return OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=0)


def build_openai_provider(
    settings: Settings, client: OpenAI | None = None
) -> "OpenAIInterpretationProvider":
    """The provider as configured: model, analysis prompt, retries and price."""
    if settings.openai_api_key is None or not settings.openai_model:
        raise ValueError("The openai provider needs OPENAI_API_KEY and SUPPORTPILOT_OPENAI_MODEL.")
    price = None
    if settings.openai_price_input_per_1m is not None:
        assert settings.openai_price_output_per_1m is not None  # settings require both
        price = ModelPrice(settings.openai_price_input_per_1m, settings.openai_price_output_per_1m)
    return OpenAIInterpretationProvider(
        client
        or build_openai_client(
            settings.openai_api_key.get_secret_value(), settings.openai_timeout_seconds
        ),
        settings.openai_model,
        ANALYZE_PROMPT,
        retry=RetryPolicy(transient_retries=settings.openai_max_retries),
        price=price,
    )


logger = logging.getLogger("supportpilot.ai")

CORRECTIVE_RETRIES = 1
"""Invalid output gets one more chance, with the validation problem explained (overview.md)."""


@dataclass(frozen=True)
class RetryPolicy:
    """Retries of transient failures (timeouts, connection errors, rate limits, 5xx)."""

    transient_retries: int = 2
    backoff_seconds: tuple[float, ...] = (0.5, 1.0)  # wait before retry 1, 2, ... (last repeats)

    def wait_before(self, retry: int) -> float:
        return self.backoff_seconds[min(retry, len(self.backoff_seconds)) - 1]


@dataclass(frozen=True)
class ModelPrice:
    """USD per million tokens, as published by OpenAI for the configured model."""

    input_per_million: Decimal
    output_per_million: Decimal

    def cost(self, usage: TokenUsage) -> str:
        """Estimated cost as a decimal string, rounded half up to 6 decimal places."""
        total = (
            usage.input_tokens * self.input_per_million
            + usage.output_tokens * self.output_per_million
        ) / Decimal(1_000_000)
        return f"{total.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP):f}"


class _Transient(Exception):
    """A failure worth retrying; carries the error to raise if retries run out."""

    def __init__(self, error: ProviderUnavailableError) -> None:
        self.error = error


class OpenAIInterpretationProvider:
    """An `InterpretationProvider` that asks an OpenAI model to read the ticket."""

    def __init__(
        self,
        client: OpenAI,
        model: str,
        prompt: Prompt,
        retry: RetryPolicy | None = None,
        price: ModelPrice | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self._client = client
        self._model = model
        self._prompt = prompt
        self._retry = retry or RetryPolicy()
        self._price = price
        self._sleep = sleep

    def interpret(self, ticket: TicketText) -> ProviderResult:
        messages: list[dict[str, str]] = [{"role": "user", "content": render_ticket(ticket)}]
        attempts = 0
        usages: list[TokenUsage] = []

        for correction in range(CORRECTIVE_RETRIES + 1):
            try:
                response, calls = self._call_with_retries(messages)
            except ProviderUnavailableError as error:
                # Count the calls of earlier rounds too, not only this round's.
                error.attempts = attempts + (error.attempts or 0)
                raise
            attempts += calls
            if (usage := _usage(response)) is not None:
                usages.append(usage)
            try:
                interpretation = _parse(response)
            except InvalidProviderOutputError as error:
                error.attempts = attempts
                if error.kind not in ("not_json", "contract") or correction == CORRECTIVE_RETRIES:
                    raise
                logger.warning("OpenAI output invalid (%s); asking once more", error.kind)
                messages = [*messages, *_correction(response, error)]
                continue

            total = _sum(usages)
            return ProviderResult(
                interpretation=interpretation,
                # The exact model snapshot that answered, which can be more specific than the
                # configured name.
                model=response.model,
                prompt_version=self._prompt.version,
                usage=total,
                attempts=attempts,
                estimated_cost_usd=self._price.cost(total) if self._price and total else None,
            )
        raise AssertionError("unreachable: the last round returns or raises")

    def _call_with_retries(self, messages: list[dict[str, str]]) -> tuple[Response, int]:
        """One call, retried on transient failures. Returns the response and the call count."""
        for call in range(1, self._retry.transient_retries + 2):
            try:
                return self._call(messages), call
            except _Transient as transient:
                if call > self._retry.transient_retries:
                    transient.error.attempts = call
                    raise transient.error from None
                wait = self._retry.wait_before(call)
                logger.warning(
                    "OpenAI call %d failed (%s); retrying in %.1fs", call, transient.error, wait
                )
                (self._sleep or _wait)(wait)
            except ProviderUnavailableError as error:
                error.attempts = call
                raise
        raise AssertionError("unreachable: the last call returns or raises")

    def _call(self, messages: list[dict[str, str]]) -> Response:
        """One Responses API call. Transient failures raise `_Transient`, others the error."""
        try:
            return self._client.responses.create(
                model=self._model,
                instructions=self._prompt.instructions,
                input=messages,  # type: ignore[arg-type]
                text={"format": OUTPUT_FORMAT},
            )
        except openai.APITimeoutError:
            raise _Transient(ProviderUnavailableError("OpenAI request timed out.")) from None
        except openai.APIConnectionError:
            raise _Transient(ProviderUnavailableError("Could not connect to OpenAI.")) from None
        except openai.APIStatusError as error:
            # OpenAI's error code (e.g. insufficient_quota vs rate_limit_exceeded, both 429)
            # says what to fix; it is a short identifier, never the message or key.
            code = f", {error.code}" if error.code else ""
            failure = ProviderUnavailableError(
                f"OpenAI returned HTTP {error.status_code} ({type(error).__name__}{code}, "
                f"request {error.request_id})."
            )
            if _is_transient(error):
                raise _Transient(failure) from None
            raise failure from None
        except openai.APIError as error:
            raise ProviderUnavailableError(
                f"OpenAI call failed ({type(error).__name__})."
            ) from None


def _wait(seconds: float) -> None:
    """The backoff wait. Module-level, so tests can replace it."""
    time.sleep(seconds)


def _is_transient(error: openai.APIStatusError) -> bool:
    """Rate limits and server errors can pass; a used-up quota or a bad request can't."""
    if isinstance(error, openai.RateLimitError):
        return error.code != "insufficient_quota"
    return error.status_code >= 500


def _parse(response: Response) -> RawInterpretation:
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
    return parse_provider_output(data)


def _correction(response: Response, error: InvalidProviderOutputError) -> list[dict[str, str]]:
    """The model's invalid reply and what was wrong with it, for one more try. Sent only to
    OpenAI, which already has this text; never logged."""
    problem = str(error)[:1500]
    return [
        {"role": "assistant", "content": response.output_text[:5000]},
        {
            "role": "user",
            "content": "That reply can't be used: "
            + problem
            + " Reply again with one JSON object that follows the schema and every rule in "
            "the instructions. The ticket is unchanged.",
        },
    ]


def _sum(usages: list[TokenUsage]) -> TokenUsage | None:
    if not usages:
        return None
    return TokenUsage(
        input_tokens=sum(u.input_tokens for u in usages),
        output_tokens=sum(u.output_tokens for u in usages),
        total_tokens=sum(u.total_tokens for u in usages),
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
