# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses date-based versions (`1.YYYYWW.PATCH`), modelled on the Sonatype Guide API clients but weekly (ISO year and week), because Cloud ships weekly.

Note: `v0.0.1` was a release pipeline test and is retracted in the Go module.

## [1.202649.1] - 2026-12-05

First usable release.

### Fixed

- `1.202649.0` could not be fetched with `go get`: the module contained `docs/PyPiProxyApiRepository.md` and `docs/PypiProxyApiRepository.md`, and Go refuses modules with file names that differ only by case. `update-spec.py` now reuses Cloud's own `PyPiProxyApiRepository` schema instead of creating a second one, fails if any two schema names differ only by case, and `scripts/verify-go.sh` checks generated file names. `1.202649.0` is retracted.

## [Unreleased]

### Added

- Initial repository bootstrap for Sonatype Nexus Repository Cloud API client generation.
- Go client generation pipeline targeting `github.com/sonatype-nexus-community/nexus-cloud-api-client-go`.
- Weekly spec sync workflow to detect Cloud API changes.
- Support for both Basic and Bearer token authentication.
- Documentation: README, CONTRIBUTING, ARCHITECTURE, and PROVIDER-INTEGRATION guides.

### Security

- `disallowAdditionalPropertiesIfNotPresent: false` configured to tolerate unknown fields from Cloud responses.
