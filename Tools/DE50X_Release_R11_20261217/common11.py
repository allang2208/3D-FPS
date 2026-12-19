"""Release B shares the approved R10 rig, the R9 empty motion and the supplied source clip."""
from pathlib import Path
import sys,shutil
here11=Path(__file__).resolve().parent
prev10=here11.parent/'DE50X_Index_R10_20261217'
sys.path.insert(1,str(prev10))
from base10 import *
from pads9 import grids,sdf
from contacts6 import W,spread,weight,project
from collision import envelope
w10=out
root11=here11.parents[1]/'Work'/here11.name
PRESS=196
CLICK=207
CLOSE=219
THUMB=[index['thumb_0'+str(i)+'_r'] for i in (1,2,3)]
def prep11():
    for name in ['Shell.npz','empty/native.npz','Shell_grid.npz']:
        shutil.copyfile(w9/name,root11/name)
    for name in ['T_R10_IndexDetail.npz','Prop.json','SoundEvents.json']:
        shutil.copyfile(w10/'Project'/name,root11/'Project'/name)
    shutil.copytree(w10/'Project/Audio',root11/'Project/Audio',dirs_exist_ok=True)
if __name__=='__main__':prep11()
