"""Use the existing CS-06…10 vector layouts without changing the R1 catalogue snapshot."""
from spec import *
import sys, runpy
sys.path.insert(0,str(here.parent.parent))
import cartons
cartons.DATA = [row for row,_,_ in plans()]
cartons.ALL = [c for c in cartons.ALL if c.group in {g['group'] for g in groups}]
script = here.parent/'plates.py'
sys.argv=[str(script),str(source)]
runpy.run_path(str(script),run_name='__main__')
