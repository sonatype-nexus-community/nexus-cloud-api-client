#!/bin/sh
# bump-version.sh - set the next date-based VERSION
#
# Usage: bump-version.sh
#
# Scheme (same as the Sonatype Guide API clients): MAJOR.YYYYMM.PATCH
#   MAJOR  always 1
#   YYYYMM the current UTC year and month
#   PATCH  starts at 0 each month and increases for every further release in that month
#
# For example the first release in December 2026 is 1.202612.0, the next one 1.202612.1,
# and the first one in January 2027 is 1.202701.0.
#
# Environment:
#   VERSION_DATE  override the YYYYMM component (used for testing)
#
# Rewrites VERSION and prints the new version to stdout.
# Does NOT perform any git operations.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VERSION_FILE="$(dirname "$SCRIPT_DIR")/VERSION"

if [ $# -ne 0 ]; then
    echo "Usage: $0" >&2
    exit 1
fi

if [ ! -f "$VERSION_FILE" ]; then
    echo "Error: VERSION file not found at $VERSION_FILE" >&2
    exit 1
fi

CURRENT_VERSION=$(tr -d '[:space:]' < "$VERSION_FILE")

# Validate format: 1.YYYYMM.PATCH
if ! echo "$CURRENT_VERSION" | grep -qE '^1\.[0-9]{6}\.[0-9]+$'; then
    echo "Error: VERSION must be 1.YYYYMM.PATCH, found: $CURRENT_VERSION" >&2
    exit 1
fi

NOW_YM="${VERSION_DATE:-$(date -u +%Y%m)}"

if ! echo "$NOW_YM" | grep -qE '^[0-9]{6}$'; then
    echo "Error: VERSION_DATE must be YYYYMM, found: $NOW_YM" >&2
    exit 1
fi

CURRENT_YM=$(echo "$CURRENT_VERSION" | cut -d. -f2)
CURRENT_PATCH=$(echo "$CURRENT_VERSION" | cut -d. -f3)

if [ "$NOW_YM" -lt "$CURRENT_YM" ]; then
    echo "Error: current month $NOW_YM is earlier than VERSION's $CURRENT_YM" >&2
    exit 1
elif [ "$NOW_YM" = "$CURRENT_YM" ]; then
    NEW_VERSION="1.${NOW_YM}.$((CURRENT_PATCH + 1))"
else
    NEW_VERSION="1.${NOW_YM}.0"
fi

echo "$NEW_VERSION" > "$VERSION_FILE"

echo "$NEW_VERSION"
