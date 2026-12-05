#!/bin/sh
# generate.sh - generate API client code using openapi-generator
#
# Usage: generate.sh [--clean]
#
# Environment variables:
#   SPEC_PATH  - Path to the OpenAPI spec file (default: ./spec/openapi.yaml)
#   OUT_DIR    - Output directory for generated code (default: ./out/go)
#   OPENAPI_GENERATOR_JAR - Path to openapi-generator-cli JAR (optional, for non-Docker fallback)
#
# Docker is preferred. If Docker is unavailable, falls back to using a local JAR:
#   1. $OPENAPI_GENERATOR_JAR if set
#   2. Download openapi-generator-cli-7.16.0.jar from Maven Central into ./.cache/
#      (verifies SHA-1 from Maven Central before use)
#
# Requires: docker OR java

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

# Defaults
SPEC_PATH="${SPEC_PATH:-./spec/openapi.yaml}"
OUT_DIR="${OUT_DIR:-./out/go}"
CLEAN=""

# Parse arguments
while [ $# -gt 0 ]; do
    case "$1" in
        --clean)
            CLEAN="1"
            shift
            ;;
        *)
            echo "Usage: $0 [--clean]" >&2
            exit 1
            ;;
    esac
done

cd "$REPO_ROOT"

# Resolve SPEC_PATH to absolute path
if [ ! -f "$SPEC_PATH" ]; then
    echo "Error: Spec file not found at $SPEC_PATH" >&2
    exit 1
fi
SPEC_PATH_ABS="$(cd "$(dirname "$SPEC_PATH")" && pwd)/$(basename "$SPEC_PATH")"

# Create output directory if needed
mkdir -p "$OUT_DIR"
OUT_DIR_ABS="$(cd "$(dirname "$OUT_DIR")" && pwd)/$(basename "$OUT_DIR")"

GENERATOR_VERSION="v7.16.0"
JAR_VERSION="7.16.0"
JAR_URL="https://repo1.maven.org/maven2/org/openapitools/openapi-generator-cli/${JAR_VERSION}/openapi-generator-cli-${JAR_VERSION}.jar"
JAR_SHA1_URL="https://repo1.maven.org/maven2/org/openapitools/openapi-generator-cli/${JAR_VERSION}/openapi-generator-cli-${JAR_VERSION}.jar.sha1"
CACHE_DIR="$REPO_ROOT/.cache"
JAR_PATH="$CACHE_DIR/openapi-generator-cli-${JAR_VERSION}.jar"

# Try Docker first
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    echo "Using Docker (openapitools/openapi-generator-cli:${GENERATOR_VERSION})..."

    # Create a temporary go.yaml that points to the mounted spec
    mkdir -p "$CACHE_DIR"

    # For Docker, mount the spec directory and repo root
    SPEC_MOUNT_DIR="$(dirname "$SPEC_PATH_ABS")"
    SPEC_MOUNT_NAME="$(basename "$SPEC_PATH_ABS")"

    # Create a modified go.yaml for Docker
    cat > "$CACHE_DIR/go.docker.yaml" <<EOF
inputSpec: /spec/${SPEC_MOUNT_NAME}
gitUserId: sonatype-nexus-community
gitRepoId: nexus-cloud-api-client-go
outputDir: /local/out/go
generatorName: go
globalProperties:
  skipFormModel: false
additionalProperties:
  goImportAlias: sonatypecloud
  isGoSubmodule: false
  packageName: nexuscloud
  disallowAdditionalPropertiesIfNotPresent: false
EOF

    docker run --rm \
        -v "$REPO_ROOT:/local" \
        -v "$SPEC_MOUNT_DIR:/spec:ro" \
        openapitools/openapi-generator-cli:${GENERATOR_VERSION} \
        generate \
        -c /local/.cache/go.docker.yaml \
        ${CLEAN:+--clean}

    rm -f "$CACHE_DIR/go.docker.yaml"
    echo "Generation complete. Output in $OUT_DIR"
    exit 0
fi

echo "Docker not available, falling back to local JAR..."

# Check for java
if ! command -v java >/dev/null 2>&1; then
    echo "Error: Neither Docker nor Java is available." >&2
    echo "Please install Docker, or install Java and set OPENAPI_GENERATOR_JAR or let this script download the JAR." >&2
    exit 1
fi

# Determine JAR path
if [ -n "$OPENAPI_GENERATOR_JAR" ]; then
    if [ ! -f "$OPENAPI_GENERATOR_JAR" ]; then
        echo "Error: OPENAPI_GENERATOR_JAR set but file not found: $OPENAPI_GENERATOR_JAR" >&2
        exit 1
    fi
    JAR_PATH="$OPENAPI_GENERATOR_JAR"
elif [ ! -f "$JAR_PATH" ]; then
    echo "Downloading openapi-generator-cli-${JAR_VERSION}.jar from Maven Central..."
    mkdir -p "$CACHE_DIR"

    # Download JAR
    curl -fSL -o "$JAR_PATH" "$JAR_URL"

    # Download expected SHA-1
    EXPECTED_SHA1=$(curl -fSL "$JAR_SHA1_URL" | tr -d '[:space:]')

    # Compute actual SHA-1
    if command -v sha1sum >/dev/null 2>&1; then
        ACTUAL_SHA1=$(sha1sum "$JAR_PATH" | cut -d' ' -f1)
    elif command -v shasum >/dev/null 2>&1; then
        ACTUAL_SHA1=$(shasum -a 1 "$JAR_PATH" | cut -d' ' -f1)
    else
        echo "Error: Neither sha1sum nor shasum available for verification" >&2
        exit 1
    fi

    if [ "$ACTUAL_SHA1" != "$EXPECTED_SHA1" ]; then
        echo "Error: SHA-1 mismatch for downloaded JAR" >&2
        echo "Expected: $EXPECTED_SHA1" >&2
        echo "Actual:   $ACTUAL_SHA1" >&2
        rm -f "$JAR_PATH"
        exit 1
    fi

    echo "Verified SHA-1: $ACTUAL_SHA1"
fi

echo "Using JAR: $JAR_PATH"

# Create a temporary config for local generation
mkdir -p "$CACHE_DIR"
cat > "$CACHE_DIR/go.local.yaml" <<EOF
inputSpec: ${SPEC_PATH_ABS}
gitUserId: sonatype-nexus-community
gitRepoId: nexus-cloud-api-client-go
outputDir: ${OUT_DIR_ABS}
generatorName: go
globalProperties:
  skipFormModel: false
additionalProperties:
  goImportAlias: sonatypecloud
  isGoSubmodule: false
  packageName: nexuscloud
  disallowAdditionalPropertiesIfNotPresent: false
EOF

# Run the generator
java -jar "$JAR_PATH" generate \
    -c "$CACHE_DIR/go.local.yaml" \
    ${CLEAN:+--clean}

rm -f "$CACHE_DIR/go.local.yaml"
echo "Generation complete. Output in $OUT_DIR"
