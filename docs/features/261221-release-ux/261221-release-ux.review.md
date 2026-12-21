# Review: RuleCraft UX and release workflow

## Scope

Reviewed the bilingual onboarding documentation, sync conflict guidance and tests, contribution
guidance, Release Please configuration, and PyPI release workflow.

## Findings and resolutions

1. The conflict test covered the suggested `diff` command text and `--force` overwrite, but did not
   execute `diff`. The test now runs `rulecraft diff` after creating a conflict and verifies that
   the manual content appears in its output.
2. The release tag/version gate was an inline workflow assertion without a direct test. Its logic
   now lives in `scripts/check_release_tag.py`, and tests cover matching, mismatched, and malformed
   tags.
3. The initial release-tag tests hard-coded `0.1.0`, which would fail after a later version PR.
   They now read the current version from `pyproject.toml` and derive both the matching and
   mismatched tags dynamically.

## Review result

The Release Please v5 `manifest-pr` command and TOML `extra-files` configuration are consistent
with the configured workflow. The `uv.lock` JSONPath selects the `rulecraft` package entry.
Release tags are checked against `pyproject.toml` before distributions are built.

No blocking findings remain.

**Admission: approved.**

## Validation evidence

- Full test suite: 78 passed, 88.95% coverage.
- Focused sync and release-tag tests: 13 passed.
- Ruff lint and format checks passed.
- Mypy passed for `src/` and `scripts/`.
- `uv lock --check` and `git diff --check` passed.
