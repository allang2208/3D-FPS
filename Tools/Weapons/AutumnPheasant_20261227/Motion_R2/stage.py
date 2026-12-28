"""Use the R1 production modules with separate R2 data and outputs."""
import sys,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
job=sys.argv[-1]
if job not in ('build','evaluate','mix','film','stills'):raise ValueError(job)
sys.argv=[str(LIB/(job+'.py'))]+sys.argv[1:-1]
runpy.run_path(sys.argv[0],run_name='__main__')
