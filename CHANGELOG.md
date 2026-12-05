# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Note: This project uses `v0.MINOR.PATCH` versioning. Minor version bumps indicate breaking spec changes; patch bumps indicate additive spec changes and pipeline fixes.

## [Unreleased]

### Added

- Initial repository bootstrap for Sonatype Nexus Repository Cloud API client generation.
- Go client generation pipeline targeting `github.com/sonatype-nexus-community/nexus-cloud-api-client-go`.
- Weekly spec sync workflow to detect Cloud API changes.
- Support for both Basic and Bearer token authentication.
- Documentation: README, CONTRIBUTING, ARCHITECTURE, and PROVIDER-INTEGRATION guides.

### Security

- `disallowAdditionalPropertiesIfNotPresent: false` configured to tolerate unknown fields from Cloud responses.
