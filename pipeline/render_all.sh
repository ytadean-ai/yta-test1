#!/usr/bin/env bash
# Validiert und rendert alle Episoden, die noch kein Video in output/ haben.
set -euo pipefail
cd "$(dirname "$0")"
for ep in episodes/[0-9]*.json; do
  name=$(basename "$ep" .json)
  [ -f "output/$name.mp4" ] && continue
  python3 validate.py "$ep" && python3 make_short.py "$ep"
done
