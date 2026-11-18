#!/usr/bin/env bash
# Worker for run_all_preprocessing.sh: preprocess one session, skip if already done.
s=$1
cd "$(dirname "$0")/.."
if [ -f "data/interim/$s/report.json" ] && { [ -f "data/interim/$s/EXCLUDE" ] || [ -f "data/processed/$s/250Hz_chunk4-epo.fif" ]; }; then
  echo "skip $s (done)"; exit 0
fi
t0=$(date +%s)
python scripts/preprocess_session.py "$s" > "results/logs/$s.log" 2>&1
rc=$?
echo "$s rc=$rc $(( $(date +%s) - t0 ))s"
