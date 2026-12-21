# RuleCraft UX and release workflow improvements

## Background

The project needed clearer first-run guidance, safer sync conflict recovery, and a predictable
release process while keeping the existing CLI scope focused.

## Changes

- Updated Chinese and English READMEs with source and post-release PyPI installation, import
  behavior, default targets and mode, and a preview-first CLI workflow.
- Added clear conflict recovery guidance and tests for `diff`, the conflict exit code, and
  intentional `--force` replacement.
- Corrected the architecture documentation and added `CONTRIBUTING.md` with PR, Conventional
  Commit, and local check guidance.
- Made the demo GIF optional in the release checklist and documented manual `v0.1.0` release
  followed by Release Please version PRs.
- Added Release Please manifest configuration, a workflow gated on the `v0.1.0` baseline tag, and
  version updates for package metadata, `__version__`, changelog, and `uv.lock`.
- Updated PyPI release smoke tests to derive artifact versions from the pushed tag and added a
  tested pre-build tag/version gate.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 78 passed, 88.95% coverage.
- Focused sync and release-tag tests — 13 passed.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/ scripts/` — passed.
- `uv lock --check` and `git diff --check` — passed.
- Independent review — approved with no remaining blocking findings.

The default local execution sandbox continued to fail with `CreateProcessWithLogonW failed: 3`
after the desktop restart. Validation commands were run through the approved out-of-sandbox path.
No commit or push was performed.
