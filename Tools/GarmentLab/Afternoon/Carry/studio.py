import os,runpy
from pathlib import Path
os.environ['AF_LANTERN_BODY']=str(Path(os.environ['DN_WORK'])/'Game')
runpy.run_path(str(Path(__file__).resolve().parents[1]/'Heads/studio.py'),init_globals={'wisp_batch':True,'carry_batch':True})
