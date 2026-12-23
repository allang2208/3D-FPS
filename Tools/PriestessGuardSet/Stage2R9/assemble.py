"""Rebuild three mesh collections against Jason's unaltered R8 rest armature.
The original pose, centreline guides, body registration and simulation proxy are retained.
"""
import sys,gzip,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_pg import *

bpy.ops.wm.open_mainfile(filepath=str(PREV/'PriestessGuard_Jason_R8_LP.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
levels=[bpy.data.collections['Jason_LOD'+str(i)] for i in range(3)]
rig=bpy.data.objects['SK_Jason_Base']
charts=('HelmPlate','HelmMail','Plate','Mail')
frames={}
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:
        im.filepath=bpy.path.abspath(im.filepath)

def capture(m,stage):
    # Corner-by-corner MikkTSpace frames, including the UV handedness at seams.
    m.calc_loop_triangles()
    m.calc_tangents(uvmap=m.uv_layers.active.name)
    buf=np.array([(*m.uv_layers.active.data[l.index].uv,*l.normal,*l.tangent,l.bitangent_sign) for l in m.loops],'f')
    triangles=np.array([t.loops[:] for t in m.loop_triangles],int)
    mat=np.array([t.material_index for t in m.loop_triangles])
    for i,slot in enumerate(m.materials):
        key=slot.name.removeprefix('PG_')
        if key not in charts:continue
        q=buf[triangles[mat==i]].reshape(-1,9)
        if len(q):frames.setdefault(stage+'_'+key,[]).append(q)
    m.free_tangents()

def build(ob,key,level):
    file=OUT/'Authored'/(key+('_LOD'+str(level) if level else '')+'.json.gz')
    d=json.loads(gzip.decompress(file.read_bytes()))
    # The independent 578-particle extraction mesh remains in Simulation_Only.
    count=sum(n for _,_,n in d['regions'])
    tris=np.array(d['triangles'],int)
    slots=d['keys']
    shown=(tris<count).all(1)
    verts=np.array(d['positions'][:count])/CS
    tri=tris[shown,::-1]
    tex=np.array(d['uv'])[shown,::-1]
    tex[...,1]=1.-tex[...,1]
    normals=np.array(d['normals'])[shown,::-1]*np.sign(CS)
    ids=np.array(d['triangle_materials'],'i')[shown]
    mesh=bpy.data.meshes.new(ob.name+'_R9')
    mesh.from_pydata(verts.tolist(),[],tri.tolist())
    old={m.name.removeprefix('PG_'):m for m in ob.data.materials}
    for s in slots:
        if s!='Proxy':mesh.materials.append(old[s])
    mesh.uv_layers.new(name='UVMap').data.foreach_set('uv',tex.astype('f').ravel())
    mesh.polygons.foreach_set('material_index',ids)
    mesh.polygons.foreach_set('use_smooth',np.array([slots[i]!='Glass' for i in ids],bool))
    mesh.update()
    mesh.set_sharp_from_angle(angle=1.14)
    mesh.normals_split_custom_set(normals.reshape(-1,3).tolist())
    mesh.update()
    if level==0:capture(mesh,'dest')
    ob.data=mesh
    ob.vertex_groups.clear()
    groups={b:ob.vertex_groups.new(name=d['bones'][b]['name']) for b in
            sorted({b for row in d['weights'][:count] for b,w in row if w>0})}
    for vi,weights in enumerate(d['weights'][:count]):
        for bi,bw in weights:
            if bw>0:groups[bi].add([vi],bw,'REPLACE')
    ob['regions']=json.dumps(d['regions'])
    ob['registration']='R9 / original vertex and UV wedge correspondences'
    # Retain the object's Armature modifier and parent, including the saved design pose.
    return len(mesh.polygons)

counts={slot:[] for slot in CATS}
for lod,col in enumerate(levels):
    col.hide_viewport=False
    for ob in list(col.objects):
        if ob.type!='MESH':continue
        key=next(k for k in CATS if ob.name.startswith('SK_PG_'+k+'_Jason'))
        if lod==0:capture(ob.data,'src')
        counts[key].append(build(ob,key,lod))
    col.hide_viewport=lod>0
    print('Authored level',lod,[counts[k][-1] for k in CATS],flush=True)
for name,values in frames.items():
    np.save(WORK/(name+'.npy'),np.vstack(values))
# The temporary D-drive file carries absolute F references until pack.py
# remaps the final authoring project on the same volume as its texture library.
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Registered.blend'),relative_remap=False,compress=True)
store(RECEIPTS/'low.json',dict(parent='Stage2R8',triangles=counts,proxy=578,bones=len(rig.data.bones)))
