#!/usr/bin/env bash
# Preprocess every session folder in data/raw, N sessions at a time.
# Usage: bash scripts/run_all_preprocessing.sh [parallel_sessions=4] [threads_per_session=4]
set -u
cd "$(dirname "$0")/.."
PAR=${1:-4}
export PRAWN_N_JOBS=${2:-4}
export OMP_NUM_THREADS=$PRAWN_N_JOBS MKL_NUM_THREADS=$PRAWN_N_JOBS OPENBLAS_NUM_THREADS=$PRAWN_N_JOBS
mkdir -p results/logs
ls data/raw | grep '^sub-' | sort > results/logs/sessions.txt
echo "$(wc -l < results/logs/sessions.txt) sessions, $PAR in parallel, $PRAWN_N_JOBS threads each"
start=$(date +%s)
xargs -P "$PAR" -n 1 bash scripts/_preprocess_one.sh < results/logs/sessions.txt
echo "all done in $(( $(date +%s) - start ))s"
grep -L "timings (s)" results/logs/sub-*.log | sed 's#.*/##; s#.log##' > results/logs/failed.txt || true
echo "failed: $(wc -l < results/logs/failed.txt)"; cat results/logs/failed.txt
