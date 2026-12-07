"""Settings and provider selection (the composition root)."""

import os
from pathlib import Path

import pytest

from supportpilot.ai.openai_provider import OpenAIInterpretationProvider
from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.config import (
    DEFAULT_ENV_FILE,
    ConfigurationError,
    Settings,
    load_settings,
    read_environment,
)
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


OPENAI_ENV = {
    "SUPPORTPILOT_LLM_PROVIDER": "openai",
    "OPENAI_API_KEY": "sk-test-secret-key",
    "SUPPORTPILOT_OPENAI_MODEL": "test-model",
}


def test_openai_settings_come_from_the_environment() -> None:
    settings = load_settings({**OPENAI_ENV, "SUPPORTPILOT_OPENAI_TIMEOUT_SECONDS": "12.5"})

    assert settings.llm_provider == "openai"
    assert settings.openai_model == "test-model"
    assert settings.openai_timeout_seconds == 12.5
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "sk-test-secret-key"


def test_the_api_key_is_masked_when_settings_are_printed() -> None:
    settings = load_settings(OPENAI_ENV)

    assert "sk-test-secret-key" not in repr(settings)
    assert "sk-test-secret-key" not in str(settings.model_dump())


@pytest.mark.parametrize("missing", ["OPENAI_API_KEY", "SUPPORTPILOT_OPENAI_MODEL"])
def test_openai_without_key_or_model_refuses_to_start(missing: str) -> None:
    environ = {name: value for name, value in OPENAI_ENV.items() if name != missing}

    with pytest.raises(ConfigurationError, match=missing) as error:
        load_settings(environ)
    assert "sk-test-secret-key" not in str(error.value)


def test_openai_has_no_default_model() -> None:
    # The model is chosen by evaluation (D5), not by a default in code.
    assert load_settings({}).openai_model is None


def test_replay_needs_no_openai_settings() -> None:
    assert load_settings({"SUPPORTPILOT_LLM_PROVIDER": "replay"}).openai_api_key is None


@pytest.mark.parametrize("value", ["0", "-1", "soon"])
def test_invalid_timeout_is_a_configuration_error(value: str) -> None:
    with pytest.raises(ConfigurationError, match="openai_timeout_seconds"):
        load_settings({"SUPPORTPILOT_OPENAI_TIMEOUT_SECONDS": value})


def test_retries_and_prices_come_from_the_environment() -> None:
    settings = load_settings(
        {
            **OPENAI_ENV,
            "SUPPORTPILOT_OPENAI_MAX_RETRIES": "1",
            "SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M": "0.40",
            "SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M": "1.60",
        }
    )

    assert settings.openai_max_retries == 1
    assert str(settings.openai_price_input_per_1m) == "0.40"
    assert load_settings(OPENAI_ENV).openai_max_retries == 2  # the documented default
    assert load_settings(OPENAI_ENV).openai_price_input_per_1m is None  # never a guessed price


@pytest.mark.parametrize(
    ("changes", "match"),
    [
        ({"SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M": "0.40"}, "or neither"),
        ({"SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M": "1.60"}, "or neither"),
        ({"SUPPORTPILOT_OPENAI_MAX_RETRIES": "9"}, "openai_max_retries"),
        (
            {
                "SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M": "-1",
                "SUPPORTPILOT_OPENAI_PRICE_OUTPUT_PER_1M": "1",
            },
            "openai_price_input_per_1m",
        ),
    ],
)
def test_invalid_retry_or_price_settings_stop_startup(changes: dict, match: str) -> None:
    with pytest.raises(ConfigurationError, match=match):
        load_settings({**OPENAI_ENV, **changes})


def test_openai_setting_builds_the_openai_provider_without_network() -> None:
    provider = build_interpretation_provider(load_settings(OPENAI_ENV))

    assert isinstance(provider, OpenAIInterpretationProvider)


# The .env file


def test_env_file_values_are_read(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nSUPPORTPILOT_LLM_PROVIDER=openai\nOPENAI_API_KEY='sk-file'\n")

    environment = read_environment({"SUPPORTPILOT_ENV_FILE": str(env_file)})

    assert environment["SUPPORTPILOT_LLM_PROVIDER"] == "openai"
    assert environment["OPENAI_API_KEY"] == "sk-file"


def test_real_environment_variables_win_over_the_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("SUPPORTPILOT_LLM_PROVIDER=openai\n")

    environment = read_environment(
        {"SUPPORTPILOT_ENV_FILE": str(env_file), "SUPPORTPILOT_LLM_PROVIDER": "replay"}
    )

    assert environment["SUPPORTPILOT_LLM_PROVIDER"] == "replay"


def test_empty_env_file_setting_turns_the_file_off() -> None:
    assert read_environment({"SUPPORTPILOT_ENV_FILE": ""}) == {"SUPPORTPILOT_ENV_FILE": ""}


def test_a_missing_named_env_file_is_a_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="missing file"):
        read_environment({"SUPPORTPILOT_ENV_FILE": str(tmp_path / "nope.env")})


def test_the_default_env_file_is_optional(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("supportpilot.config.DEFAULT_ENV_FILE", tmp_path / "absent.env")

    assert read_environment({}) == {}


def test_the_default_env_file_is_apps_api_dot_env() -> None:
    assert DEFAULT_ENV_FILE.parent.name == "api"
    assert (DEFAULT_ENV_FILE.parent / "pyproject.toml").is_file()


def test_the_test_suite_ignores_the_developers_env_file() -> None:
    assert os.environ["SUPPORTPILOT_ENV_FILE"] == ""
    assert load_settings().llm_provider == "replay"
