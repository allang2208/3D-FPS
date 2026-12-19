"""Use R9 as the read-only source for this hand correction."""
import sys,shutil
from pathlib import Path
here10=Path(__file__).resolve().parent
prev9=here10.parent/'DE50X_Last_R9_20261217'
sys.path.insert(1,str(prev9))
from transfer import *
w9=work
out=here10.parents[1]/'Work'/here10.name
def prep():
    for k in ('Shell.npz','Shell_grid.npz','inspect/native.npz'):
        shutil.copyfile(w9/k,out/k)
    for k in ['SoundEvents.json','Prop.json']:
        shutil.copyfile(w9/'Project'/k,out/'Project'/k)
    (out/'Project/Audio').mkdir(exist_ok=True)
    for f in (w9/'Project/Audio').glob('*.wav'):
        shutil.copyfile(f,out/'Project/Audio'/f.name)
if __name__=='__main__':prep()
