#!/usr/bin/env bash
# One-time setup: point git at this repo's tracked commit lock (docs/engine-laws.md).
set -e
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
echo "commit lock installed: every commit now re-runs scripts/study_gates.py"
