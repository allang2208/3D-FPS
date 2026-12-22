"""Trace the actual inputs to the material maps and the pre/post surface fit."""
from pathlib import Path
import os,hashlib,json
src=Path(os.environ['DN_BASE'])
work=Path(os.environ['DN_WORK'])
data={}
for label,name in [('Habit','02_Habit'),('Fall','01_Fall'),('Mantle','03_Mantle')]:
    maps={}
    for source,tag in [('BaseColor','BC'),('NormalDX','N'),('ORM','ORM'),('Fabric','Fabric'),('WaterFilm','WaterFilm')]:
        org=src/'Garment_R5/Maps'/name/(source+'.png')
        target=(src/('Game_R11/Textures' if tag in ['BC','N','ORM'] else 'Visual_R12/Fabric'))/('T_DN_'+label+'_'+tag+'.png')
        def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
        original=sha(org);export=sha(target)
        maps[tag]=dict(master=org.relative_to(src).as_posix(),texture=target.relative_to(src).as_posix(),same=original==export,sha256=export)
    data[label]=maps
    print(label,[tag for tag,v in maps.items() if v['same']])
(work/'SurfaceSources.json').write_text(json.dumps(data,indent=2))
