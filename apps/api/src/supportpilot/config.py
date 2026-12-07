"""Settings from environment variables, validated at startup (docs/adr/0005-tech-stack.md).

| Variable | Default | Meaning |
|---|---|---|
| `SUPPORTPILOT_LLM_PROVIDER` | `replay` | `replay` (recordings), or `openai` (not yet available) |
| `SUPPORTPILOT_RECORDINGS_DIR` | `<repo>/data/recordings` | Replay recordings folder |
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

# apps/api/src/supportpilot/config.py -> repository root
_REPO_ROOT = Path(__file__).resolve().parents[4]


class ConfigurationError(Exception):
    """Settings are missing or invalid. The service refuses to start."""


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    llm_provider: Literal["replay", "openai"] = "replay"
    recordings_dir: Path = _REPO_ROOT / "data" / "recordings"


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    values = {
        "llm_provider": environ.get("SUPPORTPILOT_LLM_PROVIDER"),
        "recordings_dir": environ.get("SUPPORTPILOT_RECORDINGS_DIR"),
    }
    try:
        return Settings(**{key: value for key, value in values.items() if value})
    except ValidationError as error:
        raise ConfigurationError(f"Invalid SupportPilot settings: {error}") from error
