import sys
from pathlib import Path
_project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_project_root / 'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import runpy
runpy.run_path(str(Path(__file__).with_name('author_assets.py')),init_globals={'ONLY_GROUND_TEXTURES': True})
