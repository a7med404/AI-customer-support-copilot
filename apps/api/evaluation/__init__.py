"""Evaluation layer (docs/evaluation.md): datasets, metrics, runner, report, keyword baseline.

Provider-independent: anything that implements `InterpretationProvider` can be evaluated.

The evaluation code lives here; its assets are project-wide, in `<repo>/evaluation/` (ADR 0016):
`datasets/` (hand-labelled cases), `results/` (machine-written run folders) and `reports/`
(human-readable reports). Paths are resolved from this file, not the working directory.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # apps/api/evaluation -> the repository
ASSETS_DIR = PROJECT_ROOT / "evaluation"
DATASETS_DIR = ASSETS_DIR / "datasets"
RESULTS_DIR = ASSETS_DIR / "results"
REPORTS_DIR = ASSETS_DIR / "reports"
