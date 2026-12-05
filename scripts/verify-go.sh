#!/bin/sh
# verify-go.sh - verify the generated Go code
#
# Usage: verify-go.sh
#
# Environment variables:
#   OUT_DIR - Output directory for generated code (default: ./out/go)
#
# Runs:
#   - go build ./...
#   - go get github.com/stretchr/testify/assert (if test/ exists)
#   - go vet ./...
#   - go test ./test/ (if present)
#   - Any Go checks under ./verify/ if that directory exists
#
# Exit code is non-zero if any check fails.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

OUT_DIR="${OUT_DIR:-./out/go}"

# Resolve OUT_DIR to absolute path
if [ ! -d "$OUT_DIR" ]; then
    echo "Error: Output directory not found: $OUT_DIR" >&2
    echo "Run generate.sh first." >&2
    exit 1
fi
OUT_DIR_ABS="$(cd "$OUT_DIR" && pwd)"

cd "$OUT_DIR_ABS"

echo "=== file names unique ignoring case (required for the Go module zip) ==="
DUPES=$(find . -type f | tr '[:upper:]' '[:lower:]' | sort | uniq -d)
if [ -n "$DUPES" ]; then
    echo "Error: generated files whose names differ only by case:" >&2
    echo "$DUPES" >&2
    exit 1
fi

echo "=== go build ./... ==="
go build ./...

# Install test dependencies early (needed for vet on test files)
if [ -d "test" ]; then
    echo ""
    echo "=== Installing test dependencies ==="
    go get github.com/stretchr/testify/assert
fi

echo ""
echo "=== go vet ./... ==="
go vet ./...

# Run generated tests if present
if [ -d "test" ]; then
    echo ""
    echo "=== go test ./test/ ==="
    go test -v ./test/
fi

# Run repo-level Go checks under ./verify/ if present
VERIFY_DIR="$REPO_ROOT/verify"
if [ -d "$VERIFY_DIR" ]; then
    echo ""
    echo "=== Running repo-level checks under ./verify/ ==="

    # Create a temporary go.work to include verify modules
    TEMP_DIR=$(mktemp -d)
    trap 'rm -rf "$TEMP_DIR"' EXIT

    # Create go.work that includes both out/go and verify modules
    cat > "$TEMP_DIR/go.work" <<EOF
go 1.23

use (
    $OUT_DIR_ABS
EOF

    # Find all go.mod files under verify/
    find "$VERIFY_DIR" -name "go.mod" -exec dirname {} \; | while read -r mod_dir; do
        echo "    $mod_dir" >> "$TEMP_DIR/go.work"
    done

    echo ")" >> "$TEMP_DIR/go.work"

    # For each verify module, run build and test
    find "$VERIFY_DIR" -name "go.mod" -exec dirname {} \; | while read -r mod_dir; do
        cd "$mod_dir"
        GOWORK="$TEMP_DIR/go.work" go build ./...
        GOWORK="$TEMP_DIR/go.work" go test ./...
    done
fi

echo ""
echo "=== All checks passed ==="
