"""Restore the live Azure Dragon V10 assets in dependency order (V9 retired 2026-10-07)."""
from pathlib import Path as _BranchPath
import sys as _branch_sys
_branch_project = _BranchPath(__file__).resolve().parents[2]
_branch_sys.path.insert(0, str(_branch_project / 'Tools/Build'))
from ue_python_queue import require_ue_ticket as _require_ue_ticket
_require_ue_ticket(__file__)
import runpy as _branch_runpy
_branch_runpy.run_path(str(_branch_project / 'SourceAssets/ProductionMasters_20261228/Branches69/BRN-DRAGON-R01/publish_gate.py'))['authorize'](_branch_project, _BranchPath(__file__))
import runpy
from pathlib import Path
root=Path(__file__).resolve().parent
for script in ('install_ue.py',                  # shared Fab normal atlas
               'ClawV10/install_textures_ue.py',  # claw vein / smoke reference textures
               'HudV10/install_hud_ue.py',        # screen-space energy HUD
               'ClawV10/install_fab_ue.py'):      # Fab claw mesh, rig, gesture and all claw materials
    runpy.run_path(str(root/script),run_name='__main__')
