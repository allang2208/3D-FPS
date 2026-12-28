from pathlib import Path
import sys,os,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
r2=here.parent/'Game_R2'
sys.path.insert(0,str(r2))
import env
original=env.out
env.out=env.out.parent/here.name
for name in ('poses_l.json','poses_r.json','poses_solo.json'):
    shutil.copy2(original/name,env.out/name)
source=r2/'evaluate.py'
exec(compile(source.read_text(encoding='utf-8-sig'),str(source),'exec'),{'__name__':'__main__','__file__':str(source)})
