"""Package-relative paths for the Stage 3 pipeline. Override the package root with env var EWC26_PKG."""
import os
from pathlib import Path
PKG = Path(os.environ.get("EWC26_PKG", Path(__file__).resolve().parents[2]))
WORK = str(PKG / "stage3" / "pipeline_work") + "/"          # intermediates (regenerated)
RAW = WORK + "raw/"                                           # native map rasters: pdfimages -f 15 -l 15 / -f 18 -l 18 on the case PDF
PKIN = str(PKG / "stage3" / "inputs") + "/"                   # supplied Stage 2/3 input files (unchanged copies)
V2 = WORK + "v2_final/"                                       # v2 atlas outputs (input to v3)
PASS1 = WORK + "pass1_output/"                                # first-pass outputs
O = str(PKG / "stage3") + "/"                                 # final Stage 3 v3 outputs
MODEL = str(PKG / "stage4" / "inputs" / "ewc26_model.py")
MODEL_SHA256 = "3da064f8647f2f899a3c63b02ae12a1ef6291f3a4969ecbd1c134f94dbe99168"
for _d in (WORK, V2, V2 + "stage4_handover/", PASS1, O + "review_package/"):
    os.makedirs(_d, exist_ok=True)
