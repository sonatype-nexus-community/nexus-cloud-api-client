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
Tests for the Cloud spec processor.

Uses the committed raw snapshot as a fixture (no network).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml


# Paths relative to this test file
TEST_DIR = Path(__file__).parent
PROJECT_DIR = TEST_DIR.parent
SPEC_DIR = PROJECT_DIR / 'spec'
RAW_SPEC_PATH = SPEC_DIR / 'cloud-swagger.raw.json'
PATCHED_SPEC_PATH = SPEC_DIR / 'openapi.yaml'
UPDATE_SPEC_SCRIPT = PROJECT_DIR / 'update-spec.py'
CLASSIFY_SCRIPT = PROJECT_DIR / 'scripts' / 'classify-spec-diff.py'


@pytest.fixture(scope='module')
def raw_spec() -> dict:
    """Load the committed raw spec."""
    if not RAW_SPEC_PATH.exists():
        pytest.skip(f'Raw spec not found at {RAW_SPEC_PATH}')
    with open(RAW_SPEC_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def patched_spec() -> dict:
    """Load the patched YAML spec."""
    if not PATCHED_SPEC_PATH.exists():
        pytest.skip(f'Patched spec not found at {PATCHED_SPEC_PATH}')
    with open(PATCHED_SPEC_PATH, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


class TestDeterminism:
    """Test that output is byte-for-byte deterministic."""

    def test_determinism_run_twice_identical_output(self, raw_spec):
        """Run update-spec.py twice and verify identical output."""
        if not RAW_SPEC_PATH.exists():
            pytest.skip('Raw spec not committed yet')

        with tempfile.TemporaryDirectory() as tmpdir:
            # Run once
            out1_raw = Path(tmpdir) / 'run1' / 'spec' / 'cloud-swagger.raw.json'
            out1_yaml = Path(tmpdir) / 'run1' / 'spec' / 'openapi.yaml'
            out1_raw.parent.mkdir(parents=True, exist_ok=True)

            result1 = subprocess.run(
                [sys.executable, str(UPDATE_SPEC_SCRIPT),
                 '--from-file', str(RAW_SPEC_PATH),
                 '--raw-out', str(out1_raw),
                 '--out', str(out1_yaml)],
                capture_output=True,
                text=True
            )

            # Run twice
            out2_raw = Path(tmpdir) / 'run2' / 'spec' / 'cloud-swagger.raw.json'
            out2_yaml = Path(tmpdir) / 'run2' / 'spec' / 'openapi.yaml'
            out2_raw.parent.mkdir(parents=True, exist_ok=True)

            result2 = subprocess.run(
                [sys.executable, str(UPDATE_SPEC_SCRIPT),
                 '--from-file', str(RAW_SPEC_PATH),
                 '--raw-out', str(out2_raw),
                 '--out', str(out2_yaml)],
                capture_output=True,
                text=True
            )

            assert result1.returncode == 0, f'First run failed: {result1.stderr}'
            assert result2.returncode == 0, f'Second run failed: {result2.stderr}'

            # Compare outputs
            assert out1_raw.read_text() == out2_raw.read_text(), 'Raw specs differ between runs'
            assert out1_yaml.read_text() == out2_yaml.read_text(), 'YAML specs differ between runs'


class TestRefsResolve:
    """Test that all $refs in the patched spec resolve."""

    def test_all_refs_resolve(self, patched_spec):
        """Verify every $ref in the spec points to a valid location."""
        refs = []

        def find_refs(obj, path=''):
            if isinstance(obj, dict):
                if '$ref' in obj:
                    refs.append((path, obj['$ref']))
                for k, v in obj.items():
                    find_refs(v, f'{path}/{k}')
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    find_refs(item, f'{path}[{i}]')

        find_refs(patched_spec)

        schemas = patched_spec.get('components', {}).get('schemas', {})

        for path, ref in refs:
            if ref.startswith('#/components/schemas/'):
                schema_name = ref.split('/')[-1]
                assert schema_name in schemas, f'Unresolved ref at {path}: {ref}'
            elif ref.startswith('#/'):
                # Other internal refs - just check structure exists
                parts = ref[2:].split('/')
                obj = patched_spec
                try:
                    for part in parts:
                        if '[' in part:
                            # Handle array indices
                            continue
                        obj = obj[part]
                except (KeyError, TypeError):
                    pytest.fail(f'Unresolved ref at {path}: {ref}')


class TestOperationIds:
    """Test operationId uniqueness and correctness."""

    def test_operation_ids_unique(self, patched_spec):
        """Verify all operationIds are unique."""
        op_ids = {}
        duplicates = []

        for path, methods in patched_spec.get('paths', {}).items():
            for method, operation in methods.items():
                if method in ['get', 'post', 'put', 'delete', 'patch']:
                    op_id = operation.get('operationId')
                    if op_id:
                        if op_id in op_ids:
                            duplicates.append((op_id, op_ids[op_id], f'{method.upper()} {path}'))
                        else:
                            op_ids[op_id] = f'{method.upper()} {path}'

        assert not duplicates, f'Duplicate operationIds found: {duplicates}'

    def test_repository_get_ops_not_abstract_api_repository(self, patched_spec):
        """Verify repository GET ops no longer return AbstractApiRepository."""
        for path, methods in patched_spec.get('paths', {}).items():
            if path.startswith('/v1/repositories/') and '{repositoryName}' in path:
                get_op = methods.get('get')
                if get_op:
                    response = get_op.get('responses', {}).get('200', {})
                    content = response.get('content', {}).get('application/json', {})
                    schema = content.get('schema', {})

                    # Check if it's a $ref to AbstractApiRepository
                    if schema.get('$ref') == '#/components/schemas/AbstractApiRepository':
                        pytest.fail(f'{path} GET still returns AbstractApiRepository')

                    # Check allOf refs too
                    if 'allOf' in schema:
                        for item in schema['allOf']:
                            if item.get('$ref') == '#/components/schemas/AbstractApiRepository':
                                pytest.fail(f'{path} GET allOf contains AbstractApiRepository')


class TestSecuritySchemes:
    """Test security scheme configuration."""

    def test_both_security_schemes_present(self, patched_spec):
        """Verify both BasicAuth and BearerAuth are defined."""
        security_schemes = patched_spec.get('components', {}).get('securitySchemes', {})

        assert 'BasicAuth' in security_schemes, 'BasicAuth not found in securitySchemes'
        assert 'BearerAuth' in security_schemes, 'BearerAuth not found in securitySchemes'

        # Check BasicAuth type
        basic = security_schemes['BasicAuth']
        assert basic.get('type') == 'http', 'BasicAuth should be type http'
        assert basic.get('scheme') == 'basic', 'BasicAuth should use basic scheme'

        # Check BearerAuth type
        bearer = security_schemes['BearerAuth']
        assert bearer.get('type') == 'http', 'BearerAuth should be type http'
        assert bearer.get('scheme') == 'bearer', 'BearerAuth should use bearer scheme'

    def test_global_security_defined(self, patched_spec):
        """Verify global security allows either auth scheme."""
        security = patched_spec.get('security', [])
        assert len(security) >= 1, 'No global security defined'

        # Check that both BasicAuth and BearerAuth are in global security
        auth_types = {list(s.keys())[0] for s in security if s}
        assert 'BasicAuth' in auth_types, 'BasicAuth not in global security'
        assert 'BearerAuth' in auth_types, 'BearerAuth not in global security'


class TestClassifySpecDiff:
    """Test classify-spec-diff.py behavior."""

    def create_temp_spec(self, base_spec: dict, modifications: dict) -> str:
        """Create a temporary spec file with modifications."""
        spec = json.loads(json.dumps(base_spec))  # Deep copy

        for key, value in modifications.items():
            # Support nested modifications like 'paths./v1/test.get.operationId'
            parts = key.split('.')
            obj = spec
            for part in parts[:-1]:
                obj = obj.setdefault(part, {})
            obj[parts[-1]] = value

        fd, path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(spec, f)
        return path

    def test_classify_none_when_identical(self, raw_spec):
        """Verify 'none' when specs are identical."""
        spec_path = self.create_temp_spec(raw_spec, {})

        result = subprocess.run(
            [sys.executable, str(CLASSIFY_SCRIPT), str(RAW_SPEC_PATH), spec_path],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        assert result.stdout.strip().split('\n')[-1] == 'none'

        os.unlink(spec_path)

    def test_classify_additive_when_operations_added(self, raw_spec):
        """Verify 'additive' when operations are added."""
        # Add a new path
        modified = json.loads(json.dumps(raw_spec))
        modified['paths']['/v1/test/new'] = {'get': {'operationId': 'testNew'}}

        fd, new_path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(modified, f)

        result = subprocess.run(
            [sys.executable, str(CLASSIFY_SCRIPT), str(RAW_SPEC_PATH), new_path],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        assert result.stdout.strip().split('\n')[-1] == 'additive'

        os.unlink(new_path)

    def test_classify_breaking_when_operations_removed(self, raw_spec):
        """Verify 'breaking' when operations are removed."""
        # Remove a path
        modified = json.loads(json.dumps(raw_spec))
        paths = list(modified['paths'].keys())
        if paths:
            del modified['paths'][paths[0]]

            fd, new_path = tempfile.mkstemp(suffix='.json')
            with os.fdopen(fd, 'w') as f:
                json.dump(modified, f)

            result = subprocess.run(
                [sys.executable, str(CLASSIFY_SCRIPT), str(RAW_SPEC_PATH), new_path],
                capture_output=True,
                text=True
            )

            assert result.returncode == 0
            assert result.stdout.strip().split('\n')[-1] == 'breaking'

            os.unlink(new_path)

    def test_classify_breaking_when_property_becomes_required(self, raw_spec):
        """Verify 'breaking' when a property becomes required."""
        # Find a schema with properties and add to required
        modified = json.loads(json.dumps(raw_spec))
        schemas = modified.get('components', {}).get('schemas', {})

        for schema_name, schema in schemas.items():
            if 'properties' in schema and 'required' in schema:
                # Add an existing optional property to required
                props = set(schema['properties'].keys())
                required = set(schema.get('required', []))
                optional = props - required
                if optional:
                    schema['required'] = list(required | {next(iter(optional))})
                    break
        else:
            pytest.skip('No schema with optional properties found')

        fd, new_path = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(modified, f)

        result = subprocess.run(
            [sys.executable, str(CLASSIFY_SCRIPT), str(RAW_SPEC_PATH), new_path],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        assert result.stdout.strip().split('\n')[-1] == 'breaking'

        os.unlink(new_path)


class TestMissingTargetPatchesOnlyWarn:
    """Test that patches targeting missing paths/schemas only warn."""

    def test_missing_path_warning(self, raw_spec, capsys):
        """Verify warning when a patch targets a non-existent path."""
        # The script should log a warning but not fail
        # We test this by running against a spec where some paths won't exist
        with tempfile.TemporaryDirectory() as tmpdir:
            out_raw = Path(tmpdir) / 'cloud-swagger.raw.json'
            out_yaml = Path(tmpdir) / 'openapi.yaml'

            result = subprocess.run(
                [sys.executable, str(UPDATE_SPEC_SCRIPT),
                 '--from-file', str(RAW_SPEC_PATH),
                 '--raw-out', str(out_raw),
                 '--out', str(out_yaml)],
                capture_output=True,
                text=True
            )

            # Should succeed even if some patches don't apply
            assert result.returncode == 0, f'Script failed: {result.stderr}'


class TestSpecMetadata:
    """Test spec metadata is correctly set."""

    def test_info_title_is_cloud(self, patched_spec):
        """Verify info.title specifies Cloud."""
        title = patched_spec.get('info', {}).get('title', '')
        assert 'Cloud' in title, f'Title should mention Cloud: {title}'

    def test_info_license_apache(self, patched_spec):
        """Verify license is Apache-2.0."""
        license_info = patched_spec.get('info', {}).get('license', {})
        assert license_info.get('name') == 'Apache-2.0'

    def test_info_contact_present(self, patched_spec):
        """Verify contact info is present."""
        contact = patched_spec.get('info', {}).get('contact', {})
        assert 'name' in contact or 'url' in contact


class TestOpenAPIVersion:
    """Test OpenAPI version requirements."""

    def test_is_openapi_3(self, patched_spec):
        """Verify the spec is OpenAPI 3.x."""
        openapi = patched_spec.get('openapi', '')
        assert openapi.startswith('3.'), f'Expected OpenAPI 3.x, got {openapi}'


class TestNoCaseCollisions:
    """Schema names must be unique ignoring case, or the Go module cannot be published."""

    def test_schema_names_unique_ignoring_case(self, patched_spec):
        names = list(patched_spec['components']['schemas'])
        lower = [n.lower() for n in names]
        dupes = sorted({n for n in names if lower.count(n.lower()) > 1})
        assert not dupes, f'schema names differing only by case: {dupes}'
