#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$ROOT/.venv/bin/python" ]; then
  exec "$ROOT/.venv/bin/python" -m movies_workshop "$@"
fi

PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
if command -v python3 >/dev/null 2>&1; then
  exec python3 -m movies_workshop "$@"
fi
if command -v python >/dev/null 2>&1; then
  exec python -m movies_workshop "$@"
fi

printf '%s\n' "Python 3.10+ was not found. Run ./scripts/install.sh first." >&2
exit 1
