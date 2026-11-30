#!/usr/bin/env bash
# Preprocess every session folder in data/raw, N sessions at a time.
# Usage: bash scripts/run_all_preprocessing.sh [parallel_sessions=4] [threads_per_session=4]
# Set PRAWN_VARIANT=<name> to run a robustness variant (see prawn_repro/config.py VARIANTS).
set -u
cd "$(dirname "$0")/.."
PAR=${1:-4}
export PRAWN_N_JOBS=${2:-4}
export OMP_NUM_THREADS=$PRAWN_N_JOBS MKL_NUM_THREADS=$PRAWN_N_JOBS OPENBLAS_NUM_THREADS=$PRAWN_N_JOBS
V=${PRAWN_VARIANT:-main}; SUF=""; [ "$V" != "main" ] && SUF="_$V"
LOGS="results/logs$SUF"
mkdir -p "$LOGS"
ls data/raw | grep '^sub-' | sort > "$LOGS/sessions.txt"
echo "variant=$V: $(wc -l < "$LOGS/sessions.txt") sessions, $PAR in parallel, $PRAWN_N_JOBS threads each"
start=$(date +%s)
xargs -P "$PAR" -n 1 bash scripts/_preprocess_one.sh < "$LOGS/sessions.txt"
echo "all done in $(( $(date +%s) - start ))s"
grep -L "timings (s)" "$LOGS"/sub-*.log | sed 's#.*/##; s#.log##' > "$LOGS/failed.txt" || true
echo "failed: $(wc -l < "$LOGS/failed.txt")"; cat "$LOGS/failed.txt"
