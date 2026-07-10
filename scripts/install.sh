#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

run_admin() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    printf '%s\n' "Administrator access is required, but sudo was not found." >&2
    exit 1
  fi
}

install_python() {
  printf '%s\n' "Python 3.10+ was not found; installing it with the system package manager..."
  if command -v apt-get >/dev/null 2>&1; then
    run_admin apt-get update
    run_admin apt-get install -y python3 python3-venv
  elif command -v dnf >/dev/null 2>&1; then
    run_admin dnf install -y python3
  elif command -v pacman >/dev/null 2>&1; then
    run_admin pacman -S --needed --noconfirm python
  elif command -v zypper >/dev/null 2>&1; then
    run_admin zypper --non-interactive install python3
  elif command -v apk >/dev/null 2>&1; then
    run_admin apk add python3 py3-pip
  elif command -v brew >/dev/null 2>&1; then
    brew install python
  else
    printf '%s\n' "No supported package manager was found. Install Python 3.10+ and retry." >&2
    exit 1
  fi
}

if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  install_python
  if command -v python3 >/dev/null 2>&1; then PYTHON=python3; else PYTHON=python; fi
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  install_python
  if command -v python3 >/dev/null 2>&1; then PYTHON=python3; else PYTHON=python; fi
  "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
    printf '%s\n' "The package manager did not provide Python 3.10 or newer." >&2
    exit 1
  }
fi

"$PYTHON" -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install --upgrade pip
"$ROOT/.venv/bin/python" -m pip install "$ROOT"
"$ROOT/.venv/bin/python" -m movies_workshop doctor --install

printf '\n%s\n' "MoviesWorkshop is ready. Start it with: $ROOT/movies-workshop.sh"
