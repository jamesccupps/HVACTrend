#!/usr/bin/env bash
# Install HVACTrend on Linux or macOS: a private Python environment (.venv), the program,
# and your building's configuration (the setup wizard writes config/config.yaml).
#
#   ./install.sh            # install, then run the setup wizard
#   ./install.sh --ai       # also the optional AI-summary client
#   ./install.sh --no-wizard
#
# Nothing is installed system-wide and no root is needed. To keep it running after reboots,
# see docs/install.md ("Run as a service": systemd unit files are in deploy/systemd/).
#
# Run it again in place to upgrade, or after moving the folder: it updates the install for
# where the folder is now. An existing config/config.yaml is kept and the wizard skipped.
set -euo pipefail
cd "$(dirname "$0")"

AI=0
WIZARD=1
for arg in "$@"; do
  case "$arg" in
    --ai) AI=1 ;;
    --no-wizard) WIZARD=0 ;;
    *) echo "unknown option: $arg"; exit 2 ;;
  esac
done

PY=""
for cand in python3.13 python3.12 python3.11 python3 python; do
  if command -v "$cand" >/dev/null 2>&1 &&
     "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY="$cand"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.11 or newer was not found. Install it (e.g. 'sudo apt install python3.11"
  echo "python3.11-venv', or from python.org) and run this again."
  exit 1
fi
echo "HVACTrend installer - using $("$PY" -c 'import sys; print(sys.executable)')"

if [ -x .venv/bin/python ]; then
  if ! .venv/bin/python -S -c pass 2>/dev/null; then
    # copied from another computer, or made by a Python since removed: make a new one
    aside=".venv.old-$(date +%Y%m%d-%H%M%S)"
    mv .venv "$aside"
    echo "The private environment (.venv) does not start here; making a new one."
    echo "The old one is kept as $aside. Delete it once HVACTrend runs."
  else
    was=$(.venv/bin/python -S scripts/check_install.py --quiet) || true
    if [ -n "$was" ]; then
      echo "This folder was moved after HVACTrend was installed (it was installed in $was)."
      echo "Updating the install for this folder. Your settings and data stay as they are."
    fi
  fi
fi
if [ ! -x .venv/bin/python ]; then
  echo "Creating the private environment (.venv)..."
  "$PY" -m venv .venv
fi
echo "Installing HVACTrend and its dependencies (a minute or two)..."
.venv/bin/python -m pip install --quiet --upgrade pip
if [ "$AI" = 1 ]; then .venv/bin/python -m pip install --quiet -e ".[ai]"
else .venv/bin/python -m pip install --quiet -e .; fi
.venv/bin/python -S scripts/check_install.py
echo "Installed."

if [ -f config/config.yaml ]; then
  echo
  echo "Your settings are kept (config/config.yaml). To go through the setup questions again:"
  echo "  .venv/bin/python scripts/configure.py"
  exit 0
fi
if [ "$WIZARD" = 1 ]; then
  echo
  exec .venv/bin/python scripts/configure.py
fi
echo "Next: .venv/bin/python scripts/configure.py   (writes config/config.yaml)"
