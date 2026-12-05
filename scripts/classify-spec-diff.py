#!/usr/bin/env python3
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
Classify the nature of differences between two OpenAPI specs.

Outputs exactly one of: 'none', 'additive', or 'breaking' (last line of stdout).

Usage:
    python classify-spec-diff.py OLD_RAW_JSON NEW_RAW_JSON [--markdown-out FILE]

Exit code is 0 on success, non-zero on usage errors.
"""
import argparse
import json
import sys
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Classify OpenAPI spec differences')
    parser.add_argument('old_spec', help='Path to the old spec JSON file')
    parser.add_argument('new_spec', help='Path to the new spec JSON file')
    parser.add_argument('--markdown-out', help='Path to write markdown summary')
    return parser.parse_args()


def load_json(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_operations(spec: dict) -> set:
    """Extract all operations as (path, method) tuples."""
    operations = set()
    for path, methods in spec.get('paths', {}).items():
        for method in methods:
            if method in ['get', 'post', 'put', 'delete', 'patch']:
                operations.add((path, method))
    return operations


def get_schemas(spec: dict) -> set:
    """Extract all schema names."""
    return set(spec.get('components', {}).get('schemas', {}).keys())


def get_schema_properties(spec: dict, schema_name: str) -> dict:
    """Get properties and their details for a schema."""
    schema = spec.get('components', {}).get('schemas', {}).get(schema_name, {})
    return schema.get('properties', {})


def get_required_properties(spec: dict, schema_name: str) -> set:
    """Get the set of required properties for a schema."""
    schema = spec.get('components', {}).get('schemas', {}).get(schema_name, {})
    return set(schema.get('required', []))


def get_property_type(schema: dict, prop_name: str) -> Any:
    """Get the type of a property in a schema."""
    props = schema.get('properties', {})
    if prop_name in props:
        return props[prop_name].get('type')
    return None


def get_property_enum(schema: dict, prop_name: str) -> set:
    """Get the enum values for a property in a schema."""
    props = schema.get('properties', {})
    if prop_name in props:
        enum = props[prop_name].get('enum', [])
        return set(enum) if enum else set()
    return set()


def classify_diff(old_spec: dict, new_spec: dict) -> tuple:
    """
    Classify differences between two specs.

    Returns (classification, details) where:
    - classification is 'none', 'additive', or 'breaking'
    - details is a dict with specific changes found
    """
    details = {
        'added_operations': [],
        'removed_operations': [],
        'added_schemas': [],
        'removed_schemas': [],
        'added_properties': [],
        'removed_properties': [],
        'newly_required': [],
        'type_changes': [],
        'enum_narrowing': [],
        'operation_id_changes': [],
        'added_required_request_properties': [],
    }

    has_breaking = False
    has_additive = False

    # Compare operations
    old_ops = get_operations(old_spec)
    new_ops = get_operations(new_spec)

    added_ops = new_ops - old_ops
    removed_ops = old_ops - new_ops

    if added_ops:
        details['added_operations'] = sorted([f'{m.upper()} {p}' for p, m in added_ops])
        has_additive = True

    if removed_ops:
        details['removed_operations'] = sorted([f'{m.upper()} {p}' for p, m in removed_ops])
        has_breaking = True

    # Compare schemas
    old_schemas = get_schemas(old_spec)
    new_schemas = get_schemas(new_spec)

    added_schemas = new_schemas - old_schemas
    removed_schemas = old_schemas - new_schemas

    if added_schemas:
        details['added_schemas'] = sorted(added_schemas)
        has_additive = True

    if removed_schemas:
        details['removed_schemas'] = sorted(removed_schemas)
        has_breaking = True

    # Compare properties in common schemas
    common_schemas = old_schemas & new_schemas
    old_components = old_spec.get('components', {}).get('schemas', {})
    new_components = new_spec.get('components', {}).get('schemas', {})

    for schema_name in common_schemas:
        old_schema = old_components.get(schema_name, {})
        new_schema = new_components.get(schema_name, {})

        old_props = set(old_schema.get('properties', {}).keys())
        new_props = set(new_schema.get('properties', {}).keys())

        # Added properties
        for prop in new_props - old_props:
            details['added_properties'].append(f'{schema_name}.{prop}')
            has_additive = True

        # Removed properties
        for prop in old_props - new_props:
            details['removed_properties'].append(f'{schema_name}.{prop}')
            has_breaking = True

        # Compare required sets
        old_required = set(old_schema.get('required', []))
        new_required = set(new_schema.get('required', []))

        # Properties that became required in responses (breaking for readers)
        # and properties that became required in requests (breaking for writers)
        newly_req = new_required - old_required
        if newly_req:
            for prop in newly_req:
                details['newly_required'].append(f'{schema_name}.{prop}')
            has_breaking = True

        # Type changes on common properties
        for prop in old_props & new_props:
            old_type = old_schema['properties'][prop].get('type')
            new_type = new_schema['properties'][prop].get('type')
            if old_type != new_type and old_type and new_type:
                details['type_changes'].append(
                    f'{schema_name}.{prop}: {old_type} -> {new_type}'
                )
                has_breaking = True

            # Enum narrowing
            old_enum = set(old_schema['properties'][prop].get('enum', []))
            new_enum = set(new_schema['properties'][prop].get('enum', []))
            if old_enum and new_enum and new_enum < old_enum:
                removed_enum = old_enum - new_enum
                details['enum_narrowing'].append(
                    f'{schema_name}.{prop}: removed {sorted(removed_enum)}'
                )
                has_breaking = True

    # Check operationId changes
    old_op_ids = {}
    new_op_ids = {}

    for path, methods in old_spec.get('paths', {}).items():
        for method in methods:
            if method in ['get', 'post', 'put', 'delete', 'patch']:
                op_id = methods[method].get('operationId')
                if op_id:
                    old_op_ids[(path, method)] = op_id

    for path, methods in new_spec.get('paths', {}).items():
        for method in methods:
            if method in ['get', 'post', 'put', 'delete', 'patch']:
                op_id = methods[method].get('operationId')
                if op_id:
                    new_op_ids[(path, method)] = op_id

    for key in set(old_op_ids.keys()) & set(new_op_ids.keys()):
        if old_op_ids[key] != new_op_ids[key]:
            details['operation_id_changes'].append(
                f'{key[1].upper()} {key[0]}: {old_op_ids[key]} -> {new_op_ids[key]}'
            )
            has_breaking = True

    # Determine classification
    if has_breaking:
        classification = 'breaking'
    elif has_additive:
        classification = 'additive'
    else:
        classification = 'none'

    return classification, details


def format_markdown(details: dict) -> str:
    """Format the diff details as markdown."""
    lines = ['# Spec Diff Summary\n']

    if details['added_operations']:
        lines.append('## Added Operations\n')
        for op in details['added_operations']:
            lines.append(f'- {op}\n')
        lines.append('\n')

    if details['removed_operations']:
        lines.append('## Removed Operations\n')
        for op in details['removed_operations']:
            lines.append(f'- {op}\n')
        lines.append('\n')

    if details['added_schemas']:
        lines.append('## Added Schemas\n')
        for s in details['added_schemas']:
            lines.append(f'- {s}\n')
        lines.append('\n')

    if details['removed_schemas']:
        lines.append('## Removed Schemas\n')
        for s in details['removed_schemas']:
            lines.append(f'- {s}\n')
        lines.append('\n')

    if details['added_properties']:
        lines.append('## Added Properties\n')
        for p in details['added_properties']:
            lines.append(f'- {p}\n')
        lines.append('\n')

    if details['removed_properties']:
        lines.append('## Removed Properties\n')
        for p in details['removed_properties']:
            lines.append(f'- {p}\n')
        lines.append('\n')

    if details['newly_required']:
        lines.append('## Newly Required Properties\n')
        for p in details['newly_required']:
            lines.append(f'- {p}\n')
        lines.append('\n')

    if details['type_changes']:
        lines.append('## Type Changes\n')
        for t in details['type_changes']:
            lines.append(f'- {t}\n')
        lines.append('\n')

    if details['enum_narrowing']:
        lines.append('## Enum Narrowing\n')
        for e in details['enum_narrowing']:
            lines.append(f'- {e}\n')
        lines.append('\n')

    if details['operation_id_changes']:
        lines.append('## OperationId Changes\n')
        for o in details['operation_id_changes']:
            lines.append(f'- {o}\n')
        lines.append('\n')

    return ''.join(lines)


def main() -> int:
    args = parse_args()

    try:
        old_spec = load_json(args.old_spec)
        new_spec = load_json(args.new_spec)
    except Exception as e:
        print(f'Error loading specs: {e}', file=sys.stderr)
        return 1

    classification, details = classify_diff(old_spec, new_spec)

    # Print markdown summary if requested
    if args.markdown_out:
        md = format_markdown(details)
        with open(args.markdown_out, 'w', encoding='utf-8') as f:
            f.write(md)

    # Print classification (last line)
    print(classification)

    return 0


if __name__ == '__main__':
    sys.exit(main())
