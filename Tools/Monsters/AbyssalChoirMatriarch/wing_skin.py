"""Feather discontinuous Meshy weights only across the wing roots, including UV seams."""
import bpy, numpy as np, os, json, bmesh
from pathlib import Path
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
rig=bpy.data.objects['Armature']
scene=bpy.context.scene
report={}
def ramp(x):
    a=np.clip(x,0,1)
    return a*a*(3-2*a)
def smooth(ob,level):
    raw=ob.data
    pos=np.empty(3*len(raw.vertices),'f')
    raw.vertices.foreach_get('co',pos)
    xyz,mp=np.unique(np.round(pos.reshape(-1,3),3),axis=0,return_inverse=True)
    mp=mp.reshape(-1)
    x,y,z=xyz.T
    x=np.abs(x)
    # Preserve claw, face, foot and central chest weights exactly.
    mask=ramp((x-55)/34)*ramp((245-x)/42)*ramp((z-82)/48)*ramp((395-z)/69)*ramp((y+177)/62)*ramp((171-y)/65)
    ie=np.empty(2*len(raw.edges),np.int32)
    raw.edges.foreach_get('vertices',ie)
    edge=mp[ie.reshape(-1,2)]
    edge=np.unique(np.sort(edge,axis=1),axis=0)
    a,b=edge.T
    take=(a!=b)&((mask[a]>0)|(mask[b]>0))
    a,b=a[take],b[take]
    ix,jx=np.concatenate([a,b]),np.concatenate([b,a])
    use=mask[ix]>0
    ix,jx=ix[use],jx[use]
    core=np.unique(ix)
    patch=np.unique(np.r_[ix,jx])
    loc=np.zeros(len(x),np.int32);loc[patch]=np.arange(len(patch))
    byring=np.zeros(len(x),np.int32);byring[core]=np.arange(len(core))
    wt=1./np.maximum(.7,np.linalg.norm(xyz[ix]-xyz[jx],axis=1))**1.65
    wt/=np.bincount(byring[ix],wt)[byring[ix]]
    # Average neighbouring groups using the original undisturbed adjacency.
    w=np.zeros((len(patch),len(ob.vertex_groups)),np.float32)
    valid=np.zeros(len(x),bool);valid[patch]=True
    counts=np.bincount(mp)
    for vi in np.flatnonzero(valid[mp]):
        v=raw.vertices[int(vi)]
        for g in v.groups:w[loc[mp[vi]],g.group]+=g.weight/counts[mp[vi]]
    rings=byring[ix];other=loc[jx]
    which=loc[core]
    before=w[which].copy()
    cols=np.flatnonzero(w.max(0)>0.)
    for _ in range([46,24,11][level]):
        for j in cols:
            avg=np.bincount(rings,wt*w[other,j],minlength=len(core))
            w[which,j]=.34*w[which,j]+.66*avg
    wings=[g.index for g in ob.vertex_groups if g.name.startswith(('Shoulder_','Elbow_','Forewing_'))]
    influence=np.maximum(w[which][:,wings].sum(1),before[:,wings].sum(1))
    # Leave the hindlegs, trunk and rigid tips alone even when they share
    # the same bounding box as a folded membrane.
    factor=mask[core]*ramp(influence/.13)
    target=before+factor[:,None]*(w[which]-before)
    changed=np.max(np.abs(target-before),axis=1)>.0002
    bm=bmesh.new()
    bm.from_mesh(raw);bm.verts.ensure_lookup_table()
    layer=bm.verts.layers.deform.active
    n=0
    for vi in np.flatnonzero(mask[mp]>0):
        i=byring[mp[vi]]
        if not changed[i]:continue
        row=target[i]
        ids=[int(k) for k in np.argsort(row)[-8:] if row[k]>.0005]
        total=sum(float(row[k]) for k in ids)
        if total<=0:continue
        values=bm.verts[int(vi)][layer];values.clear()
        for k in ids:values[k]=float(row[k])/total
        n+=1
    bm.to_mesh(raw);bm.free()
    report[ob.name]=dict(feathered=n,vertices=len(raw.vertices))
    print('CHOIR_WING_ROOT',ob.name,n,flush=True)
    ob.hide_set(False)
    bpy.ops.object.select_all(action='DESELECT')
    for v in (rig,ob):v.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(src/'FBX'/('SK_Choir_V2_LOD%d.fbx'%level)),use_selection=True,
        object_types={'ARMATURE','MESH'},global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,armature_nodetype='NULL',
        bake_anim=False,use_mesh_modifiers=True,use_tspace=True,path_mode='STRIP')
    if level:ob.hide_set(True)
rig.data.pose_position='REST'
for level,n in enumerate(['SK_AbyssalChoirMatriarch','Choir_LOD1','Choir_LOD2']):
    smooth(bpy.data.objects[n],level)
rig.data.pose_position='POSE'
scene.frame_set(0)
(batch/'weights.json').write_text(json.dumps(report,indent=2),encoding='utf8')
