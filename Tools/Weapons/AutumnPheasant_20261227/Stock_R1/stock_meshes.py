"""Build each selectable rear from the AP725 master. No changes to shared stock meshes."""
from pathlib import Path
import sys,re,bpy,numpy as np
from mathutils import Matrix,Vector
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'Game_R2')]
from paths725 import *
from palette import FINISH
from refine import repair
from collections import defaultdict
bpy.ops.wm.open_mainfile(filepath=str(OUT/'725_Rears.blend'),load_ui=False)
sc=bpy.context.scene
T=Matrix(read(ART/'Game_R1/Source/matrix.json')['T'])
s90=ROOT/'SourceAssets/Super90CommonStocks20261013'
records=read(s90/'models.json')['parts']
source={}
# Restore actual per-triangle material slots on the two donors whose presentation
# models use a single combined atlas for Blender.
for i,name in [(2,'SM_CoreStock'),(3,'SM_PerformanceStock')]:
    with bpy.data.libraries.load(str(s90/(OPTS[i]+'_Editable.blend')),link=False) as (db,link):
        link.objects=[name]
    source[i]=link.objects[0].data
names={};materials={}
def slot(path):
    if path not in materials:
        mat=bpy.data.materials.new('TailSurface_'+str(len(materials)).zfill(2))
        names[mat.name]=path
        materials[path]=mat
    return materials[path]
def set_uv(me):
    # Project the new decorative surfaces into contiguous finish strips. The
    # donor surfaces and the checkered walnut retain their authored UVs.
    layer=me.uv_layers.active or me.uv_layers.new(name='UVMap')
    co=np.empty(3*len(me.vertices),'f')
    me.vertices.foreach_get('co',co)
    xyz=co.reshape(-1,3)
    dims=np.maximum(xyz.max(0)-xyz.min(0),1.e-8)
    pos=(xyz-xyz.min(0))/dims
    bi={}
    for ii,m in enumerate(me.materials):
        if m is None:
            bi[ii]=FINISH[0];continue
        label=m.name.split('|')[-1].split('.')[0].strip()
        candidates=[x for x in FINISH if x[0]==label]
        if not candidates:raise ValueError('Finish: '+m.name)
        bi[ii]=candidates[0]
    for f in me.polygons:
        low,high=bi[f.material_index][-2:]
        a,b=[(1,2),(0,2),(0,1)][np.argmax(np.abs(f.normal[:]))]
        # Keep small pieces in scale; repeat wood and weave in their own bands.
        au=min(.971,float(dims[a])*7.4)
        av=min(1.,float(dims[b])*3900/(high-low)*6.4)
        for j in f.loop_indices:
            p=pos[me.loops[j].vertex_index]
            layer.data[j].uv=(.012+au*p[a],(low+14+(high-low-28)*av*p[b])/4096)
    me.materials.clear();me.materials.append(slot(FOLDER+'/Materials/M_725_Furniture'))
    me.polygons.foreach_set('material_index',np.zeros(len(me.polygons),np.int32))
def set_slots(o,me,i):
    if o.name.startswith(('01 • Circassian','725 • Walnut palm')):
        me.materials.clear();me.materials.append(slot(PKG+'/Materials/M_725_Walnut'))
    elif o.name.startswith('22 • Grip cap'):
        me.materials.clear();me.materials.append(slot(PKG+'/Materials/M_725_Bluing'))
    elif o.get('stock.variant') and not 'StockSocketTransition' in o.name:
        if i in (2,3):
            ref=source[i];me.materials.clear()
            for m in ref.materials:
                key=re.sub(r'\.\d+$','',m.name)
                me.materials.append(slot(records[OPTS[i]]['bindings'][key]['material']))
            ids=np.empty(len(ref.polygons),np.int32);ref.polygons.foreach_get('material_index',ids)
            me.polygons.foreach_set('material_index',ids)
        elif i==4:
            me.materials.clear();me.materials.append(slot('/Game/Weapons/TelescopicStockVKT68S_20261221/Materials/M_VKT68S_Stock'))
        elif i in (1,5):
            for k,m in enumerate(list(me.materials)):
                matname=m.name.split('.')[0]
                path='/Game/Weapons/SkeletonFamily20261218/Materials/MI_'+matname[2:] if i==1 else '/Game/Weapons/LegendaryStock20261006/Materials/M_'+matname
                me.materials[k]=slot(path)
        else:raise ValueError(o.name)
    else:set_uv(me)
    while len(me.uv_layers)>1:me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers[0].name='UVMap';me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
def wants(o,i):
    k=o.get('APX2_rear','')
    if not k:return False
    return k==('xuanyu' if i==0 else OPTS[i]) or (k=='all common' and i!=0) or (k=='fitted seat' and 0<i<6)
pool=[o for o in sc.objects if o.type=='MESH' and o.get('APX2_rear')]
for o in pool:
    o.animation_data_clear();o.hide_viewport=False;o.hide_set(False);o.hide_render=False
bpy.context.view_layer.update()
allrows={}
for i,name in enumerate(MESHES):
    bpy.ops.object.select_all(action='DESELECT')
    batch=[]
    dg=bpy.context.evaluated_depsgraph_get()
    for o in pool:
        if not wants(o,i):continue
        evaluated=o.evaluated_get(dg)
        me=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=dg)
        if any(m is None for m in me.materials):
            print('slot remap',o.name,[m.name if m else None for m in o.data.materials],flush=True)
            for k in range(len(me.materials)):
                if me.materials[k] is None and k<len(o.data.materials):me.materials[k]=o.data.materials[k]
        set_slots(o,me,i)
        me.transform(T@o.matrix_world);me.update()
        ob=bpy.data.objects.new('export725',me);sc.collection.objects.link(ob)
        ob.select_set(True);batch.append(ob)
    bpy.context.view_layer.objects.active=batch[0]
    bpy.ops.object.join()
    result=bpy.context.object
    result.name=name
    me=repair(result.data);result.data=me;me.name=name
    me.calc_loop_triangles()
    allrows[OPTS[i]]=dict(name=name,slots={m.name:names[m.name] for m in me.materials},triangles=len(me.loop_triangles))
    print('AP725 STOCK',name,len(batch),allrows[OPTS[i]]['triangles'],flush=True)
    bpy.ops.export_scene.fbx(filepath=str(OUT/'Meshes'/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP',use_tspace=True)
    bpy.data.objects.remove(result,do_unlink=True)
write(OUT/'stocks.json',allrows)
