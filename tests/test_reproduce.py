"""pytest entry point: the full analysis must reproduce from Atlas v5 with every check passing."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run


def test_full_reproduction_quick(tmp_path):
    assert run.main(quick=True, out=tmp_path), "one or more reproduction checks failed"
