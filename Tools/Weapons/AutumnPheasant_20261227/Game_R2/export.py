import sys,bpy
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from refine import repair
out=SOURCE/'Refined'
out.mkdir(exist_ok=True)
from math import pi
base=ART/'Fittings_R1'
info=read(base/'Fittings.json')
rig=read(ART/'R6/Rig.json')
origin=Vector(rig['points'][info['joint']]);scale=info['art_scale']
def position(p):
    x,y,z=(Vector(p)-origin)*(100*scale)
    return [-x,y,z]
def body(k):
    return [o for o in bpy.data.collections['AP7 | '+k].objects if o.type=='MESH']
def seat(k):return [o for o in body(k) if 'saddle' in o.name]
bpy.ops.wm.open_mainfile(filepath=str(base/'AP725_Fittings.blend'),load_ui=False)
sc=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()
mat=bpy.data.materials.new('AP7_InlaidSteel')
output={}
for key in ['Bridge','KV','EOTH','RL01','BL01','FL01']:
    bpy.ops.object.select_all(action='DESELECT')
    meshes=(body('Bridge')+([] if key=='Bridge' else seat(key))) if key in ('Bridge','KV','EOTH') else (body('Collar')+body(key))
    copies=[]
    for o in meshes:
        o.animation_data_clear();o.hide_viewport=False;o.hide_render=False;o.hide_set(False)
        bpy.context.view_layer.update()
        me=o.data.copy()
        new=bpy.data.objects.new('Copy',me);sc.collection.objects.link(new)
        new.select_set(True);copies.append(new)
        if all(m.name.startswith('AP7') for m in me.materials):
            idx=[int(m.name.split('/')[1].strip().split(' ')[0])-1 for m in me.materials]
            uv=me.uv_layers.active
            for poly in me.polygons:
                band=idx[poly.material_index]
                for j in poly.loop_indices:
                    p=uv.data[j].uv.copy()
                    uv.data[j].uv=((p.x*(.74 if 'saddle' not in o.name else .24)+(.008 if 'saddle' not in o.name else .752)),(BANDS[band]+8+p.y*(BANDS[band+1]-BANDS[band]-16))/4096)
            me.materials.clear();me.materials.append(mat)
            for f in me.polygons:f.material_index=0
        for layer in list(me.uv_layers)[1:]:me.uv_layers.remove(layer)
        me.uv_layers.active.name='UVMap'
        me.transform(Matrix.Diagonal((-scale,-scale,scale,1))@Matrix.Translation(-origin)@o.matrix_world)
        me.update()
    bpy.context.view_layer.objects.active=copies[0]
    if len(copies)>1:bpy.ops.object.join()
    result=bpy.context.object;result.name='SM_725_'+key
    result.data=repair(result.data)
    result.data.name=result.name
    from surface import inspect
    inspect(result.data)
    sockets={}
    if key in ['RL01','BL01','FL01']:
        sockets={k:position(v) for k,v in info['attachments'][key]['markers'].items()}
    output[key]=dict(asset=result.name,slots=[m.name for m in result.data.materials],sockets=sockets,triangles=len(result.data.loop_triangles))
    print(key,output[key],flush=True)
    bpy.ops.export_scene.fbx(filepath=str(out/(result.name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP',use_tspace=True)
write(out/'assemblies.json',output)
poses={}
for k,v in info['attachments'].items():
    if k in ['RL01','FL01','BL01']:continue
    poses[NAMES[k]]=dict(model=k,offset=position([r[3] for r in v['transform'][:3]]),markers={s:position(p) for s,p in v['markers'].items()})
write(SOURCE/'sights.json',poses)
