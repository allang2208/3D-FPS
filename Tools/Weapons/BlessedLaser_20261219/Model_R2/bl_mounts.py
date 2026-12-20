"""Seat BL-01 on the recorded, posed rail/grip surfaces. Solve in the capture frame;
only after fitting convert back to the blessed variant's weapon space."""
from pathlib import Path
import sys,os
root=Path(__file__).resolve().parents[2]/'RedLaser_20261219'/'Game_R4'
sys.path.insert(0,str(root));sys.dont_write_bytecode=True
dst,work=[Path(v).resolve() for v in sys.argv[1:3]]
red=dst.parent.parent/'RedLaser_20261219'/'Model_R3'
mounts=Path(os.environ.get('RL01_CAPTURE',str(dst.parents[3]/'RedLaser_20261219'/'Game_R4')))
sys.argv=[sys.argv[0],str(mounts),str(red)]
import geometry
geometry.batch=work
from geometry import *
# Seat lands at -63 to -33 mm and z=23.43 in the BL-01 frame. The tool handles profiled shims.
s=(root/'solve.py').read_text(encoding='utf-8-sig')
s=s.replace('from routing import issue','').replace('issue(outputs)','(fitted/"routing.json").write_text(json.dumps(outputs,indent=2))')
s=s.replace('22.85','23.43').replace('22.99','23.57').replace('22.93','23.51').replace('22.57','23.16')
s=s.replace('56:122','50:111').replace('grid(-60,-28,1.)','grid(-63,-33,1.)').replace('grid(-60.75,-27.25','grid(-63.75,-32.25').replace('X+60,-28-X','X+63,-33-X').replace('-44.,0','-48.,0')
exec(compile(s,str(root/'solve.py'),'exec'))
