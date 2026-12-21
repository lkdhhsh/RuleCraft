# Release checklist

## Before tagging `v0.1.0`

- [ ] Confirm the copyright holder in `LICENSE`.
- [ ] Confirm the package name and project description on PyPI.
- [ ] Configure PyPI Trusted Publishing for the repository, `.github/workflows/release.yml`, and the `pypi` environment.
- [ ] Run CI on the supported OS and Python matrix.
- [ ] Review the Chinese homepage, English README, and changelog.
- [ ] Optionally record [`scripts/demo.ps1`](../scripts/demo.ps1) as a GIF for the repository homepage.
- [ ] Change the `0.1.0` changelog heading from `Unreleased` to its release date.
- [ ] Create the `v0.1.0` tag after the package version and changelog are final.
- [ ] Verify the published wheel, source archive, README, and license on PyPI.

The release workflow builds and smoke-tests both distribution formats before publishing. It uses
PyPI Trusted Publishing through GitHub Actions OIDC, so no long-lived PyPI token is stored in the
repository. The publisher must be configured on PyPI before the workflow can publish.

## For releases after `v0.1.0`

- [ ] Use Conventional Commit types in merged commit titles. `fix` produces a patch release,
  `feat` produces a minor release, and breaking changes produce a minor release while the package
  remains below `1.0.0`. Documentation, test, style, chore, and CI changes do not trigger a release.
- [ ] Review the Release Please version PR, including `pyproject.toml`, `uv.lock`,
  `src/rulecraft/__init__.py`, and `CHANGELOG.md`.
- [ ] Merge the version PR, then wait for CI on `main` to pass.
- [ ] Create and push the matching `vX.Y.Z` tag. The release workflow rejects tags that do not
  match `pyproject.toml`, then builds, smoke-tests, and publishes the distributions.

The Release Please workflow starts after the `v0.1.0` tag exists. Enable the repository setting
that allows GitHub Actions to create pull requests. The workflow uses the default `GITHUB_TOKEN`
and does not create release tags or GitHub Releases.
