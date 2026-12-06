# Contributing

## Ground rules

- **Synthetic data only.** Never add real customer data from any company, even anonymised. See [Data and privacy boundaries](docs/product/data-and-privacy.md).
- **No secrets in the repository.** Configuration comes from environment variables; `.env.example` holds placeholders only.
- **Significant decisions get an ADR** in [`docs/adr/`](docs/adr/), using the [template](docs/adr/0000-template.md).
- **Docs change with the code.** A pull request that changes behaviour updates the docs that describe it.

## Branches and pull requests

- `main` is always in a working state. Don't commit to it directly.
- Work on a short-lived branch off `main`, named `<type>/<short-description>`, for example `feat/ticket-endpoint` or `docs/architecture-overview`.
- Open a pull request into `main`. Its description lists what changed, how it was tested, and any open questions.
- Keep pull requests to one task. A milestone is delivered as several pull requests, not one.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/): `<type>: <summary>` in the imperative, under about 72 characters.

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `eval` (evaluation datasets and harness).

## Definition of done

A change is done when it meets the definition of done in [`CLAUDE.md`](CLAUDE.md): acceptance criteria met, relevant tests passing, contracts documented, security and error handling considered, and trade-offs explained.

Build, lint and test commands for the backend and the Nuxt workspace will be listed here once both projects are set up in Milestone 1.
