from pathlib import Path
import json,struct,io,shutil
import numpy as np
from PIL import Image,ImageFilter
import make_chest_serpent_textures as t

base=t.TEX_DIR.parent
out=base/'V5_20261219'
tex=out/'Textures'
tex.mkdir(parents=True,exist_ok=True)
for p in t.TEX_DIR.glob('*.png'):
    shutil.copy2(p,tex/p.name)
t.TEX_DIR=tex
t.build_serpent_scale_textures()
# Recover full resolution painted albedo from the embedded Meshy material.
raw=(base/'Meshy/Raw/Meshy_AI_Mimic_Treasure_Chest_20261211_animate.glb').read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
doc=json.loads(raw[20:20+n])
idx=doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
view=doc['bufferViews'][doc['images'][doc['textures'][idx]['source']]['bufferView']]
start=28+n+view.get('byteOffset',0)
paint=Image.open(io.BytesIO(raw[start:start+view['byteLength']])).convert('RGB')
paint.filter(ImageFilter.UnsharpMask(radius=2.1,percent=52,threshold=5)).save(tex/'T_ChestSerpent_Chest_BC.png')
for part in ['Chest','OralFlesh','ParasiticRoot']:
    path=tex/f'T_ChestSerpent_{part}_ORM.png'
    data=np.array(Image.open(path).convert('RGB'))
    ao,r,m=[c.astype('f')/255 for c in data.transpose(2,0,1)]
    if part=='Chest':
        # Existing chest shader adds 0.10 roughness.
        r=np.clip(.78*r+.09-.22*m+.08*(1-ao),.19,.76)
    else:
        r=np.clip(r*(.78 if part=='OralFlesh' else .91)+.07*(1-ao),.24,.8)
    data[:,:,1]=r*255
    Image.fromarray(data).save(path)
