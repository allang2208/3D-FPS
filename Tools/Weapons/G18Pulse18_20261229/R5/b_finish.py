"""Use the family exporter with the current art root."""
import sys,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import paths
runpy.run_path(str(paths.TOOL.parent/'R4/b_finish.py'),run_name='__main__')
