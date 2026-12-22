#!/usr/bin/env bash
# Recompute the paper's tables, statistics and figures from the archived records (data.tar.xz) into results/.
set -euo pipefail
cd "$(dirname "$0")"
[ -d data ] || tar -xJf data.tar.xz
python3 analysis/per_trial.py
python3 analysis/failure_stats.py > /dev/null
(cd analysis/figures && python3 t2-budget-ets.py > /dev/null && python3 s4-main-ets.py && python3 s4-ablation-curve-ets.py)
python3 analysis/check.py
