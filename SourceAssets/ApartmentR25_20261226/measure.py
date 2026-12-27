"""Load actual R22 assets. Isolate connected material sub-parts to locate their joints before machining."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
import bpy,bmesh
refs=base.parent/'ApartmentR22_20261226'/'Rooms'
bpy.ops.wm.read_factory_settings(use_empty=True)
outp={}
for name in ['AC_Treadmill','AP_TrainingBench','AP_DumbbellRack','AP_CableTrainer','AP_RowingMachine','AP_GymLockerFront','AP7_GymWeightMarks','AP_CoffeeTray','KP_DiningDressing','AP_Planter','AC_GymRouting']:
    f=next(refs.glob('SM_R22_'+name+'_*.fbx'))
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(f))
    obj=next(a for a in bpy.context.selected_objects if a.type=='MESH')
    me=obj.data
    bm=bmesh.new();bm.from_mesh(me)
    points=[(obj.matrix_world@v.co)*100. for v in bm.verts]
    pts=[(v.x,-v.y,v.z) for v in points]
    pieces=[]
    todo=set(bm.faces)
    while todo:
        first=todo.pop();q=[first];vs=set()
        while q:
            u=q.pop()
            for v in u.verts:
                if v.index in vs:continue
                vs.add(v.index)
                for z in v.link_faces:
                    if z in todo and z.material_index==first.material_index:q.append(z);todo.remove(z)
        a,b=([fn(pts[j][i] for j in vs)for i in range(3)]for fn in (min,max))
        pieces.append(dict(slot=first.material_index,center=[round((u+v)*.5,3)for u,v in zip(a,b)],size=[round(v-u,3)for u,v in zip(a,b)],verts=len(vs)))
    bm.free()
    outp[name]=dict(path=f.name,n=len(me.polygons),uv=len(me.uv_layers),parts=sorted(pieces,key=lambda row:-max(row['size'])))
write(base/'mounts.json',outp)
print('Measured',len(outp),'objects')
