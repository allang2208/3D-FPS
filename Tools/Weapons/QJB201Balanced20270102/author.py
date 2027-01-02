"""Blender 5.1. Save editable split normals, five UV sets and UE-space buffers."""
from pathlib import Path
import bpy,sys,json,hashlib,zipfile
import numpy as np
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def export(inputpath,output):
    name='SM_LMG201_balanced_reargrip'
    assert output.resolve()==output and not output.exists()
    output.mkdir(parents=True)
    src=np.load(inputpath)
    a=src['attributes'];faces=src['faces']
    assert a.shape[1]==16 and faces.min()==0 and faces.max()==len(a)-1
    slots=['LMG20122_Interface','LMG20122_balanced_reargrip_1']
    with zipfile.ZipFile(output/'grip.meshzip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
        buffers={'positions':a[:,:3],'normals':a[:,3:6],'triangles':faces}
        for j in range(5):buffers[f'uv{j}']=a[:,6+2*j:8+2*j]
        for label,b in buffers.items():
            inf=zipfile.ZipInfo(label,(2026,10,7,0,0,0));z.writestr(inf,b.tobytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    me=bpy.data.meshes.new(name)
    me.from_pydata((a[:,:3]*[.01,-.01,.01]).tolist(),[],faces.tolist())
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    for name0 in slots:me.materials.append(bpy.data.materials.new(name0))
    me.polygons.foreach_set('material_index',np.ones(len(faces),dtype=np.int32))
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    for j in range(5):
        layer=me.uv_layers.new(name=['UVMap','Layer1','Layer2','Layer3','ConnectorFade'][j],do_init=False)
        uv=a[faces.ravel(),6+2*j:8+2*j].copy();uv[:,1]=1.-uv[:,1]
        layer.data.foreach_set('uv',uv.ravel())
    me.uv_layers.active_index=0
    me.normals_split_custom_set_from_vertices((a[:,3:6]*[1,-1,1]).tolist())
    me.update()
    ob['attachment']='QJB201 solid junction October 2026, pre-UGR2'
    ob['source_units']='UE cm / Blender m / mirror Y'
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(name+'.blend')),compress=True)
    bpy.ops.export_scene.fbx(filepath=str(output/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=False,add_leaf_bones=False)
    manifest=dict(name=name,slotNames=slots,materialID=1,uvLayers=5,triangles=len(faces),vertices=len(a),min=a[:,:3].min(0).tolist(),max=a[:,:3].max(0).tolist(),meshSource=sha(inputpath),files={f.name:sha(f)for f in sorted(output.iterdir())})
    (output/'model.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('QJB_EXPORT',manifest['triangles'],flush=True)
if __name__=='__main__':export(Path(sys.argv[-2]),Path(sys.argv[-1]).absolute())
