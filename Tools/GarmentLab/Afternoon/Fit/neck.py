"""Fit a new inner gusset without touching either original head or the R3 garments."""
import json,os,shutil
from pathlib import Path
import numpy as np
root=Path(os.environ['DN_WORK']);source=root.parents[1]/'Heads/R2';hood=root/'Hood'
for k in ['Game','Author','Maps']:(hood/k).mkdir(exist_ok=True,parents=True)
for name in ['rig.json','draped_cm.npz','measure.json']:
    shutil.copy2(source/'Author'/name,hood/'Author'/name)
for file in (source/'Maps').glob('*'):
    if file.is_file():shutil.copy2(file,hood/'Maps'/file.name)
old=dict(np.load(source/'Author/form.npz'))
old['scarf']=np.load(root/'Author/tailored.npz')['Scarf']
np.savez_compressed(hood/'Author/form.npz',**old)
