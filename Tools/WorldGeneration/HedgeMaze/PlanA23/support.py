"""Extract the three exact V18 soil elevation grids and floor silhouettes of the authored T1 props."""
import os, json,math,bpy
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA23"
def points(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    return [(q.x*100.,-q.y*100.,q.z*100.) for o in bpy.context.scene.objects if o.type=="MESH" for v in o.data.vertices for q in (o.matrix_world@v.co,)]
heights=[]
for code in 'ABC':
    xyz=points(base/"MeshesV18"/("SM_HM_V18_GardenSoilBed_"+code+".fbx"))
    # Local index = y*25+x, deci-centimetres.
    grid=[0]*625
    for x,y,z in xyz:
        if z>0:
            i=round((y+160)*.075)*25+round((x+160)*.075)
            grid[i]=round(z*10)
    heights+=grid
(out/'soil-grid.bin').write_bytes(bytes(heights))
bases={}
for path in sorted((base/'MeshyTheme01').rglob('SM_HM_T1_*.fbx')):
    xyz=points(path)
    z0=min(p[2] for p in xyz)
    ground=[p for p in xyz if p[2]<max(z0+7,8.)]
    loX,loY,hiX,hiY=[f(p[i] for p in ground) for f in (min,max) for i in (0,1)]
    bases[path.stem]=[round(v,1) for v in ((loX+hiX)*.5,(loY+hiY)*.5,(hiX-loX)*.5,(hiY-loY)*.5)]
    print(path.stem,bases[path.stem])
(out/'t1_bases.json').write_text(json.dumps(bases,indent=1))
