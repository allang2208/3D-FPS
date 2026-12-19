from pathlib import Path
import sys,os,shutil
here12=Path(__file__).resolve().parent
peer11=here12.parent/'DE50X_Release_R11_20261217'
sys.path.insert(1,str(peer11))
from common11 import *
from thumb11 import RAW,ORIG,END_LOCAL,END_FRAME,axes,swing,blend_rot
root12=here12.parents[1]/'Work'/here12.name
source12=root12/'Project'
film12=root12/'Show'
def prep():
    for fn in ['Shell.npz','lever.npz','Shell_grid.npz','empty/native.npz']:
        shutil.copyfile(root11/fn,root12/fn)
    for fn in ['T_R10_IndexDetail.npz','Prop.json','SoundEvents.json','Timeline.json']:
        shutil.copyfile(root11/'Project'/fn,source12/fn)
    shutil.copytree(root11/'Project/Audio',source12/'Audio',dirs_exist_ok=True)
    for f in (root11/'Audio').glob('*.wav'):shutil.copyfile(f,root12/'Audio'/f.name)
if __name__=='__main__':prep()
