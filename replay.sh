#!/usr/bin/env bash
# Rerun the pipeline on the archived LLM replies and check every round against the archive.
#   ./replay.sh                                   all trials
#   ./replay.sh main/run3 sdram_controller sir    one trial
set -euo pipefail
cd "$(dirname "$0")"
[ -f harness/env.local.sh ] || { echo "copy harness/env.example.sh to harness/env.local.sh and set the tool paths" >&2; exit 1; }
git submodule update --init
[ -d data ] || tar -xJf data.tar.xz
[ -f build/toolchain.json ] || harness/build-toolchain.sh
[ -d build/pss-gen/classes ] || nix develop path:src -c harness/build-pssgen.sh
if [ $# -eq 3 ]; then python3 replay/replay.py "$@"; else python3 replay/replay_all.py "$@"; fi
