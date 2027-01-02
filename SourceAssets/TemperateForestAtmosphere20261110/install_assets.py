import runpy
import json
import sys
from pathlib import Path
_project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_project_root / 'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
receipt=Path('D:/FPS3D/FPSGAME/SourceAssets/TemperateForestAtmosphere20261110/Receipts/FPSGAMEEditor-build.json')
if not receipt.exists() or json.loads(receipt.read_text(encoding='utf-8-sig')).get('exit_code')!=0:
    raise RuntimeError('Complete the atmosphere native build before saving assets')
runpy.run_path('D:/FPS3D/FPSGAME/Tools/WorldGeneration/build_temperate_forest_atmosphere.py',run_name='__main__')
