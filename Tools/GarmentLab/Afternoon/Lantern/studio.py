import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).resolve().parents[1]/'Heads/studio.py'),init_globals={'lantern_batch':True})
