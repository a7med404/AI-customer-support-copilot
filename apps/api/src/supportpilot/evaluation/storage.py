"""Machine-readable run output: one folder per run.

    <results-dir>/<run_id>/
    ├── manifest.json      run metadata; written at the start, completed at the end
    ├── predictions.jsonl  one line per case, appended as each case finishes
    └── metrics.json       written when the run completes

A prediction line holds what the provider produced and how, never the expected labels: those
stay in the dataset, joined by `case_id` and the dataset version in the manifest. Writing each
line as soon as its case finishes keeps what was paid for if a run stops or crashes.

Prediction line fields:

| Field | Meaning |
|---|---|
| `case_id` | Dataset case identifier |
| `status` | `ok`, `invalid_output` or `unavailable` |
| `provider` | Provider name (`openai`, `keyword-baseline`) |
| `model` | Model that answered, as it reported itself; `null` on failure |
| `prompt_version` | Prompt (or rules) version that produced it; `null` on failure |
| `taxonomy_version` | Taxonomy the labels belong to |
| `latency_ms` | Wall time of the analysis, failures included |
| `usage` | `{input_tokens, output_tokens, total_tokens}` as reported, or `null` |
| `attempts` | Model calls for this case, retries included (`null` if unknown) |
| `estimated_cost_usd` | Decimal string from the configured price, or `null` |
| `prediction` | Normalised interpretation, or `null` on failure |
| `warnings` | Analysis warnings (for example dropped entities) |
| `error` | `{type, kind, detail}` on failure, else `null` (kinds: InvalidProviderOutputError) |
"""

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from supportpilot.domain.taxonomy import TAXONOMY_VERSION
from supportpilot.evaluation.runner import CaseResult, Metrics


def new_run_id(provider_label: str, started: datetime) -> str:
    safe = "".join(c if c.isalnum() or c in "-._" else "-" for c in provider_label)
    return f"{started.astimezone(UTC):%Y%m%dT%H%M%SZ}-{safe}"


def prediction_record(result: CaseResult, provider: str) -> dict[str, Any]:
    return {
        "case_id": result.case.case_id,
        "status": result.status.value,
        "provider": provider,
        "model": result.model,
        "prompt_version": result.prompt_version,
        "taxonomy_version": TAXONOMY_VERSION,
        "latency_ms": result.latency_ms,
        "usage": result.usage.model_dump() if result.usage else None,
        "attempts": result.attempts,
        "estimated_cost_usd": result.estimated_cost_usd,
        "prediction": result.prediction.model_dump(mode="json") if result.prediction else None,
        "warnings": [w.model_dump(mode="json") for w in result.warnings],
        "error": (
            {"type": result.error, "kind": result.error_kind, "detail": result.error_detail}
            if result.error
            else None
        ),
    }


class RunWriter:
    """Writes one run's folder. Use `record` as the runner's `on_result`, then `finish`."""

    def __init__(self, directory: Path, manifest: dict[str, Any], provider: str) -> None:
        if directory.exists():
            raise FileExistsError(f"Run folder already exists: {directory}")
        directory.mkdir(parents=True)
        self.directory = directory
        self._provider = provider
        self._manifest = {**manifest, "outcome": "running"}
        self._write_manifest()
        self._predictions = directory / "predictions.jsonl"
        self._predictions.touch()

    def record(self, result: CaseResult) -> None:
        line = json.dumps(prediction_record(result, self._provider), ensure_ascii=False)
        with self._predictions.open("a", encoding="utf-8") as file:
            file.write(line + "\n")

    def finish(self, outcome: str, metrics: Metrics | None = None, **details: Any) -> None:
        """`outcome` is "completed" or "aborted: <reason>"."""
        self._manifest.update(
            outcome=outcome,
            finished_at=datetime.now(UTC).isoformat(timespec="seconds"),
            **details,
        )
        self._write_manifest()
        if metrics is not None:
            _write_json(self.directory / "metrics.json", metrics_as_json(metrics))

    def _write_manifest(self) -> None:
        _write_json(self.directory / "manifest.json", self._manifest)


def metrics_as_json(metrics: Metrics) -> dict[str, Any]:
    data = asdict(metrics)
    data["reliability"]["invalid_output_rate"] = metrics.reliability.invalid_output_rate
    data["reliability"]["unavailable_rate"] = metrics.reliability.unavailable_rate
    return data


def read_predictions(directory: Path) -> list[dict[str, Any]]:
    lines = (directory / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
