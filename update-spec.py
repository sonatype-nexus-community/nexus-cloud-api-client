#
# Copyright 2019-Present Sonatype Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""
Download and patch the Nexus Repository Cloud OpenAPI spec.

This script fetches the public spec from Sonatype Nexus Repository Cloud,
normalises it deterministically, applies patches for generator compatibility,
and outputs both the raw snapshot and the patched OpenAPI YAML.

Usage:
    python update-spec.py [--url URL] [--from-file PATH] [--raw-out PATH] [--out PATH]

The spec URL (a Cloud tenant's /service/rest/swagger.json) has no default: pass --url or set
the NXRM_CLOUD_SPEC_URL environment variable. Use --from-file to work offline.
"""
import argparse
import json
import logging
import os
import re
import sys
from typing import Any, Optional

import requests
from yaml import dump as yaml_dump

try:
    from yaml import CDumper as Dumper
except ImportError:
    from yaml import Dumper

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

DEFAULT_RAW_OUT = 'spec/cloud-swagger.raw.json'
DEFAULT_PATCHED_OUT = 'spec/openapi.yaml'


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description='Download and patch Nexus Repository Cloud OpenAPI spec'
    )
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument(
        '--url',
        default=os.environ.get('NXRM_CLOUD_SPEC_URL'),
        help='URL to fetch the Cloud spec from (default: NXRM_CLOUD_SPEC_URL env)'
    )
    source_group.add_argument(
        '--from-file',
        help='Read raw spec from a local file instead of fetching'
    )
    parser.add_argument(
        '--raw-out',
        default=DEFAULT_RAW_OUT,
        help='Path to write the normalised raw spec (default: spec/cloud-swagger.raw.json)'
    )
    parser.add_argument(
        '--out',
        default=DEFAULT_PATCHED_OUT,
        help='Path to write the patched OpenAPI YAML (default: spec/openapi.yaml)'
    )
    args = parser.parse_args()
    if not args.from_file and not args.url:
        parser.error('no spec source: pass --url, set NXRM_CLOUD_SPEC_URL, or use --from-file')
    return args


def fetch_spec(url: str) -> dict:
    """Fetch the OpenAPI spec from the given URL."""
    logger.info('Fetching spec from the configured Cloud URL')
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.json()


def load_spec_from_file(path: str) -> dict:
    """Load the OpenAPI spec from a local file."""
    logger.info(f'Loading spec from {path}')
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def normalise_spec(spec: dict) -> dict:
    """Normalise the spec for deterministic output (sorted keys, consistent formatting)."""
    # JSON dumps with sort_keys ensures deterministic ordering
    return json.loads(json.dumps(spec, sort_keys=True))


def get_version(spec: dict) -> str:
    """Extract the version from the spec's info.version field."""
    version = spec.get('info', {}).get('version', 'unknown')
    if not version:
        logger.warning('No version found in spec info.version')
        version = 'unknown'
    return version


def validate_openapi3(spec: dict) -> None:
    """Validate that the spec is OpenAPI 3.x."""
    openapi_version = spec.get('openapi', '')
    if not openapi_version:
        raise ValueError('Spec is missing openapi field - not a valid OpenAPI document')
    if not openapi_version.startswith('3.'):
        raise ValueError(f'Spec is not OpenAPI 3.x (found: {openapi_version})')
    logger.info(f'Validated OpenAPI version: {openapi_version}')


def ensure_response(spec: dict, path: str, method: str, code: str, description: str) -> None:
    """
    Ensure a response entry exists for the given path/method/code.

    NXRM has, on occasion, dropped a response entirely from the generated Swagger doc,
    or left the response in place but stripped its `content`. Recreate whichever part
    is missing before patching its content.
    """
    if path not in spec['paths']:
        logger.warning(f'Path {path} not found in spec - skipping response ensure')
        return
    if method not in spec['paths'][path]:
        logger.warning(f'Method {method} not found on {path} - skipping response ensure')
        return

    responses = spec['paths'][path][method]['responses']
    existing = responses.get(code)
    if existing is None or 'content' not in existing:
        responses[code] = {
            'description': existing.get('description', description) if existing else description,
            'content': {
                'application/json': {
                    'schema': {}
                }
            }
        }


def ensure_schema(spec: dict, schema_name: str) -> bool:
    """Ensure a schema exists in components.schemas. Returns True if it exists."""
    schemas = spec.get('components', {}).get('schemas', {})
    if schema_name in schemas:
        return True
    logger.warning(f'Schema {schema_name} not found in spec - some patches may not apply')
    return False


def rewrite_info(spec: dict, version: str) -> None:
    """Rewrite the info block with Cloud-specific metadata."""
    logger.info('Rewriting info block')
    spec['info'] = {
        'title': 'Sonatype Nexus Repository Cloud',
        'description': (
            f'This documents the available APIs into [Sonatype Nexus Repository Cloud]'
            f'(https://www.sonatype.com/products/nexus-repository-cloud) as of spec version {version}. '
            f'See the [help site](https://help.sonatype.com/en/nexus-repository.html) for documentation.'
        ),
        'contact': {
            'name': 'Sonatype Community Maintainers',
            'url': 'https://github.com/sonatype-nexus-community'
        },
        'license': {
            'name': 'Apache-2.0',
            'url': 'http://www.apache.org/licenses/LICENSE-2.0.html'
        },
        'version': version
    }


def add_security_schemes(spec: dict) -> None:
    """Add securitySchemes for BasicAuth and BearerAuth."""
    logger.info('Adding securitySchemes')
    if 'components' not in spec:
        spec['components'] = {}
    if 'securitySchemes' not in spec['components']:
        spec['components']['securitySchemes'] = {}

    spec['components']['securitySchemes']['BasicAuth'] = {
        'type': 'http',
        'scheme': 'basic',
        'description': 'HTTP Basic Authentication using service account name as username and token as password.'
    }
    spec['components']['securitySchemes']['BearerAuth'] = {
        'type': 'http',
        'scheme': 'bearer',
        'description': 'Bearer token authentication using a service account token (sat.<value>).'
    }

    # Add global security allowing either scheme
    spec['security'] = [
        {'BasicAuth': []},
        {'BearerAuth': []}
    ]


def pin_repository_operation_ids(spec: dict) -> None:
    """Pin deterministic operationIds for /v1/repositories/** operations."""
    logger.info('Pinning operationIds for /v1/repositories/* paths')
    count = 0

    # Pin GET /v1/repositories
    if '/v1/repositories' in spec['paths'] and 'get' in spec['paths']['/v1/repositories']:
        spec['paths']['/v1/repositories']['get']['operationId'] = 'getAllRepositories'
        count += 1

    # Pin operationIds for /v1/repositories/{format}/{type}/{repositoryName}
    for path in list(spec['paths'].keys()):
        if path.startswith('/v1/repositories/'):
            path_parts = path.split('/')
            # Expected: ['', 'v1', 'repositories', format, type, '{repositoryName}']
            if len(path_parts) >= 6:
                fmt = path_parts[3]
                typ = path_parts[4]
                for method in spec['paths'][path]:
                    if method.lower() == 'get' and '{repositoryName}' in path:
                        spec['paths'][path][method]['operationId'] = f'get{fmt.capitalize()}{typ.capitalize()}Repository'
                        count += 1
                    elif method.lower() == 'post':
                        spec['paths'][path][method]['operationId'] = f'create{fmt.capitalize()}{typ.capitalize()}Repository'
                        count += 1
                    elif method.lower() == 'put':
                        spec['paths'][path][method]['operationId'] = f'update{fmt.capitalize()}{typ.capitalize()}Repository'
                        count += 1

    logger.info(f'   Pinned {count} repository operation IDs')


def pin_privilege_operation_ids(spec: dict) -> None:
    """Pin deterministic operationIds for /v1/security/privileges/** operations."""
    logger.info('Pinning operationIds for /v1/security/privileges/* paths')
    count = 0

    # Pin GET /v1/security/privileges
    if '/v1/security/privileges' in spec['paths'] and 'get' in spec['paths']['/v1/security/privileges']:
        spec['paths']['/v1/security/privileges']['get']['operationId'] = 'getAllPrivileges'
        count += 1

    # Pin operationIds for /v1/security/privileges/{type}
    for path in list(spec['paths'].keys()):
        if path.startswith('/v1/security/privileges/'):
            path_parts = path.split('/')
            # Expected: ['', 'v1', 'security', 'privileges', type] or
            #           ['', 'v1', 'security', 'privileges', type, '{privilegeName}']
            if len(path_parts) == 5:
                # POST /v1/security/privileges/{type}
                typ = path_parts[4]
                if 'post' in spec['paths'][path]:
                    spec['paths'][path]['post']['operationId'] = f'create{typ.capitalize()}Privilege'
                    count += 1
            elif len(path_parts) == 6:
                # PUT /v1/security/privileges/{type}/{privilegeName}
                typ = path_parts[4]
                if 'put' in spec['paths'][path]:
                    spec['paths'][path]['put']['operationId'] = f'update{typ.capitalize()}Privilege'
                    count += 1

    logger.info(f'   Pinned {count} privilege operation IDs')


def fix_repository_response_schemas(spec: dict) -> None:
    """
    Fix repository GET response schemas.

    Cloud's raw spec types every GET /v1/repositories/{format}/{type}/{repositoryName}
    as the 5-field AbstractApiRepository, but real responses contain the full repository
    body. We create rich response schemas via allOf of the matching *RepositoryApiRequest
    schema plus {format, type, url}.

    We derive the list dynamically from Cloud's paths rather than hard-coding.
    """
    logger.info('Fixing repository GET response schemas')

    # Find all repository format/type combinations from paths
    repo_formats_types = {}  # {(format, type): [path, ...]}
    for path in spec['paths']:
        if path.startswith('/v1/repositories/') and '{repositoryName}' in path:
            parts = path.split('/')
            if len(parts) >= 6:
                fmt = parts[3]
                typ = parts[4]
                if (fmt, typ) not in repo_formats_types:
                    repo_formats_types[(fmt, typ)] = []
                repo_formats_types[(fmt, typ)].append(path)

    # Map format path segment to schema base name
    # e.g., 'maven' -> 'Maven', 'gitlfs' -> 'GitLfs'
    format_to_base = {
        'ansiblegalaxy': 'AnsibleGalaxy',
        'gitlfs': 'GitLfs',
        'go': 'Golang',
        'huggingface': 'HuggingFace',
        'p2': 'P2',
        'rubygems': 'RubyGems',
    }
    for (fmt, typ) in repo_formats_types:
        if fmt not in format_to_base:
            format_to_base[fmt] = fmt.capitalize()

    count = 0
    for (fmt, typ), paths in repo_formats_types.items():
        base = format_to_base.get(fmt, fmt.capitalize())
        request_schema = f'{base}{typ.capitalize()}RepositoryApiRequest'
        response_schema = f'{base}{typ.capitalize()}ApiRepository'

        # Cloud may already ship a complete response schema whose name differs only by case
        # (e.g. PyPiProxyApiRepository vs PypiProxyApiRepository). Creating a second one would collide on
        # case-insensitive file systems (generated docs/*.md) and the Go module zip would be rejected,
        # so use the existing schema as the response type.
        existing_by_lower = {n.lower(): n for n in spec['components']['schemas']}
        existing = existing_by_lower.get(response_schema.lower())
        if existing is not None and existing != response_schema:
            logger.info(f'   Reusing existing schema {existing} for ({fmt}/{typ})')
            for path in paths:
                if 'get' in spec['paths'][path]:
                    ensure_response(spec, path, 'get', '200', 'successful operation')
                    spec['paths'][path]['get']['responses']['200']['content']['application/json']['schema'] = {
                        '$ref': f'#/components/schemas/{existing}'
                    }
                    count += 1
            continue

        # Check if request schema exists
        if not ensure_schema(spec, request_schema):
            # Try alternative naming (e.g., PyPi vs Pypi)
            alt_base = fmt.upper() if fmt in ['pypi', 'npm', 'oci'] else base
            request_schema = f'{alt_base}{typ.capitalize()}RepositoryApiRequest'
            if not ensure_schema(spec, request_schema):
                logger.warning(f'   Skipping ({fmt}/{typ}) - no matching request schema found')
                continue

        # Create the response schema using allOf
        spec['components']['schemas'][response_schema] = {
            'allOf': [
                {'$ref': f'#/components/schemas/{request_schema}'},
                {
                    'type': 'object',
                    'required': ['format', 'type', 'url'],
                    'properties': {
                        'format': {'type': 'string', 'default': fmt},
                        'type': {'type': 'string', 'default': typ},
                        'url': {'type': 'string'}
                    }
                }
            ]
        }

        # Update the GET response for this path
        for path in paths:
            if 'get' in spec['paths'][path]:
                ensure_response(spec, path, 'get', '200', 'successful operation')
                spec['paths'][path]['get']['responses']['200']['content']['application/json']['schema'] = {
                    '$ref': f'#/components/schemas/{response_schema}'
                }
                count += 1

    logger.info(f'   Fixed {count} repository GET response schemas')


def assert_no_case_collisions(spec: dict) -> None:
    """Fail if two schema names differ only by case.

    Generators derive file names from schema names. Names that differ only by case collide on
    case-insensitive file systems and make the published Go module unusable (the module proxy
    refuses to build the zip).
    """
    by_lower: dict = {}
    for name in spec.get('components', {}).get('schemas', {}):
        by_lower.setdefault(name.lower(), []).append(name)
    collisions = {k: v for k, v in by_lower.items() if len(v) > 1}
    if collisions:
        logger.error(f'Schema names that differ only by case: {sorted(collisions.values())}')
        sys.exit(1)


def fix_cleanup_policy_schemas(spec: dict) -> None:
    """Add response schemas for cleanup policy endpoints if missing."""
    logger.info('Fixing cleanup policy response schemas')

    # GET /v1/cleanup-policies
    if '/v1/cleanup-policies' in spec['paths']:
        if 'get' in spec['paths']['/v1/cleanup-policies']:
            ensure_response(spec, '/v1/cleanup-policies', 'get', '200', 'The list of existing policies')
            if ensure_schema(spec, 'CleanupPolicyResourceXO'):
                spec['paths']['/v1/cleanup-policies']['get']['responses']['200']['content'] = {
                    'application/json': {
                        'schema': {
                            'type': 'array',
                            'items': {'$ref': '#/components/schemas/CleanupPolicyResourceXO'}
                        }
                    }
                }
                logger.info('   Fixed GET /v1/cleanup-policies response')

    # GET /v1/cleanup-policies/{name}
    if '/v1/cleanup-policies/{name}' in spec['paths']:
        if 'get' in spec['paths']['/v1/cleanup-policies/{name}']:
            ensure_response(spec, '/v1/cleanup-policies/{name}', 'get', '200', 'Policy if exists')
            if ensure_schema(spec, 'CleanupPolicyResourceXO'):
                spec['paths']['/v1/cleanup-policies/{name}']['get']['responses']['200']['content'] = {
                    'application/json': {
                        'schema': {'$ref': '#/components/schemas/CleanupPolicyResourceXO'}
                    }
                }
                logger.info('   Fixed GET /v1/cleanup-policies/{name} response')


def fix_page_typed_operations(spec: dict) -> None:
    """
    Fix operations mistakenly typed as generic Page.

    Cloud's spec declares list operations as returning the generic, untyped Page
    schema (items: object) even though the response body is actually a page of
    a specific type. Point each at its typed schema if it exists.
    """
    logger.info('Fixing Page-typed operations')

    # Check which typed Page schemas exist
    schemas = spec.get('components', {}).get('schemas', {})

    page_operations = {
        '/v1/components': 'PageComponentXO',
        '/v1/assets': 'PageAssetXO',
        '/v1/configuration/assets': 'PageAssetXO',
    }

    for path, typed_schema in page_operations.items():
        if path not in spec['paths']:
            continue
        if typed_schema not in schemas:
            logger.warning(f'   Typed schema {typed_schema} not found, skipping {path}')
            continue
        if 'get' in spec['paths'][path]:
            spec['paths'][path]['get']['responses']['200']['content']['application/json']['schema'] = {
                '$ref': f'#/components/schemas/{typed_schema}'
            }
            logger.info(f'   Set {path} to {typed_schema}')


def fix_input_stream_schema(spec: dict) -> None:
    """Fix InputStream schema to be string/binary."""
    schemas = spec.get('components', {}).get('schemas', {})
    if 'InputStream' in schemas:
        logger.info('Fixing InputStream schema')
        spec['components']['schemas']['InputStream'] = {
            'type': 'string',
            'format': 'binary'
        }


def fix_license_request_body(spec: dict) -> None:
    """Fix POST /v1/system/license request body to be binary instead of object."""
    if '/v1/system/license' in spec['paths']:
        if 'post' in spec['paths']['/v1/system/license']:
            logger.info('Fixing POST /v1/system/license request body')
            path_obj = spec['paths']['/v1/system/license']['post']
            if 'requestBody' in path_obj:
                content = path_obj['requestBody'].get('content', {})
                if 'application/octet-stream' in content:
                    content['application/octet-stream']['schema'] = {
                        'type': 'string',
                        'format': 'binary'
                    }


def backfill_response_descriptions(spec: dict) -> None:
    """Backfill missing 200 response descriptions for repository GET endpoints."""
    logger.info('Backfilling missing 200 response descriptions')
    count = 0
    for path in spec['paths']:
        if path.startswith('/v1/repositories/'):
            get_op = spec['paths'][path].get('get')
            if get_op and '200' in get_op.get('responses', {}):
                if 'description' not in get_op['responses']['200']:
                    get_op['responses']['200']['description'] = 'successful operation'
                    count += 1
    logger.info(f'   Fixed {count} missing response descriptions')


def check_unique_operation_ids(spec: dict) -> list:
    """Check for duplicate operationIds and return list of duplicates."""
    op_id_to_paths = {}
    for path, methods in spec['paths'].items():
        for method, operation in methods.items():
            if method in ['get', 'post', 'put', 'delete', 'patch']:
                op_id = operation.get('operationId')
                if op_id:
                    if op_id not in op_id_to_paths:
                        op_id_to_paths[op_id] = []
                    op_id_to_paths[op_id].append(f'{method.upper()} {path}')

    duplicates = {op_id: paths for op_id, paths in op_id_to_paths.items() if len(paths) > 1}

    if duplicates:
        logger.warning(f'Found {len(duplicates)} duplicate operationIds:')
        for op_id, paths in duplicates.items():
            logger.warning(f'   {op_id}: {paths}')

    return list(duplicates.keys())


def disambiguate_operation_ids(spec: dict) -> None:
    """Detect and disambiguate duplicate operationIds."""
    duplicates = check_unique_operation_ids(spec)
    if not duplicates:
        return

    logger.info('Disambiguating duplicate operationIds')
    for op_id in duplicates:
        # Find all occurrences and disambiguate with suffix
        occurrences = []
        for path, methods in spec['paths'].items():
            for method, operation in methods.items():
                if method in ['get', 'post', 'put', 'delete', 'patch']:
                    if operation.get('operationId') == op_id:
                        occurrences.append((path, method, operation))

        # Disambiguate: first keeps original, others get suffix
        for i, (path, method, operation) in enumerate(occurrences[1:], start=2):
            new_id = f'{op_id}_{i}'
            operation['operationId'] = new_id
            logger.info(f'   Renamed {method.upper()} {path} operationId to {new_id}')


def load_privilege_schema() -> dict:
    """Load the ApiPrivilegeRequest schema from snippets."""
    snippet_path = os.path.join(os.path.dirname(__file__), 'snippets', 'ApiPrivilegeRequest.json')
    with open(snippet_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def fix_privilege_schemas(spec: dict) -> None:
    """Inject the ApiPrivilegeRequest schema for privilege operations."""
    logger.info('Fixing privilege schemas')

    # Load the snippet
    try:
        privilege_schema = load_privilege_schema()
    except FileNotFoundError:
        logger.warning('   snippets/ApiPrivilegeRequest.json not found - skipping privilege schema fix')
        return

    spec['components']['schemas']['ApiPrivilegeRequest'] = privilege_schema

    # Fix GET /v1/security/privileges response
    if '/v1/security/privileges' in spec['paths']:
        if 'get' in spec['paths']['/v1/security/privileges']:
            ensure_response(spec, '/v1/security/privileges', 'get', '200', 'successful operation')
            spec['paths']['/v1/security/privileges']['get']['responses']['200']['content'] = {
                'application/json': {
                    'schema': {
                        'type': 'array',
                        'items': {'$ref': '#/components/schemas/ApiPrivilegeRequest'}
                    }
                }
            }

    # Fix GET /v1/security/privileges/{privilegeName} response
    if '/v1/security/privileges/{privilegeName}' in spec['paths']:
        if 'get' in spec['paths']['/v1/security/privileges/{privilegeName}']:
            ensure_response(spec, '/v1/security/privileges/{privilegeName}', 'get', '200', 'successful operation')
            spec['paths']['/v1/security/privileges/{privilegeName}']['get']['responses']['200']['content'] = {
                'application/json': {
                    'schema': {'$ref': '#/components/schemas/ApiPrivilegeRequest'}
                }
            }

    logger.info('   Done')


def main() -> int:
    """Main entry point."""
    args = parse_args()

    # Load or fetch the spec
    if args.from_file:
        raw_spec = load_spec_from_file(args.from_file)
    else:
        raw_spec = fetch_spec(args.url)

    # Validate it's OpenAPI 3.x
    validate_openapi3(raw_spec)

    # Get version from info.version (no Server header in Cloud)
    version = get_version(raw_spec)
    logger.info(f'Cloud spec version: {version}')

    # Normalise for deterministic output
    normalised_spec = normalise_spec(raw_spec)

    # Work on a copy for patching
    spec = json.loads(json.dumps(normalised_spec))

    # Apply all patches
    rewrite_info(spec, version)
    add_security_schemes(spec)
    pin_repository_operation_ids(spec)
    pin_privilege_operation_ids(spec)
    fix_repository_response_schemas(spec)
    fix_cleanup_policy_schemas(spec)
    fix_page_typed_operations(spec)
    fix_input_stream_schema(spec)
    fix_license_request_body(spec)
    backfill_response_descriptions(spec)
    fix_privilege_schemas(spec)

    # Check for and disambiguate duplicate operationIds
    disambiguate_operation_ids(spec)

    assert_no_case_collisions(spec)

    # Ensure deterministic output
    spec = json.loads(json.dumps(spec, sort_keys=True))

    # Write raw spec
    script_dir = os.path.dirname(os.path.abspath(__file__))
    raw_out_path = os.path.join(script_dir, args.raw_out) if not os.path.isabs(args.raw_out) else args.raw_out
    os.makedirs(os.path.dirname(raw_out_path), exist_ok=True)
    with open(raw_out_path, 'w', encoding='utf-8') as f:
        json.dump(normalised_spec, f, indent=2, sort_keys=True)
        f.write('\n')
    logger.info(f'Wrote normalised raw spec to {raw_out_path}')

    # Write patched YAML
    out_path = os.path.join(script_dir, args.out) if not os.path.isabs(args.out) else args.out
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        yaml_dump(spec, f, Dumper=Dumper, default_flow_style=False, sort_keys=True)
    logger.info(f'Wrote patched spec to {out_path}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
