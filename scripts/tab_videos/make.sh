#!/usr/bin/env bash
# make.sh — build the per-tab instruction videos. See README.md.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export NODE_PATH="${NODE_PATH:-$HOME/tools/ae-rec/node_modules}"
case "${1:-all}" in
  tts) node tts.mjs "${@:2}" ;;
  rec) node rec.mjs "${@:2}" ;;
  cut) node cut.mjs "${@:2}" ;;
  all) node tts.mjs && node rec.mjs && node cut.mjs ;;
  *) echo "usage: make.sh [tts|rec|cut|all] [tabId ...]" >&2; exit 2 ;;
esac
