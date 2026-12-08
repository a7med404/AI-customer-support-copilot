# 0016. Runtime data lives with its module; evaluation assets have their own folder

- **Status:** accepted (owner decision, 2026-12-08)
- **Date:** 2026-12-08

## Context

All data sat in one top-level `data/` folder: policies, mock booking and payment data, the inbox seed, replay recordings and evaluation datasets. Evaluation reports and run folders sat in `docs/evaluation-reports/`. That gave no sign of who reads what. A policy file was three folders away from the code that loads it, and run output, which is machine-written, sat among hand-written documentation. With the backend organised by feature ([ADR 0015](0015-flat-feature-folders.md)), each piece of data now has an obvious owner.

## Decision

- **Data a backend module reads at runtime lives in that module.**

  | Data | Folder |
  |---|---|
  | Policy documents | `apps/api/policies/data/` |
  | Car parks, bookings and the simulated service failures | `apps/api/bookings/data/` |
  | Payments and refunds | `apps/api/payments/data/` |
  | Inbox seed | `apps/api/tickets/data/` |
  | Replay recordings | `apps/api/providers/recordings/` |

  Each path is resolved from the owning module's own file (`DATA_DIR` in the package, or the settings' defaults under `apps/api/`), never from the working directory.
- **Evaluation assets are project-wide** and live in `evaluation/` at the repository root:

  | Folder | Holds | Written by |
  |---|---|---|
  | `datasets/` | Hand-labelled cases | People |
  | `results/` | Run folders and machine-readable comparisons | The evaluation tools, by default |
  | `reports/` | Human-readable reports | The evaluation tools, for people to read |

- **File names and contents don't change.** Policy IDs must match their file names, and the API contract cites them. Dataset versions are content hashes, so stored runs still match their dataset.

## Alternatives

- **Keep the shared `data/` folder.** Everything stays in one place, but the folder says nothing about ownership, and evaluation output sits apart from its datasets.
- **One `data/` folder per module, including `providers/data/`.** That's uniform, but "data" says less than `recordings/` for the replay provider's only files.
- **Recordings as an evaluation dataset.** Rejected: they're replay fixtures for the demo and tests, and the evaluation runner refuses the replay provider.

## Consequences

- **Each module is self-contained**, and finding a module's data needs no knowledge of the rest of the repository.
- **`simulations.json` stays whole** in `bookings/data/`, although it also holds the payment and refund failure switches. It's read once by the shared fixture loader in `bookings/fixtures.py`, and splitting it would change its format.
- **New evaluation runs are written to `evaluation/results/`**, which isn't git-ignored. Commit a run only when a report relies on it. The old `eval-results/` folder stays ignored for local copies of earlier runs.
- **There are two `evaluation` folders:** the code in `apps/api/evaluation/` and the assets in `evaluation/`. They're in different trees; the code's docstring points to the assets.
- **Some paths in accepted ADRs are now historical:** `data/…` in ADRs 0005, 0008, 0010, 0013 and 0014. Committed reports, which are generated, still state their old generation command.
