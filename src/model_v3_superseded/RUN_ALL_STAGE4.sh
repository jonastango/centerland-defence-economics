#!/bin/sh
# Regenerate every Stage 4 output from stage4/inputs (about 3 minutes). Run: sh stage4/RUN_ALL_STAGE4.sh
set -e; D=$(dirname "$0")
for s in run_stage4 run_stage4_constrained optimise_stage4 feasibility_checks make_charts; do echo "== $s"; python3 -I "$D/$s.py" > /dev/null; done
echo "== legacy_reconciliation"; python3 -I "$D/legacy_reconciliation/reconcile_exposure.py" > /dev/null
echo "Stage 4 outputs complete"
