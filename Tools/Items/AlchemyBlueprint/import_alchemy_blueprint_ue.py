"""Single-dye recovery through the ticketed Woven importer."""
import runpy
import sys
from pathlib import Path
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
runpy.run_path(str(project/'Tools/Items/ScrollBands/Woven/import_ue.py'),
               init_globals={'WOVEN_BRANCH':'green'})
