"""Compatibility entry point for the current team demo in src/demo.py."""
from pathlib import Path
import runpy
import sys

if "--curated" not in sys.argv:
    sys.argv += ["--curated", "hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated"]
runpy.run_path(str(Path(__file__).resolve().parent / "src/demo.py"), run_name="__main__")
