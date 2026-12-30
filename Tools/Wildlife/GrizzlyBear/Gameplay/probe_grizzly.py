"""Read-only game-world grizzly motion probe. Invoke through Invoke-UEPython."""
from pathlib import Path
import sys
project=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(project/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u
if not u.GrizzlyBearMonster.inspect_grizzly_attacks():
    raise RuntimeError('Grizzly combat probe failed. See GRIZZLY_PROBE rows in the queue log.')
