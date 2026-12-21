# Release checklist

## Before tagging `v0.1.0`

- [ ] Confirm the copyright holder in `LICENSE`.
- [ ] Confirm the package name and project description on PyPI.
- [ ] Configure PyPI Trusted Publishing for the repository, `.github/workflows/release.yml`, and the `pypi` environment.
- [ ] Run CI on the supported OS and Python matrix.
- [ ] Review the bilingual README and changelog.
- [ ] Run [`scripts/demo.ps1`](../scripts/demo.ps1), record its terminal session as a GIF, and review it.
- [ ] Create the `v0.1.0` tag after the package version and changelog are final.
- [ ] Verify the published wheel, source archive, README, and license on PyPI.

The release workflow builds and smoke-tests both distribution formats before publishing. It uses
PyPI Trusted Publishing through GitHub Actions OIDC, so no long-lived PyPI token is stored in the
repository. The publisher must be configured on PyPI before the workflow can publish.
