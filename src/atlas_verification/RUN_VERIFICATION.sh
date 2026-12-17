#!/usr/bin/env bash
# Reproduces the independent atlas verification. Run from this scripts/ folder.
set -e
cd "$(dirname "$0")"; mkdir -p work; cd work
for f in ../*.py; do cp "$f" .; done
RAW=../../../pipeline_work/raw
cp $RAW/p15-002.png $RAW/p15-003.png $RAW/p18-002.png $RAW/p18-003.png .
python3 calib.py
python3 pixel_verify.py >/dev/null
python3 classify.py >/dev/null
python3 unmix.py
python3 land_proposal.py >/dev/null
python3 contour_depth.py >/dev/null
python3 inclusion_evidence.py
python3 build_deliverables.py >/dev/null
echo "Verification rebuilt: outputs written to the independent_verification/ folder."
