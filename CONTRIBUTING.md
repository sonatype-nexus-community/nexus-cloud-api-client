# How to contribute

It's great you're here and reading this guide, because we need volunteers to help keep this project active and alive for the greater benefit of everyone!

## Table of Contents

- [Engaging with this project](#engaging-with-this-project)
- [Development Guidelines](#development-guidelines)
  - [Coding Conventions](#coding-conventions)
- [Development Setup](#development-setup)
- [Testing](#testing)
- [Submitting Contributions](#submitting-contributions)
- [How Spec-Sync PRs are Reviewed](#how-spec-sync-prs-are-reviewed)
- [Releasing](#releasing)

## Engaging with this project

Here are some important resources:

- [GitHub Issues](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/issues) - a place for bugs to be raised and feature requests made
- [GitHub Discussions](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/discussions) - a place to discuss ideas or real-world usage

## Development Guidelines

This repository produces generated API clients from Sonatype Nexus Repository Cloud's OpenAPI specification. Development focuses on:

1. **Spec synchronization**: Keeping the local spec in sync with Cloud's weekly deployments.
2. **Patch maintenance**: Updating `update-spec.py` when Cloud's spec requires transformations for clean generation.
3. **Pipeline reliability**: Ensuring generation, verification, and release workflows run smoothly.

### Coding Conventions

- In order to help verify the authenticity of contributed code, we ask that your [commits be signed](https://docs.github.com/en/authentication/managing-commit-signature-verification/signing-commits). 
  All commits must be signed off to show that you agree to publish your changes under the current terms and licenses of the project.
  
  Here are some notes we found helpful in configuring a local environment to automatically sign git commits:
    - [GPG commit signature verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification#gpg-commit-signature-verification)
    - [Telling Git about your GPG key](https://docs.github.com/en/authentication/managing-commit-signature-verification/telling-git-about-your-signing-key#telling-git-about-your-gpg-key)

- Python code follows standard PEP 8 style. The project uses `poetry-core` for dependency management.

## Development Setup

### Prerequisites

- Python 3.10+ with `venv`
- Docker (for openapi-generator)
- Make (optional, for convenience targets)

### Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/sonatype-nexus-community/nexus-cloud-api-client.git
   cd nexus-cloud-api-client
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install poetry-core
   pip install -e .
   ```

### Available Make Targets

Run `make <target>` from the repository root:

| Target | Description |
|--------|-------------|
| `spec` | Fetch Cloud spec and run `update-spec.py` to produce `spec/openapi.yaml` |
| `generate` | Run openapi-generator to produce the Go client in `out/go/` |
| `verify` | Run verification tests against the generated client |
| `all` | Run `spec`, `generate`, and `verify` in sequence |
| `clean` | Remove generated outputs (`out/`, `spec/openapi.yaml`) |
| `bump-minor` | Increment MINOR version in `VERSION` file (for breaking spec changes) |
| `bump-patch` | Increment PATCH version in `VERSION` file (for additive spec changes and pipeline fixes) |

### Manual Generation

Without Make, you can run:

```bash
python update-spec.py --url "$NXRM_CLOUD_SPEC_URL"
docker run --rm -v "$(PWD):/local" openapitools/openapi-generator-cli batch --clean /local/go.yaml
```

## Testing

The repository includes verification tests that:

1. **Build the generated client**: `go build ./...` in the output directory.
2. **Run unit tests**: `go test ./test/` exercises decoding against Cloud-shaped fixtures.
3. **Validate spec compliance**: The `verify/` directory contains golden fixtures for key response shapes.

When writing tests:

- Do not depend on a live Cloud instance. Use recorded fixtures from `verify/fixtures/`.
- Add new fixtures when Cloud introduces schema changes.
- Test both Cloud and on-prem shaped responses for intersection properties.

PR checks run the `build` workflow, which includes generation, build, and test steps.

## Submitting Contributions

Please send Pull Requests that:

1. Have a singular purpose, backed by one or more GitHub Issues in this project.
2. Are clear and include appropriate test coverage.
3. Meet our code style conventions (see above).
4. Sign off your commits to show that you agree to publish your changes under the current terms and licenses of the project, and to indicate agreement with [Developer Certificate of Origin (DCO)](https://developercertificate.org/).

## How Spec-Sync PRs are Reviewed

The weekly spec-sync workflow opens a PR when Cloud's spec changes. Reviewers should classify the change:

### Additive Changes (Merge)

- New operations, schemas, or properties.
- New optional fields on existing schemas.
- New enum values.
- Documentation updates.

These are generally safe to merge. The PATCH version will be bumped automatically.

### Breaking Changes (Review Carefully)

- Removed operations or schemas.
- Changed types on existing properties.
- Changed required status (optional -> required).
- Changed operation signatures.

Breaking changes require:

1. A decision on whether to proceed (coordinated with downstream consumers like `terraform-provider-sonatyperepo`).
2. Clear documentation in CHANGELOG.md.
3. Potential advance notice in GitHub Discussions.

### PR Review Checklist

- [ ] `update-spec.py` runs without errors on the new spec.
- [ ] Generated Go client builds (`go build ./...`).
- [ ] Tests pass (`go test ./test/`).
- [ ] CHANGELOG.md updated with the change classification.
- [ ] VERSION file bumped appropriately (MINOR for breaking spec changes, PATCH for additive spec changes and pipeline fixes).

## Releasing

### Patch Release

For pipeline fixes, documentation updates, or regeneration without spec changes:

```bash
./scripts/bump-version.sh patch
```

This increments PATCH in the `VERSION` file. Merge to `main` triggers the release workflow.

### Human-Triggered Release

Releases are automated via the `release` workflow:

1. Ensure `VERSION` reflects the desired version.
2. The `GO_LIB_GH_ACTION_TOKEN` secret must be configured in the repository settings (a GitHub Personal Access Token with write access to `nexus-cloud-api-client-go`).
3. Merging to `main` triggers the build workflow, which on success tags and publishes the Go module.

The release workflow:

1. Verifies `VERSION` file.
2. Runs `spec` and `generate` targets.
3. Builds and tests the generated client.
4. Pushes to `github.com/sonatype-nexus-community/nexus-cloud-api-client-go`.
5. Creates a git tag `v<VERSION>` and pushes it.

### Required Secrets

| Secret | Description |
|--------|-------------|
| `GO_LIB_GH_ACTION_TOKEN` | GitHub PAT with `repo` scope for pushing to `nexus-cloud-api-client-go` |
| `NXRM_CLOUD_SPEC_URL` | Full URL of the Cloud tenant's `/service/rest/swagger.json` used by the weekly spec sync (kept as a secret, not in the repo) |
