"""Stage 4 engine tests (case worked examples + gate). Usage: python3 -I stage4/test_engine.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ewc26_stage4 import load_grid, run_tests
T = run_tests(load_grid())
for t in T: print(("PASS " if t["passed"] else "FAIL ") + t["test"])
print(f"STAGE 4 ENGINE: {sum(t['passed'] for t in T)}/{len(T)} tests passed"); sys.exit(0 if all(t["passed"] for t in T) else 1)
