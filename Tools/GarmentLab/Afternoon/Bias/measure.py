from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1]/'Tide/measure.py'),init_globals={'prior_edition':'R10'})
