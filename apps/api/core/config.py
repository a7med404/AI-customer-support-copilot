"""Settings from environment variables, validated at startup (docs/adr/0005-tech-stack.md).

Values come from the process environment and from `apps/api/.env` (git-ignored; template in
`.env.example`). A real environment variable wins over the same name in the file.
`SUPPORTPILOT_ENV_FILE` points at another file, or turns the file off when set to empty
(the test suite does this, so a developer's `.env` can't change test results).

| Variable | Default | Meaning |
|---|---|---|
| `SUPPORTPILOT_LLM_PROVIDER` | `replay` | `replay` (recordings) or `openai` |
| `SUPPORTPILOT_RECORDINGS_DIR` | `apps/api/providers/recordings` | Replay recordings folder |
| `SUPPORTPILOT_SEED_TICKETS` | `apps/api/tickets/data/seed-tickets.json` | Inbox seed (ADR 0013) |
| `OPENAI_API_KEY` | none | Required when the provider is `openai` |
| `SUPPORTPILOT_OPENAI_MODEL` | none | Required when the provider is `openai`; no default (D5) |
| `SUPPORTPILOT_OPENAI_TIMEOUT_SECONDS` | `30` | Per-request timeout for OpenAI calls |
| `SUPPORTPILOT_OPENAI_MAX_RETRIES` | `2` | Retries of a transient OpenAI failure (0 to 5) |
| `SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M` | none | USD per million input tokens (cost estimate) |
| `SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M` | none | USD per million output tokens (cost estimate) |

The model has no default because it isn't chosen yet (D5: chosen by evaluation). Prices have no
default either: copy them from OpenAI's pricing page for the configured model, both or neither.
Without them, `meta.estimated_cost_usd` is null.
The API key is a `SecretStr`: printing or logging the settings shows `**********`, and
configuration errors name the problem without repeating any input value.
"""

import os
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, model_validator
from pydantic_core import ErrorDetails

# apps/api/core/config.py -> apps/api. Defaults are resolved from here, so they don't depend on
# the working directory. Runtime data lives with the package that owns it (ADR 0016).
_API_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = _API_ROOT / ".env"


class ConfigurationError(Exception):
    """Settings are missing or invalid. The service refuses to start."""


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    llm_provider: Literal["replay", "openai"] = "replay"
    recordings_dir: Path = _API_ROOT / "providers" / "recordings"
    seed_tickets: Path = _API_ROOT / "tickets" / "data" / "seed-tickets.json"
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    openai_timeout_seconds: float = Field(default=30.0, gt=0)
    openai_max_retries: int = Field(default=2, ge=0, le=5)
    openai_price_input_per_1m: Decimal | None = Field(default=None, ge=0)
    openai_price_output_per_1m: Decimal | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _openai_needs_key_and_model(self) -> "Settings":
        if self.llm_provider == "openai":
            missing = [
                name
                for name, value in (
                    ("OPENAI_API_KEY", self.openai_api_key),
                    ("SUPPORTPILOT_OPENAI_MODEL", self.openai_model),
                )
                if not value
            ]
            if missing:
                raise ValueError(f"the openai provider needs {', '.join(missing)}")
        prices = (self.openai_price_input_per_1m, self.openai_price_output_per_1m)
        if (prices[0] is None) != (prices[1] is None):
            raise ValueError(
                "set both SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M and "
                "SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M, or neither"
            )
        return self


def read_environment(environ: Mapping[str, str] = os.environ) -> dict[str, str]:
    """The process environment layered over the `.env` file. Never changes `os.environ`."""
    location = environ.get("SUPPORTPILOT_ENV_FILE")
    if location == "":
        return dict(environ)
    path = Path(location) if location else DEFAULT_ENV_FILE
    if not path.is_file():
        if location:
            raise ConfigurationError(f"SUPPORTPILOT_ENV_FILE points at a missing file: {path}")
        return dict(environ)  # no .env file is fine: defaults apply
    from_file = {name: value for name, value in dotenv_values(path).items() if value is not None}
    return {**from_file, **environ}


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Settings from `environ`, or by default from the environment and `.env` file."""
    if environ is None:
        environ = read_environment()
    values = {
        "llm_provider": environ.get("SUPPORTPILOT_LLM_PROVIDER"),
        "recordings_dir": environ.get("SUPPORTPILOT_RECORDINGS_DIR"),
        "seed_tickets": environ.get("SUPPORTPILOT_SEED_TICKETS"),
        "openai_api_key": environ.get("OPENAI_API_KEY"),
        "openai_model": environ.get("SUPPORTPILOT_OPENAI_MODEL"),
        "openai_timeout_seconds": environ.get("SUPPORTPILOT_OPENAI_TIMEOUT_SECONDS"),
        "openai_max_retries": environ.get("SUPPORTPILOT_OPENAI_MAX_RETRIES"),
        "openai_price_input_per_1m": environ.get("SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M"),
        "openai_price_output_per_1m": environ.get("SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M"),
    }
    try:
        return Settings(**{key: value for key, value in values.items() if value})
    except ValidationError as error:
        # Built from the error list without input values: Pydantic's own message repeats the
        # input, which would put the API key in the startup error.
        problems = "; ".join(
            _describe(item) for item in error.errors(include_input=False, include_url=False)
        )
        raise ConfigurationError(f"Invalid SupportPilot settings: {problems}") from None


def _describe(item: ErrorDetails) -> str:
    field = ".".join(map(str, item["loc"])) or "settings"
    return f"{field}: {item['msg'].removeprefix('Value error, ')}"
