#!/bin/sh
# Full Stage 3 pipeline (v2 pass + v3 corrections). Run from anywhere: sh scripts/stage3/RUN_ALL_STAGE3.sh
# Inputs: stage3/inputs/ (supplied files) and stage3/pipeline_work/raw/ (native rasters extracted from the case PDF with
#   pdfimages -f 15 -l 15 -png CASE.pdf raw/p15 ; pdfimages -f 18 -l 18 -png CASE.pdf raw/p18  -> p15-002/003, p18-002/003)
set -e; D=$(dirname "$0")
for s in s1_calibrate_native s2_boundary s3_features s4_classify s5_build s6_logs_report s7_report s8_unmix s8_finalise s9_sheets s10_outputs s11_reports s12_contours s13_stage3_v3 s14_stage3_outputs s15_review_package; do
  echo "== $s"; python3 -I "$D/$s.py" > /dev/null
done
echo "Stage 3 pipeline complete"
