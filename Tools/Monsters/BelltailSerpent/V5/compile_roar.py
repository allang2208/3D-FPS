"""Build the D3D12 rendering resources for the complete, saved roar set."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
base='/Game/Monsters/BelltailSerpent/Shriek/'
assets=[u.load_asset(base+key) for key in ('V5/M_BT5_RoarCrest','V5/M_BT5_Throat','RoarR1/M_BT_RoarImpact')]
if None in assets:raise RuntimeError('Missing roar source material')
# ForceRecompileForRendering and join the shader compiler. The saved
# material graphs remain unmodified, only shader derived data is produced.
if not u.PoisonMaggotMonster.compile_material_assets(assets):
    raise RuntimeError('Could not finish the rendering build')
