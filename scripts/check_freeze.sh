#!/usr/bin/env bash
set -euo pipefail

if [ "${AUDIT_CLAIM:-0}" != "1" ]; then
  echo "AUDIT_CLAIM!=1; skipping freeze check."
  exit 0
fi

if ! git rev-parse -q --verify audit-freeze >/dev/null; then
  echo "audit-freeze tag not found; skipping."
  exit 0
fi

CHANGED=$(git diff --name-only audit-freeze..HEAD -- \
  src/evacfactory/families/evac/ \
  src/evacfactory/verify/oracle2/ \
  src/evacfactory/verify/gates/ \
  src/evacfactory/core/schemas.py)

if [ -n "$CHANGED" ]; then
  echo "ERROR: Frozen files modified after audit-freeze:"
  echo "$CHANGED"
  exit 1
fi
echo "Freeze check passed."
