"""Preserve workstation inputs needed to regenerate the contact and motion tables."""
from common_batch import *
import shutil
catalog=json.loads((batch/'routes.json').read_text('utf8'))
out=batch/'Input'/'Work'
dest=out/'Game_R2'
dest.mkdir(parents=True,exist_ok=True)
shutil.copy2(work/'cases.json',out/'cases.json')
for key in catalog:
    folder=out/key
    folder.mkdir(exist_ok=True)
    for f in (work/key).glob('*.pose'):
        shutil.copy2(f,folder/f.name)
    for name in ('done.txt','body.bin','grip.bin'):
        f=work/key/name
        if f.exists():shutil.copy2(f,folder/f.name)
for mask in ('*_smooth.npy','*_route.npy','*_shape.npz'):
    for f in tmp.glob(mask):shutil.copy2(f,dest/f.name)
print('Archived contact inputs for',len(catalog),'bodies')
