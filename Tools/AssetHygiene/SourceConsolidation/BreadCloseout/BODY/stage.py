"""Isolated native arm solve from the approved drinking pose and two hand captures."""
import json,os,runpy,sys
from pathlib import Path
import numpy as np
import scipy
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

job=Path.cwd().resolve()
if job.parent.name!='BreadBody-01a2cd38' or job!=Path(__file__).resolve().parent:
    raise ValueError(job)
runtime=[Path(p).resolve()for p in [sys.base_prefix,sys.prefix,*sys.path] if p and Path(p).is_dir()]
read=set()
writes=set()
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):
        raise PermissionError(event)
    if event!='open' or isinstance(args[0],int):return
    name=Path(os.fsdecode(args[0])).resolve()
    write=bool(args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
    if name.is_relative_to(job):
        (writes if write else read).add(name.relative_to(job).as_posix())
    elif write or not any(name.is_relative_to(p)for p in runtime):
        raise PermissionError(name)
sys.addaudithook(guard)
def load(p):return json.loads(p.read_bytes())
grips=job/'SourceAssets/FoodGrip20261003'
motion=job/'Content/ColdSteelData/potion_use_motion.json'
profiles=load(grips/'grip_profiles.json')
runtime_family=runpy.run_path(str(grips/'publish_food_motion.py'))['runtime_family']
schedule=load(motion)
if profiles['baguette_bread']!=load(job/'SourceAssets/Consume20261006/baguette-grip.json'):
    raise ValueError('Fitted baguette hand capture has changed')
prior={}
for food in ('bread','baguette_bread'):
    donor=runtime_family(food,profiles[food])
    active=schedule[food]
    if active['times']!=donor['times'] or active['keys']!=donor['keys']:
        raise ValueError(food+' changed reach schedule')
    if food=='baguette_bread' and donor!=active:
        raise ValueError('Unexpected baguette revision')
    prior[food]=dict(author=donor['authoring'],liveAuthor=active['authoring'],
                     offset=donor['grip_in_palm'],liveOffset=active['grip_in_palm'],
                     changedKeys=sorted(k for k in donor.keys()|active.keys()if donor.get(k)!=active.get(k)))
    schedule[food]=donor
# Only the scratch copy changes, before the native solver reads it.
motion.write_text(json.dumps(schedule,ensure_ascii=False),encoding='utf8')
runpy.run_path(str(job/'Tools/PlayerBody/author_food_native20261010.py'),run_name='__main__')
with (job/'trace.json').open('x',encoding='utf8')as f:
    json.dump(dict(hands=prior,reads=sorted(read),writes=sorted(writes),
                   python=sys.version,numpy=np.__version__,scipy=scipy.__version__),f,indent=2)
