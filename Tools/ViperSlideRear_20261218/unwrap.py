from pathlib import Path
import bpy,math,json,numpy as np,sys
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
bpy.ops.wm.open_mainfile(filepath=str(job/'Body.blend'))
if '--tight' in sys.argv:
    job=job/'Tight';job.mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
groups=['Upper']
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for x in obs:x.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
idx={o.name:i for i,o in enumerate(sorted(bpy.context.scene.objects,key=lambda o:o.name))}
v2=json.loads((job.parent/'PitViperV2_20261218/layout.json').read_text())
summary=v2['groups']
parts=v2['parts']
for group,label in enumerate(groups):
    obs=list(bpy.data.collections['PV2 | '+label].objects)
    print('Project',label,len(obs),flush=True)
    select(obs)
    bpy.context.scene.tool_settings.use_uv_select_sync=False
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(57),island_margin=.0008,area_weight=.3,correct_aspect=False,scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    print('Packing',label,flush=True)
    # Retain the densest chart arrangement at a fixed bleed budget. The original
    # projected charts are restored before every packing pass.
    bpy.ops.object.mode_set(mode='OBJECT')
    def charts():
        arrays=[]
        for ob in obs:
            d=ob.data.uv_layers.active.data
            values=np.empty(len(d)*2,'f');d.foreach_get('uv',values)
            arrays.append(values)
        return arrays
    def install(buffers):
        for ob,values in zip(obs,buffers):ob.data.uv_layers.active.data.foreach_set('uv',values)
    initial=charts();best=-1;kept=None
    opts=[(mode,orient,.00117) for mode in ['CONVEX','CONCAVE'] for orient in ['ANY','AXIS_ALIGNED','CARDINAL','AXIS_ALIGNED_X','AXIS_ALIGNED_Y']]
    for shape,angle,margin in opts:
        install(initial)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(shape_method=shape,rotate=True,rotate_method=angle,scale=True,margin=margin,margin_method='ADD')
        bpy.ops.object.mode_set(mode='OBJECT')
        uvset=charts()
        tri=np.concatenate(uvset).reshape(-1,3,2)
        d=tri[:,1]-tri[:,0];e=tri[:,2]-tri[:,0]
        score=float(abs(d[:,0]*e[:,1]-d[:,1]*e[:,0]).sum()/2)
        if score>best:best=score;kept=uvset
    # Remove singular projections on microscopic corners before rasterising. Allocate separate 4-texel cells.
    collapsed=[]
    for index,arr in enumerate(kept):
        a=arr.reshape(-1,3,2)
        values=np.linalg.svd(a[:,1:]-a[:,:1],compute_uv=False)[:,1]
        collapsed.extend((index,i) for i in np.flatnonzero(values<2.e-8))
    if collapsed:
        size=(16*((len(collapsed)+254)//255)+4)/4096
        for arr in kept:arr.reshape(-1,2)[:,1]=size+(1-size)*arr.reshape(-1,2)[:,1]
        for i,(source,tri) in enumerate(collapsed):
            orig=kept[source].reshape(-1,3,2)
            orig[tri]=((np.array([[5,5],[10,5],[5,10]])+[16*(i%255),16*(i//255)])/4096.)
    install(kept)
    # UV0 owns tangent-space normal, UV1 is the corresponding unique WS1 surface mask.
    for ob in obs:
        m=ob.data
        m.uv_layers.new(name='WS1_Mask',do_init=True)
        m.uv_layers.active_index=0
        m.uv_layers[0].active_render=True
        m.update()
    verts=[];uv=[];nor=[];which=[];material=[];area=0.
    for o in obs:
        mesh=o.data;mesh.update()
        co=np.array([mesh.vertices[l.vertex_index].co[:] for l in mesh.loops]).reshape(-1,3,3)
        coords=np.array([v.uv[:] for v in mesh.uv_layers.active.data]).reshape(-1,3,2)
        normals=np.array([v.vector[:] for v in mesh.corner_normals]).reshape(-1,3,3)
        which.extend([idx[o.name]]*len(co));material.extend([o['finish']]*len(co))
        verts.append(co);uv.append(coords);nor.append(normals)
        area+=sum(f.area for f in mesh.polygons)
        parts[o.name]=dict(id=idx[o.name],group=label,bone=o['bind'],triangles=len(co),finish=o['finish'],component=o['component'],slot=o['slot'])
    a=np.vstack(uv)
    ab=a[:,1]-a[:,0];ac=a[:,2]-a[:,0]
    occ=abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]).sum()*.5
    summary[label]=dict(isolated_micro_corners=len(collapsed),area_mm2=round(area),area_uv=round(occ,6),density_px_mm=round(math.sqrt(occ/area)*4096,4),triangles=len(a))
    print(label,summary[label],flush=True)
    np.savez(job/(label+'.npz'),pos=np.vstack(verts).astype('f'),normal=np.vstack(nor).astype('f'),uv=a.astype('f'),part=np.array(which,'i'),material=np.array(material,'i'))
    (job/'layout.json').write_text(json.dumps(dict(groups=summary,parts=parts),indent=2))
select(list(bpy.context.scene.objects))
bpy.ops.wm.save_as_mainfile(filepath=str(job/'Wrapped.blend'),compress=True)
