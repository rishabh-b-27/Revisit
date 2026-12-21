#!/bin/zsh
set -e
cd "$(dirname "$0")"
if curl -fsS http://127.0.0.1:8731/api/session 2>/dev/null | grep -q csrf; then
  open http://127.0.0.1:8731/
  exit
fi
envdir=../../work/venv
compatible_python() {
  "$1" -c 'import sys; sys.exit(sys.version_info < (3,13))' >/dev/null 2>&1
}
if ! compatible_python "$envdir/bin/python"; then
  found=""
  for candidate in python3.13 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 /opt/homebrew/bin/python3 python3; do
    if compatible_python "$candidate"; then found=$candidate; break; fi
  done
  if [[ -z "$found" ]]; then
    echo "Install Python 3.13 or newer from python.org, then launch Revisit again."
    exit 1
  fi
  # Keep the old environment intact. Reusing its bin/python can retain 3.9.
  if [[ -e "$envdir" || -L "$envdir" ]]; then
    if [[ -L "$envdir" || ! -f "$envdir/pyvenv.cfg" ]]; then
      echo "Cannot replace $envdir. It is not a dedicated Python environment."
      exit 1
    fi
    backup=$(mktemp -d "${envdir}.previous.XXXXXX")
    mv "$envdir" "$backup/venv"
    echo "Previous environment saved at $backup/venv"
  fi
  "$found" -m venv "$envdir"
  if ! compatible_python "$envdir/bin/python"; then
    echo "The new environment did not start with Python 3.13 or newer."
    exit 1
  fi
fi
if ! "$envdir/bin/python" - <<'PY'
from importlib.metadata import version,PackageNotFoundError
from pathlib import Path
for pin in Path("requirements.txt").read_text().splitlines():
    name,want=pin.split('==')
    try:
        if version(name)!=want: raise SystemExit(1)
    except PackageNotFoundError: raise SystemExit(1)
PY
then
  "$envdir/bin/python" -m pip install -r requirements.txt
fi
if [[ ! -x ./extract || Extract.swift -nt ./extract ]]; then
  if ! ( [[ "$(uname -m)" == arm64 ]] && xcode-select -p >/dev/null 2>&1 && swiftc -parse-as-library -target arm64-apple-macos26.0 Extract.swift -o extract ); then
    echo "On-device review unavailable. The rest of Revisit will still run."
  fi
fi
exec "$envdir/bin/python" server.py --open
