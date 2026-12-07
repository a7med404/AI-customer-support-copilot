"""Settings and provider selection (the composition root)."""

from pathlib import Path

import pytest

from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.config import ConfigurationError, Settings, load_settings
from supportpilot.main import build_interpretation_provider


def test_defaults_to_replay_with_the_repository_recordings() -> None:
    settings = load_settings({})

    assert settings.llm_provider == "replay"
    assert settings.recordings_dir.parts[-2:] == ("data", "recordings")
    assert settings.recordings_dir.is_dir()


def test_environment_overrides_defaults(tmp_path: Path) -> None:
    settings = load_settings({"SUPPORTPILOT_RECORDINGS_DIR": str(tmp_path)})

    assert settings.recordings_dir == tmp_path


def test_unknown_provider_is_a_configuration_error() -> None:
    with pytest.raises(ConfigurationError, match="llm_provider"):
        load_settings({"SUPPORTPILOT_LLM_PROVIDER": "anthropic"})


def test_replay_setting_builds_the_replay_provider() -> None:
    assert isinstance(build_interpretation_provider(Settings()), ReplayInterpretationProvider)


def test_openai_is_refused_until_it_exists() -> None:
    with pytest.raises(ConfigurationError, match="isn't available yet"):
        build_interpretation_provider(Settings(llm_provider="openai"))
