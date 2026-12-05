# Provider Integration Guide

This document provides guidance for integrating `terraform-provider-sonatyperepo` with the Cloud API client.

## Table of Contents

- [Detecting Cloud vs On-Prem](#detecting-cloud-vs-on-prem)
- [On-Prem-Only Features to Disable](#on-prem-only-features-to-disable)
- [Cloud-Specific Behaviors](#cloud-specific-behaviors)
- [Selecting the Client](#selecting-the-client)
- [Schema Differences](#schema-differences)

---

## Detecting Cloud vs On-Prem

Cloud can be distinguished from on-prem by:

1. **No `Server` header**: On-prem returns `Server: Nexus/x.y.z`; Cloud returns no `Server` header.
2. **Cluster status 404**: `/beta/status/check/cluster` returns 404 on Cloud.
3. **Blob stores 404**: `/v1/blobstores` returns 404 on Cloud.

### Recommended Detection Method

Use an explicit provider configuration setting:

```hcl
provider "sonatyperepo" {
  url   = "https://my-tenant.repo.sonatype.app"
  cloud = true  # Explicitly indicate Cloud
}
```

### Auto-Detection (Fallback)

If `cloud` is not set:

1. Make an unauthenticated request to the base URL.
2. Check for `Server` header.
3. If no `Server` header, also check `/beta/status/check/cluster`.
4. If both indicate Cloud, treat as Cloud.

## On-Prem-Only Features to Disable

When running against Cloud, the following resources and data sources have no equivalent and should be disabled or return empty/error:

### Blob Stores

| Resource | Path | Cloud Status |
|----------|------|--------------|
| `nexus_blobstore_file` | `/v1/blobstores/file` | 404 |
| `nexus_blobstore_s3` | `/v1/blobstores/s3` | 404 |
| `nexus_blobstore_azure` | `/v1/blobstores/azure` | 404 |
| All blob store operations | `/v1/blobstores/*` | 404 |

**Action**: Return error on create/read/plan if Cloud detected; exclude from schema.

### LDAP

| Resource | Path | Cloud Status |
|----------|------|--------------|
| `nexus_ldap_server` | `/v1/security/ldap` | 404 |
| All LDAP operations | `/v1/security/ldap/*` | 404 |

**Action**: Exclude from schema.

### SAML

| Resource | Path | Cloud Status |
|----------|------|--------------|
| SAML configuration | `/v1/security/saml` | 404 |
| SAML users | `/v1/security/saml/*`, `/v2/security/saml/users` | 404 |

**Action**: Exclude from schema.

### Email

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Email configuration | `/v1/email/*` | 404 |

**Action**: Exclude from schema.

### Licensing

| Resource | Path | Cloud Status |
|----------|------|--------------|
| License | `/v1/system/license` | 404 |

**Action**: Exclude from schema; Cloud does not expose license management.

### Realms

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Active realms | `/v1/security/realms/*` | 404 |

**Action**: Exclude from schema.

### OAuth2 / OIDC

| Resource | Path | Cloud Status |
|----------|------|--------------|
| OAuth2 configuration | `/v1/security/oauth2/*` | 404 |

**Action**: Exclude from schema.

### SSRF Protection

| Resource | Path | Cloud Status |
|----------|------|--------------|
| SSRF settings | `/v1/security/ssrf-protection` | 404 |

**Action**: Exclude from schema.

### Anonymous Access

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Anonymous settings | `/v1/security/anonymous` | 404 |

**Action**: Exclude from schema; managed by Sonatype.

### Crowd

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Crowd integration | `/v1/security/atlassian-crowd*` | 404 |

**Action**: Exclude from schema.

### Certificates / SSL Truststore

| Resource | Path | Cloud Status |
|----------|------|--------------|
| SSL certificates | `/v1/security/ssl/*` | 404 |

**Action**: Exclude from schema.

### HTTP / Proxy System Settings

| Resource | Path | Cloud Status |
|----------|------|--------------|
| HTTP settings | `/v1/http` | 404 |

**Action**: Exclude from schema.

### Support Zip

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Support zip | `/v1/support/*` | 404 |

**Action**: Exclude from schema.

### Scripts

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Scripts | `/v1/script/*` | 404 |
| Script privileges | `/v1/security/privileges/script*` | 404 |

**Action**: Exclude from schema.

### Reconcile Plan

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Reconcile plan | `/v1/plan/*` | 404 |

**Action**: Exclude from schema.

### System Nodes / Cluster Status

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Cluster status | `/beta/status/check/cluster` | 404 |
| Node status | `/beta/status/check/{nodeId}` | 404 |
| Node information | `/v1/system/node` | 404 |
| System information | `/beta/system/information` | 404 |

**Action**: Return `node_count = 1` for Cloud; skip cluster checks.

### Lifecycle

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Lifecycle | `/v1/lifecycle/*` | 404 |

**Action**: Exclude from schema.

### Data Store

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Data store | `/beta/data-store` | 404 |

**Action**: Exclude from schema.

### EULA

| Resource | Path | Cloud Status |
|----------|------|--------------|
| EULA | `/v1/system/eula` | 404 |

**Action**: Exclude from schema.

### Mandatory Telemetry

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Telemetry | `/v1/system/mandatory-telemetry-acknowledgement` | 404 |

**Action**: Exclude from schema.

### Recovery Mode

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Recovery mode | `/v1/recovery-mode` | 404 |

**Action**: Exclude from schema.

### Secrets / API Key Re-encryption

| Resource | Path | Cloud Status |
|----------|------|--------------|
| Re-encrypt | `/v1/secrets/encryption/re-encrypt`, `/v1/apikeys/encryption/re-encrypt` | 404 |

**Action**: Exclude from schema.

### User Sources

| Resource | Path | Cloud Status |
|----------|------|--------------|
| User sources | `/v1/security/user-sources` | 404 |

**Action**: Exclude from schema.

### User Write Operations

| Operation | Path | Cloud Status |
|-----------|------|--------------|
| Create user | `POST /v1/security/users` | 404 |
| Update user | `PUT /v1/security/users/{userId}` | 404 |
| Change password | `PUT /v1/security/users/{userId}/change-password` | 404 |

**Note**: `GET /v1/security/users` is available on Cloud. User invites (`POST /v1/security/users/invite`) are Cloud-only.

**Action**: Disable create/update/delete for user resource; enable invite.

### IQ Connection

| Aspect | On-Prem | Cloud |
|--------|---------|-------|
| Schema | `IqConnectionXo` | `MTIQTenantConnectionInput` / `MTIQTenantConnectionOutput` |
| Paths | `/v1/iq` | `/v1/iq` (same path, different schema) |

**Action**: Use Cloud-specific schema for `nexus_iq_connection` resource.

## Cloud-Specific Behaviors

### Repository Storage

- **No `blobStoreName`**: Cloud repository responses omit `storage.blobStoreName`. Do not include this field in the schema for Cloud.
- **Create ignores `blobStoreName`**: If sent, Cloud ignores it.

### User Roles

| Operation | Path |
|-----------|------|
| Get user roles | `GET /v1/security/users/{userId}/roles` |
| Set user roles | `PUT /v1/security/users/{userId}/roles` |
| Add roles | `POST /v1/security/users/{userId}/roles/add` |
| Remove roles | `POST /v1/security/users/{userId}/roles/remove` |

**Action**: Expose as a separate resource or nested attribute.

### User Invites

| Operation | Path |
|-----------|------|
| Invite user | `POST /v1/security/users/invite` |

**Action**: Expose as a resource `nexus_user_invite` or data source.

### Trash Operations

| Operation | Path |
|-----------|------|
| Browse all trash | `GET /v1/trash/browse-all` |
| Bulk purge | `POST /v1/trash/bulk-purge` |
| Bulk restore | `POST /v1/trash/bulk-restore` |
| Entity types | `GET /v1/trash/{entityType}` |
| Entity count | `GET /v1/trash/{entityType}/count` |
| Purge entity | `POST /v1/trash/{entityType}/{identifier}/purge` |
| Restore entity | `POST /v1/trash/{entityType}/{identifier}/restore` |

**Action**: Consider exposing as a data source and resource for trash management.

### Usage Limits

| Operation | Path |
|-----------|------|
| Get usage limits | `GET /v1/usage-limits` |

**Action**: Expose as a data source.

### Daily Metrics

| Operation | Path |
|-----------|------|
| Egress metrics | `GET /v1/daily-metrics/egress` |
| Storage metrics | `GET /v1/daily-metrics/storage` |

**Note**: Numeric fields may be `"N/A"` strings when unavailable.

**Action**: Expose as a data source; handle string-or-int via schema.

### Logs

| Operation | Path |
|-----------|------|
| Get logs | `GET /v1/logs/{type}/{year}/{month}/{day}/{hour}` |

**Action**: Expose as a data source for log access.

## Selecting the Client

The provider should select between the on-prem and Cloud clients based on the detection method above.

### Current On-Prem Generations

The provider currently imports:

```go
import (
   RepoV3   "github.com/sonatype-nexus-community/nexus-repo-api-client-go/v3"
    RepoV395 "github.com/sonatype-nexus-community/nexus-repo-api-client-go/v395"
    RepoV397 "github.com/sonatype-nexus-community/nexus-repo-api-client-go/v397"
)
```

### Cloud Import

```go
import CloudV0 "github.com/sonatype-nexus-community/nexus-cloud-api-client-go"
```

### Version Selection Logic

```go
func NewServices(cfg *Config) (*Services, error) {
    if cfg.Cloud {
        return newCloudServices(cfg)
    }
    
    version, err := detectNXRMVersion(cfg.URL)
    if err != nil {
        return nil, err
    }
    
    switch {
    case version >= semver("3.97.0"):
        return newV397Services(cfg)
    case version >= semver("3.95.0"):
        return newV395Services(cfg)
    default:
        return newV3Services(cfg)
    }
}
```

## Schema Differences

### Repository Schemas

| Field | On-Prem | Cloud |
|-------|---------|-------|
| `storage.blobStoreName` | Required | Absent |
| `docker.forceBasicAuth` | Required for Docker | Absent |
| `maven.contentDisposition` | Optional, enum | Absent |

### IQ Connection Schemas

| Field | On-Prem (`IqConnectionXo`) | Cloud (`MTIQTenantConnectionOutput`) |
|-------|---------------------------|--------------------------------------|
| `enabled` | Yes | Yes |
| `url` | Required | Optional |
| `authenticationType` | Required | Absent |
| `username` | Yes | Yes |
| `password` | Yes | Yes |
| `hasFirewall` | Yes | Yes |
| `showLink` | Yes | Yes |
| `licensedSolutions` | Yes | Yes |

### Monthly Metrics

| Field | On-Prem | Cloud |
|-------|---------|-------|
| `requestCount` | `int64` | `int64 \| string` ("N/A") |
| `componentCount` | `int64` | `int64 \| string` ("N/A") |
| `storage` | `int64` | `int64 \| string` ("N/A") - Cloud-only field |
| `egress` | `int64` | `int64 \| string` ("N/A") - Cloud-only field |

**Action**: Use `oneOf` or custom type to handle string-or-int in the provider.

---

## Summary

| Category | On-Prem | Cloud |
|----------|---------|-------|
| Blob stores | Yes | No (404) |
| LDAP | Yes | No (404) |
| SAML | Yes | No (404) |
| Email | Yes | No (404) |
| Licensing | Yes | No (404) |
| Realms | Yes | No (404) |
| OAuth2/OIDC | Yes | No (404) |
| SSRF | Yes | No (404) |
| Anonymous | Yes | No (404) |
| Crowd | Yes | No (404) |
| Certificates | Yes | No (404) |
| HTTP settings | Yes | No (404) |
| Support zip | Yes | No (404) |
| Scripts | Yes | No (404) |
| Reconcile plan | Yes | No (404) |
| Cluster status | Yes | No (404) |
| Lifecycle | Yes | No (404) |
| Data store | Yes | No (404) |
| EULA | Yes | No (404) |
| Telemetry | Yes | No (404) |
| Recovery mode | Yes | No (404) |
| User create/update | Yes | No (404) |
| Tasks | Yes | Yes |
| Capabilities | Yes | Yes |
| Cleanup policies | Yes | Yes |
| Routing rules | Yes | Yes |
| Content selectors | Yes | Yes |
| Roles | Yes | Yes |
| Privileges (non-script) | Yes | Yes |
| Users (GET) | Yes | Yes |
| User roles | No | Yes |
| User invites | No | Yes |
| Service account tokens | Yes | Yes |
| Repositories (26 formats) | Yes | Yes |
| Components/Assets/Search | Yes | Yes |
| Staging | Yes | Yes |
| Tags | Yes | Yes |
| IQ connection | Yes (different schema) | Yes (different schema) |
| Metrics | Yes (partial) | Yes (different fields) |
| Trash | No | Yes |
| Usage limits | No | Yes |
| Logs | No | Yes |
