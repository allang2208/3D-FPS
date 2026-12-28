"""Write +Y tangent maps for glTF. Keep UE's -Y Texture2D inputs as their own files."""
import os
from pathlib import Path
from PIL import Image,ImageOps
root=Path(os.environ['DN_WORK'])
for key in ('Cloth','Trims','Keratin','Findings','Hood'):
    out=(root/'Hood' if key=='Hood' else root)/'Game'
    with Image.open(out/(key+'_NormalDX.png')) as img:
        r,g,b=img.convert('RGB').split()
        Image.merge('RGB',(r,ImageOps.invert(g),b)).save(out/(key+'_NormalGL.png'),compress_level=3)
