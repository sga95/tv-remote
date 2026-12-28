#!/bin/sh
# The remote for an LG TV, in one short line to type:  sh lg.sh
#   sh lg.sh stop   stops it and checks that nothing of it still runs on this computer
#   sh lg.sh off    the same, and deletes the TV's key, the secrets, the certificate and the paired phones
#   sh lg.sh desktop   Windows: two files on the Desktop, to start and to stop it by double-click
# It makes the virtual environment the first time and runs  setup.py --lg  in it. In a git clone it gets the latest version first.
# Needs Python 3 and nothing else. Guide: docs/lg-webos.md, section 4.
cd "$(dirname "$0")" || exit 1
[ ! -d .git ] || git pull --ff-only || echo "No update (no internet?): going on with the version that is here."
venv_python() { for p in .venv/Scripts/python.exe .venv/bin/python; do [ -x "$p" ] && echo "$p" && return; done; }
if [ -z "$(venv_python)" ]; then
  for p in python python3 py; do "$p" -m venv .venv 2>/dev/null && break; done
fi
py=$(venv_python)
[ -n "$py" ] || { echo "Python 3 not found: install it from python.org, then run this again."; exit 1; }
case "$1" in
  stop|off|desktop) exec "$py" -u setup.py "--lg-$1" ;;
esac
exec "$py" -u setup.py --lg
