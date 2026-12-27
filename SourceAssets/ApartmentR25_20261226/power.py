"""Correct the abandoned wall socket left by the original gym expansion. The rest of the composite is bitwise sourced from R22 FBX."""
import bpy,sys,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
from frames import export_frame
asset=read(base/'gaps.json')['KR_ResidentialDetails']
ref=base.parent/'ApartmentR22_20261226'/'Rooms'/asset['path']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(ref))
o=next(t for t in bpy.context.scene.objects if t.type=='MESH')
me=o.data
world=o.matrix_world;local=world.inverted()
total=0
for v in me.vertices:
    pt=world@v.co
    x,y,z=(pt.x*150,-pt.y*150,pt.z*150)
    if 27.<x<33. and -1993<y<-1967. and 42.<z<60.:
        pt.x+=(-455.6-30.)/150
        pt.y-= (1980.-1840.)/150
        v.co=local@pt;total+=1
if not total:raise ValueError('Socket not found')
me.update()
dst=base/'Power';dst.mkdir(exist_ok=True)
key='FixedTerminal'
for j,mat in enumerate(me.materials):mat.name='Keep%02d'%j
file='SM_A25_'+key
export_frame(o,file,dst)
write(dst/'meshes.json',{key:dict(file=file+'.fbx',roles=[m.name for m in me.materials],tris=len(me.polygons),moved=total,previous_cm=[30,-1980,51],now_cm=[-455.6,-1840,51])})
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'Outlet.blend'),compress=True)
print('AP25 socket',total)
