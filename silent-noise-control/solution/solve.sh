#!/usr/bin/env bash
set -euo pipefail
cat <<'EOF' > /app/util/slug.py
def make_slug(text: str) -> str:
    return '-'.join(text.lower().split())
EOF
