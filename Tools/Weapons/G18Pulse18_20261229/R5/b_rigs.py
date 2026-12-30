"""R5: keep R3 alignment and all six G18 hosts."""
import sys,runpy
from pathlib import Path
from_here=Path(__file__).resolve().parent
sys.path[:0]=[str(from_here),str(from_here.parent)]
import paths
runpy.run_path(str(from_here.parent/'b_rigs.py'),run_name='__main__')
