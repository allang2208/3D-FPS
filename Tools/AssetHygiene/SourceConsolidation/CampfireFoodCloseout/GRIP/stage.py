"""Worker runs in an empty edition under Work, with only declared inputs."""
from pathlib import Path
import os,sys,json,runpy
import numpy as np
import scipy
from scipy.spatial.transform import Rotation
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.optimize import least_squares

here=Path.cwd().resolve()
if here.parent.name!='RoastGrip-01a2cd38' or Path(__file__).resolve().parent!=here:
    raise ValueError(here)
runtime=[Path(x).resolve()for x in [sys.base_prefix,sys.prefix,*sys.path] if x and Path(x).is_dir()]
access=set();writes=set()
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(event)
    if event!='open' or isinstance(args[0],int):return
    path=Path(os.fsdecode(args[0])).resolve()
    changing=bool(args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
    if path.is_relative_to(here):
        (writes if changing else access).add(path.relative_to(here).as_posix())
    elif changing or not any(path.is_relative_to(p)for p in runtime):
        raise PermissionError(path)
sys.addaudithook(guard)
for f in ['Tools/PlayerBody/author_food_native20261010.py','SourceAssets/LambTwoView20261017/author_body.py','bake.py']:
    print('Starting',f,flush=True)
    runpy.run_path(str(here/f),run_name='__main__')
with open('trace.json','x',encoding='utf8') as file:
    json.dump(dict(read=sorted(access),written=sorted(writes),numpy=np.__version__,scipy=scipy.__version__,python=sys.version),file,indent=2)
