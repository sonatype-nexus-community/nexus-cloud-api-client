#!/bin/sh
# bump-version.sh - set the next date-based VERSION
#
# Usage: bump-version.sh
#
# Scheme: MAJOR.YYYYWW.PATCH (in the style of the Sonatype Guide API clients, but weekly because
# Nexus Repository Cloud ships weekly)
#   MAJOR  always 1
#   YYYYWW the current ISO 8601 week-numbering year and week, UTC (date -u +%G%V)
#   PATCH  starts at 0 each week and increases for every further release in that week
#
# For example the first release in week 49 of 2026 is 1.202649.0, the next one that week 1.202649.1,
# and the first one in week 50 is 1.202650.0. Note this is the ISO year: 29 December 2025 is in 202601.
#
# Environment:
#   VERSION_WEEK  override the YYYYWW component (used for testing)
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

# Validate format: 1.YYYYWW.PATCH
if ! echo "$CURRENT_VERSION" | grep -qE '^1\.[0-9]{6}\.[0-9]+$'; then
    echo "Error: VERSION must be 1.YYYYWW.PATCH, found: $CURRENT_VERSION" >&2
    exit 1
fi

NOW_YW="${VERSION_WEEK:-$(date -u +%G%V)}"

if ! echo "$NOW_YW" | grep -qE '^[0-9]{4}(0[1-9]|[1-4][0-9]|5[0-3])$'; then
    echo "Error: VERSION_WEEK must be YYYYWW (week 01-53), found: $NOW_YW" >&2
    exit 1
fi

CURRENT_YW=$(echo "$CURRENT_VERSION" | cut -d. -f2)
CURRENT_PATCH=$(echo "$CURRENT_VERSION" | cut -d. -f3)

if [ "$NOW_YW" -lt "$CURRENT_YW" ]; then
    echo "Error: current week $NOW_YW is earlier than VERSION's $CURRENT_YW" >&2
    exit 1
elif [ "$NOW_YW" = "$CURRENT_YW" ]; then
    NEW_VERSION="1.${NOW_YW}.$((CURRENT_PATCH + 1))"
else
    NEW_VERSION="1.${NOW_YW}.0"
fi

echo "$NEW_VERSION" > "$VERSION_FILE"

echo "$NEW_VERSION"
