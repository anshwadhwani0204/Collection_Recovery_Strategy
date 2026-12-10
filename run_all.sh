#!/bin/bash
# Runs the whole project, start to finish (about 1 minute).
set -e
cd "$(dirname "$0")/src"
for step in 01_prepare 02_diagnose 03_prioritize 04_offer_and_test 05_build_excel 06_build_deck; do
  echo "=== $step ==="
  python3 -B "$step.py"
done
echo
echo "Done. Open deliverables/ for the deck and Excel, or run: streamlit run dashboard/app.py"
