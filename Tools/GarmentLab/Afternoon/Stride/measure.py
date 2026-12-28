from pathlib import Path
import runpy
kit=Path(__file__).resolve().parents[1]
runpy.run_path(str(kit/'Tide/measure.py'),init_globals={'prior_edition':'R9'})
