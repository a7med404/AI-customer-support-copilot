"""Command line: Level A decision evaluation (docs/decision-evaluation.md).

    uv run python -m evaluation.decisions [--dataset PATH] [--results-dir PATH]

Runs every case's gold interpretation through the real investigation and decision, over the
case's own records. No model is called, so it's free and gives the same outputs every run.
Writes `<results-dir>/<run_id>/`: `manifest.json`, `outcomes.jsonl` (what the pipeline produced
per case, never the labels), `metrics.json` (the comparison, mismatches included) and
`report.md`. Exit status: 0 when every case passed, 1 when any failed, 2 on a dataset error.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from core.taxonomy import TAXONOMY_VERSION
from evaluation import DATASETS_DIR, RESULTS_DIR
from evaluation.dataset import DatasetError
from evaluation.decision_dataset import load_decision_dataset
from evaluation.decision_metrics import score
from evaluation.decision_report import render
from evaluation.decision_runner import evaluate_level_a
from evaluation.run import _code_version
from evaluation.storage import new_run_id
from policies.library import load_policy_library

DEFAULT_DATASET = DATASETS_DIR / "decision-dev-v1.jsonl"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    try:
        dataset = load_decision_dataset(args.dataset)
    except DatasetError as error:
        print(f"Dataset error: {error}", file=sys.stderr)
        return 2

    run = evaluate_level_a(dataset, load_policy_library())
    metrics = score(dataset, run)
    run_id = new_run_id(f"decisions-level-a-{dataset.name}", datetime.fromisoformat(run.started_at))
    manifest = {
        "run_id": run_id,
        "kind": "decision_evaluation",
        "level": run.level,
        "dataset": {"name": dataset.name, "version": dataset.version, "path": str(args.dataset)},
        "rules_version": run.rules_version,
        "taxonomy_version": TAXONOMY_VERSION,
        "policy_versions": sorted({o.policy_version for o in run.outcomes if o.policy_version}),
        "code": _code_version(),
        "started_at": run.started_at,
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "outcome": "completed",
    }

    folder = args.results_dir / run_id
    folder.mkdir(parents=True)
    write_json(folder / "manifest.json", manifest)
    (folder / "outcomes.jsonl").write_text(
        "".join(json.dumps(o.as_json(), ensure_ascii=False) + "\n" for o in run.outcomes),
        encoding="utf-8",
    )
    write_json(folder / "metrics.json", metrics)
    (folder / "report.md").write_text(render(manifest, metrics), encoding="utf-8")

    print(
        f"{metrics['passed']} of {metrics['cases']} cases passed "
        f"({dataset.name}, Level A). Report: {folder / 'report.md'}"
    )
    return 0 if metrics["failed"] == 0 else 1


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
