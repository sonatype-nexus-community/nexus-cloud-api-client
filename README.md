<!--
    Copyright 2019-Present Sonatype Inc.

    Licensed under the Apache License, Version 2.0 (the "License");
    you may not use this file except in compliance with the License.
    You may obtain a copy of the License at

        http://www.apache.org/licenses/LICENSE-2.0

    Unless required by applicable law or agreed to in writing, software
    distributed under the License is distributed on an "AS IS" BASIS,
    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
    See the License for the specific language governing permissions and
    limitations under the License.
-->

# Sonatype Nexus Repository Cloud API Client(s)

[![CI](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/actions/workflows/build.yaml/badge.svg?branch=main)](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/actions/workflows/build.yaml)
[![GitHub license](https://img.shields.io/github/license/sonatype-nexus-community/nexus-cloud-api-client)](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/blob/main/LICENSE)
[![GitHub issues](https://img.shields.io/github/issues/sonatype-nexus-community/nexus-cloud-api-client)](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/issues)
[![GitHub forks](https://img.shields.io/github/forks/sonatype-nexus-community/nexus-cloud-api-client)](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/network)
[![GitHub stars](https://img.shields.io/github/stars/sonatype-nexus-community/nexus-cloud-api-client)](https://github.com/sonatype-nexus-community/nexus-cloud-api-client/stargazers)

---

This repository produces generated API clients for **Sonatype Nexus Repository Cloud**. It is the cloud-specific sibling of [nexus-repo-api-client](https://github.com/sonatype-nexus-community/nexus-repo-api-client), which generates clients for on-premises Nexus Repository Manager deployments.

## Table of Contents

- [Why a Separate Cloud Client?](#why-a-separate-cloud-client)
- [Supported Languages](#supported-languages)
- [How Generation Works](#how-generation-works)
- [Quick Start: Go Client](#quick-start-go-client)
  - [Basic Authentication](#basic-authentication)
  - [Bearer Token Authentication](#bearer-token-authentication)
- [Known Cloud Behaviors](#known-cloud-behaviors)
- [Versioning](#versioning)
- [Changelog](#changelog)
- [The Fine Print](#the-fine-print)

---

## Why a Separate Cloud Client?

Sonatype Nexus Repository Cloud shares the same REST API surface as on-premises Nexus Repository Manager, but with important differences that necessitate a dedicated client generator:

| Aspect | On-Prem (nexus-repo-api-client) | Cloud (this repo) |
|--------|--------------------------------|-------------------|
| **Release cadence** | Tied to NXRM versions (e.g., 3.97.x, 3.98.x) | Weekly deployments, no fixed version numbers |
| **Blob store APIs** | `/v1/blobstores/*` available | Returns 404 (managed by Sonatype) |
| **LDAP / SAML / Email** | Available | Not exposed (managed by Sonatype) |
| **Licensing** | `/v1/system/license` | Not applicable (built into Cloud) |
| **IQ connection** | `IqConnectionXo` schema | `MTIQTenantConnectionInput/Output` (different schema) |
| **Cluster status** | `/beta/status/check/cluster` works | Returns 404 (single-tenant) |
| **`Server` header** | Returns `Nexus/x.y.z` | Not present |
| **Cloud-only APIs** | N/A | Trash, usage limits, logs, user roles, user invites |
| **Repository storage** | `blobStoreName` required | `blobStoreName` absent from responses |

The on-prem client is versioned as `/v3`, `/v395`, `/v397` etc. based on NXRM major/minor versions. Cloud has no such version numbers, so this client is versioned by date (`1.YYYYWW.PATCH`), in the style of the [Sonatype Guide API clients](https://github.com/sonatype-nexus-community/sonatype-guide-api-client) but by week, because Cloud ships weekly.

## Supported Languages

| Language | First release | Status |
|----------|---------------|--------|
| Go | 5-Dec-2026 _(`1.202649.0`)_ | [![Go Reference](https://pkg.go.dev/badge/github.com/sonatype-nexus-community/nexus-cloud-api-client-go.svg)](https://pkg.go.dev/github.com/sonatype-nexus-community/nexus-cloud-api-client-go) |
| Python | -- | Not yet |
| Java | -- | Not yet |
| TypeScript | -- | Not yet |

## How Generation Works

```
Cloud Spec (swagger.json)
          |
          v
    update-spec.py
          |
          v
  spec/openapi.yaml
          |
          v
openapi-generator v7.16.0
          |
          v
  Generated Go client
          |
          v
nexus-cloud-api-client-go repo
          |
          v
   Tagged release
```

1. **Spec fetch**: `update-spec.py` retrieves the OpenAPI spec from a Cloud tenant's `/service/rest/swagger.json` (unauthenticated). The URL is supplied via `--url` or the `NXRM_CLOUD_SPEC_URL` environment variable; it is not stored in this repository.
2. **Patch**: Applies Cloud-specific patches (operationId alignment, response schema fixes, security scheme injection).
3. **Generate**: OpenAPI Generator v7.16.0 produces the Go client with `disallowAdditionalPropertiesIfNotPresent: false` to tolerate undeclared fields.
4. **Publish**: The generated module is pushed to `github.com/sonatype-nexus-community/nexus-cloud-api-client-go` with import alias `sonatypecloud`.

## Quick Start: Go Client

Install the generated module:

```bash
go get github.com/sonatype-nexus-community/nexus-cloud-api-client-go@latest
```

Import with alias:

```go
import sonatypecloud "github.com/sonatype-nexus-community/nexus-cloud-api-client-go"
```

### Basic Authentication

Use the service account name as the username and `sat.<token>` as the password. This is the standard auth method for service account tokens.

```go
package main

import (
    "context"
    "fmt"
    "log"

    sonatypecloud "github.com/sonatype-nexus-community/nexus-cloud-api-client-go"
)

func main() {
    cfg := sonatypecloud.NewConfiguration()
    cfg.Servers = sonatypecloud.ServerConfigurations{
        {URL: "https://your-tenant.repo.sonatype.app/service/rest"},
    }

    // Basic auth: username = service account name, password = sat.<token>
    ctx := context.WithValue(context.Background(), sonatypecloud.ContextBasicAuth, sonatypecloud.BasicAuth{
        UserName: "my-service-account",
        Password: "sat.<your-token>",
    })

    client := sonatypecloud.NewAPIClient(cfg)
    repos, resp, err := client.RepositoriesAPI.GetAllRepositories(ctx).Execute()
    if err != nil {
        log.Fatalf("Error: %v", err)
    }
    defer resp.Body.Close()

    for _, repo := range repos {
        fmt.Printf("Repository: %s\n", *repo.Name)
    }
}
```

### Bearer Token Authentication

Alternatively, send the token as a Bearer token in the `Authorization` header.

```go
package main

import (
    "context"
    "fmt"
    "log"

    sonatypecloud "github.com/sonatype-nexus-community/nexus-cloud-api-client-go"
)

func main() {
    cfg := sonatypecloud.NewConfiguration()
    cfg.Servers = sonatypecloud.ServerConfigurations{
        {URL: "https://your-tenant.repo.sonatype.app/service/rest"},
    }

    // Bearer auth: Authorization: Bearer sat.<token>
    ctx := context.WithValue(context.Background(), sonatypecloud.ContextAccessToken, "sat.<your-token>")

    client := sonatypecloud.NewAPIClient(cfg)
    repos, resp, err := client.RepositoriesAPI.GetAllRepositories(ctx).Execute()
    if err != nil {
        log.Fatalf("Error: %v", err)
    }
    defer resp.Body.Close()

    for _, repo := range repos {
        fmt.Printf("Repository: %s\n", *repo.Name)
    }
}
```

See the [Service Account Tokens help page](https://help.sonatype.com/en/service-account-tokens.html) for details on creating and managing tokens.

### Handling Unknown Fields

The generated client is configured with `disallowAdditionalPropertiesIfNotPresent: false`. This means each model struct includes an `AdditionalProperties map[string]interface{}` field that captures any undeclared properties in the JSON response. Unknown fields are preserved on round-trip (marshal/unmarshal). This tolerance is important for Cloud, which may ship new fields ahead of the published spec.

## Known Cloud Behaviors

The following behaviors were verified live on 2026-12-05 against a live Cloud tenant:

| Behavior | Verified |
|----------|----------|
| Both Basic and Bearer auth work | Yes |
| `POST /v1/repositories/*/hosted` ignores undeclared request fields | Yes |
| Repository response bodies have no `storage.blobStoreName` | Yes |
| `/v1/blobstores` returns 404 | Yes |
| `/beta/status/check/cluster` returns 404 | Yes |
| `/v1/status/writable` returns 200 | Yes |
| No `Server` header on any response | Yes |
| Monthly metrics numeric fields may be strings like `"N/A"` | Yes |

**Repository formats available in Cloud (26):** alpine, ansiblegalaxy, apt, cargo, cocoapods, composer, conan, conda, docker, gitlfs, go, helm, huggingface, maven, npm, nuget, oci, p2, pub, pypi, r, raw, rubygems, swift, terraform, yum.

## Versioning

Nexus Repository Cloud is a service with no release numbers, so - in the style of the Sonatype Guide API clients, but weekly - versions are date based: `1.YYYYWW.PATCH`.

- **1**: Always 1. The Go module path has no `/vN` suffix.
- **YYYYWW**: The ISO 8601 week-numbering year and week (UTC, `date -u +%G%V`) of the release. This is the ISO year, so the days around New Year can belong to the neighbouring year's week (for example 29 December 2025 is in `202601`).
- **PATCH**: Starts at 0 each week and increases for every further release in that week. For example the first release in week 49 of 2026 (30 November to 6 December) is `1.202649.0`, the next that week `1.202649.1`, and the first in week 50 `1.202650.0`.

The version does **not** say whether a release is breaking. Cloud ships weekly and the spec can change in any release, so pin to a specific version and read the release notes: each spec-sync PR is labelled `additive` or `breaking` and describes the differences. The spec's `info.version` and SHA256 hash are recorded in the release commit message.

The current version is stored in the `VERSION` file at the repository root and is set by `scripts/bump-version.sh` (also run by the weekly spec sync).

## Changelog

See [CHANGELOG.md](./CHANGELOG.md).

## The Fine Print

Remember:

-   It is worth noting that this is **NOT SUPPORTED** by Sonatype, and is a contribution of ours to the open source community (read: you!)
-   Use this contribution at the risk tolerance that you have
-   Do NOT file Sonatype support tickets related to `nexus-cloud-api-client`
-   DO file issues here on GitHub, so that the community can pitch in

Phew, that was easier than I thought. Last but not least of all - have fun!
