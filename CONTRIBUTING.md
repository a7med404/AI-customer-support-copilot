# Contributing

## Ground rules

- **Synthetic data only.** Never add real customer data from any company, even anonymised. See [Data and privacy boundaries](docs/product/data-and-privacy.md).
- **No secrets in the repository.** Configuration comes from environment variables; `.env.example` holds placeholders only.
- **Significant decisions get an ADR** in [`docs/adr/`](docs/adr/), using the [template](docs/adr/0000-template.md).
- **Docs change with the code.** A pull request that changes behaviour updates the docs that describe it.

## Branches and pull requests

- `develop` collects finished work; `main` is what runs in production. Don't commit to either directly.
- Work on a short-lived branch off `develop`, named `<type>/<short-description>`, for example `feat/ticket-endpoint` or `docs/architecture-overview`, and merge it into `develop` with a merge commit.
- Keep each branch to one task. A milestone is delivered as several branches, not one.

## Releases

A release merges `develop` into `main`, which deploys production ([Deployment](docs/deployment.md)). Each release has one version, used both as the git tag and as the backend's version (`apps/api/pyproject.toml`, reported by `GET /api/v1/health`):

`YEAR.WEEK.N`: the ISO year and ISO week of the release, and its number within that week, starting at 1. For example, `2026.50.1` is the first release in week 50 of 2026, and `2026.50.2` the second. Get the year and week with `date +%G.%V`.

1. On a branch off `develop`, set the version in `apps/api/pyproject.toml`, run `uv lock` in `apps/api`, and merge into `develop`.
2. Merge `develop` into `main` with the message `Release YEAR.WEEK.N`.
3. Tag that merge commit with an annotated tag named after the version, its message listing what changed since the last release, and push `main` and the tag.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/): `<type>: <summary>` in the imperative, under about 72 characters.

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `eval` (evaluation datasets and harness).

## Definition of done

A change is done when it meets the definition of done in [`CLAUDE.md`](CLAUDE.md): acceptance criteria met, relevant tests passing, contracts documented, security and error handling considered, and trade-offs explained.

Build, lint and test commands for the backend and the Nuxt workspace will be listed here once both projects are set up in Milestone 1.
