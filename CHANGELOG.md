# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses date-based versions (`1.YYYYWW.PATCH`), modelled on the Sonatype Guide API clients but weekly (ISO year and week), because Cloud ships weekly.

Note: `v0.0.1` was a release pipeline test and is retracted in the Go module.

## [Unreleased]

### Added

- Initial repository bootstrap for Sonatype Nexus Repository Cloud API client generation.
- Go client generation pipeline targeting `github.com/sonatype-nexus-community/nexus-cloud-api-client-go`.
- Weekly spec sync workflow to detect Cloud API changes.
- Support for both Basic and Bearer token authentication.
- Documentation: README, CONTRIBUTING, ARCHITECTURE, and PROVIDER-INTEGRATION guides.

### Security

- `disallowAdditionalPropertiesIfNotPresent: false` configured to tolerate unknown fields from Cloud responses.
