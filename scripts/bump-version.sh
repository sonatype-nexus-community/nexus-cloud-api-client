#!/bin/sh
# bump-version.sh - bump the VERSION file
#
# Usage: bump-version.sh <minor|patch>
#
# Rewrites VERSION with the bumped version number.
# Validates that VERSION exists and has the correct format (X.Y.Z).
# Prints the new version to stdout.
# Does NOT perform any git operations.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VERSION_FILE="$(dirname "$SCRIPT_DIR")/VERSION"

usage() {
    echo "Usage: $0 <minor|patch>" >&2
    exit 1
}

if [ $# -ne 1 ]; then
    usage
fi

BUMP_TYPE="$1"

if [ "$BUMP_TYPE" != "minor" ] && [ "$BUMP_TYPE" != "patch" ]; then
    echo "Error: bump type must be 'minor' or 'patch'" >&2
    usage
fi

if [ ! -f "$VERSION_FILE" ]; then
    echo "Error: VERSION file not found at $VERSION_FILE" >&2
    exit 1
fi

CURRENT_VERSION=$(cat "$VERSION_FILE" | tr -d '[:space:]')

# Validate format: X.Y.Z where X, Y, Z are non-negative integers
if ! echo "$CURRENT_VERSION" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+$'; then
    echo "Error: VERSION file must contain a semver version (X.Y.Z), found: $CURRENT_VERSION" >&2
    exit 1
fi

MAJOR=$(echo "$CURRENT_VERSION" | cut -d. -f1)
MINOR=$(echo "$CURRENT_VERSION" | cut -d. -f2)
PATCH=$(echo "$CURRENT_VERSION" | cut -d. -f3)

if [ "$BUMP_TYPE" = "minor" ]; then
    MINOR=$((MINOR + 1))
    PATCH=0
else
    PATCH=$((PATCH + 1))
fi

NEW_VERSION="${MAJOR}.${MINOR}.${PATCH}"

echo "$NEW_VERSION" > "$VERSION_FILE"

echo "$NEW_VERSION"
