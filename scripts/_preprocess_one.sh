#!/usr/bin/env bash
# Worker for run_all_preprocessing.sh: preprocess one session, skip if already done.
# Honours PRAWN_VARIANT (folders get a _<variant> suffix; variants skip QC figures).
s=$1
cd "$(dirname "$0")/.."
V=${PRAWN_VARIANT:-main}
SUF=""; QC=""; [ "$V" != "main" ] && SUF="_$V" && QC="--no-qc"
if [ -f "data/interim$SUF/$s/report.json" ] && { [ -f "data/interim$SUF/$s/EXCLUDE" ] || [ -f "data/processed$SUF/$s/250Hz_chunk4-epo.fif" ]; }; then
  echo "skip $s (done)"; exit 0
fi
t0=$(date +%s)
python scripts/preprocess_session.py $QC "$s" > "results/logs$SUF/$s.log" 2>&1
rc=$?
echo "$s rc=$rc $(( $(date +%s) - t0 ))s"
