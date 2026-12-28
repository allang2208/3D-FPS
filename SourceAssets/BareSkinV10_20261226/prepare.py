"""Stage material resources and record motion inputs in a bounded background batch."""
from pathlib import Path
import runpy
base=Path(__file__).resolve().parent
work=base.parents[1]/'Work'/base.name
if not (work/'materials.json').exists():runpy.run_path(str(base/'materials.py'),run_name='__main__')
if not (work/'poses.done').exists():runpy.run_path(str(base/'poses.py'),run_name='__main__')
