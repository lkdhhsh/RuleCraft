# Contributing

## Before opening a pull request

- Keep changes focused on an existing user or maintenance problem. Describe the user-visible
  behavior change and any compatibility impact.
- Use a Conventional Commit title for the PR or squash commit. `fix` and `feat` drive patch and
  minor releases. Use `docs`, `test`, `style`, `chore`, or `ci` for changes that do not need a
  package release. Add `!` or a `BREAKING CHANGE:` footer for breaking changes.
- Run the project checks locally when changing code.

```bash
uv sync --locked --dev
uv run pytest --cov=rulecraft --cov-fail-under=85
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
```

CI runs the full Python 3.11–3.13 matrix on Ubuntu and Windows, plus a representative Python 3.12
job on macOS to keep hosted-runner wait times predictable.

## Releases

The `v0.1.0` release follows [`docs/release-checklist.md`](docs/release-checklist.md). After that
baseline tag exists, Release Please opens or updates a version pull request on changes to `main`.
Review its version, lockfile, package version constant, and changelog. Merge it, wait for `main`
CI, then create and push the matching `vX.Y.Z` tag to start the PyPI release workflow.

Release Please uses the repository's default `GITHUB_TOKEN`. GitHub Actions will not start another
workflow from events created by that token, so the generated release pull request does not receive
automatic CI checks. Review its small generated diff before merge and rely on CI for the resulting
`main` commit before creating a release tag.

## Dependency updates

Dependabot checks the `uv` dependencies and GitHub Actions weekly. Minor and patch updates are
grouped by ecosystem to keep review volume manageable. Major updates remain separate so their
compatibility impact is clear. Dependency update commits use the `chore` type and do not create a
package release. Merge an update only after the normal CI matrix and dependency audit pass.
