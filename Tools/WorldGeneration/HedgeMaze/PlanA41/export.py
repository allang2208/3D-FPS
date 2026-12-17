"""V39 to V41. Portal-local yew facing, intact climbing sprays and dress leaves."""
import bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA41'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
exec((here.parent/'PlanA37/section.py').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(base/'PlanA39/HM39_T3_SunkenSpring.blend'),load_ui=False)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A41_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.asarray(t,dtype='i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_));me.update(calc_edges=True)
    tags=np.stack((np.repeat(ids,3),np.zeros(t.size)),1)
    for key,arr in [('UVMap',uv),('Organ',tags)]:
        me.uv_layers.new(name=key).data.foreach_set('uv',np.asarray(arr,dtype='f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.new('Spring_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    kit['spring_'+part.lower()]=dict(name=name,triangles=len(t),min=p.min(axis=0).tolist(),max=p.max(axis=0).tolist())
    print('HM41 exported',part,kit['spring_'+part.lower()],flush=True)
# One irregular surface from the growing tips to the cut arch. No boundaries at layer heights.
def facing(gate):
    width=3.225 if gate else 1.601
    n=128 if gate else 64
    y,h=np.meshgrid(np.linspace(-width,width,n+1),np.linspace(0,1,120))
    lo=arch(y)-.037 if gate else -0.04
    z=lo+h*(9.586-lo)
    # Fade relief and derivative at the modular join. Keep the low arch behind the vine.
    edge=np.clip((width-abs(y))/.27,0,1)
    x=-.157+edge*edge*(.036*np.cos(3.15*y+z)+.028*np.sin(5*z-y)+.016*np.cos(17.2*y+14*z))
    if gate:x+=.225*np.clip(1.-(z-lo)/.34,0,1)
    p=np.stack((x,y,z),axis=-1).reshape(-1,3)
    a=np.arange(y.size).reshape(y.shape)[:-1,:-1].ravel()
    t=np.stack([a,a+n+2,a+1,a,a+n+1,a+n+2],axis=1).reshape(-1,3)
    if gate:
        for side in (-1,1):
            # Cover the cheek post to its foot; the stone lantern and grille stay in front.
            ix=np.where(y[0]*side>2.47)[0]
            b=len(p);extra=p[ix].copy();extra[:,2]=-.03;extra[:,0]=-.155
            p=np.concatenate((p,extra))
            c=np.arange(len(ix)-1)
            t=np.vstack((t,np.stack([b+c,ix[1:],b+c+1,b+c,ix[:-1],ix[1:]],axis=1).reshape(-1,3)))
    uv=p[t.ravel(),1:]*.42;ids=np.zeros(len(t))
    if not gate:
        # Restore real V39 branches proud of the cut face. Preserve the leaves and their
        # UVs as connected clusters. Extra seed-driven shelves still vary between bays.
        for kind,y0,z0,scale in [('Cascade',-.46,9.38,1.18),('Climber',.655,.073,1.26),('Shelf',-.53,4.86,1.06),('Crest',-.28,9.43,1.04)]:
            obj=next(o for o in scene.objects if o.name.startswith('SM_HM_A22_'+kind) and o.type=='MESH')
            m=obj.data;m.calc_loop_triangles()
            def arr(a,key,n,dt='f'):
                vals=np.empty(n*len(a),dtype=dt);a.foreach_get(key,vals);return vals.reshape(-1,n)
            v=arr(m.vertices,'co',3)*scale
            # Pull the stem through the hedge so the leaf silhouettes are readable.
            v[:,0]+=-.385;v[:,1]+=y0;v[:,2]+=z0
            inds=arr(m.loop_triangles,'vertices',3,'i')
            loop=arr(m.loop_triangles,'loops',3,'i')
            tu=arr(m.uv_layers.active.data,'uv',2)[loop].reshape(-1,2)
            tags=np.asarray([3 if 'grain' in mat.name else 2 for mat in m.materials])[arr(m.loop_triangles,'material_index',1,'i').ravel()]
            t=np.vstack((t,inds+len(p)));p=np.vstack((p,v));uv=np.vstack((uv,tu));ids=np.concatenate((ids,tags))
    emit('Arch' if gate else 'Yew',p,t,uv,ids)
facing(False);facing(True)
def combine(part,objs):
    P=[];T=[];UV=[];ID=[];base_index=0
    for obj in objs:
        m=obj.data
        m.calc_loop_triangles()
        if not m.uv_layers:raise ValueError(obj.name)
        def read(seq,key,n,dt='f'):
            a=np.empty(n*len(seq),dt);seq.foreach_get(key,a);return a.reshape(-1,n)
        matrix=np.array(obj.matrix_world)
        verts=read(m.vertices,'co',3)@matrix[:3,:3].T+matrix[:3,3]
        tri=read(m.loop_triangles,'vertices',3,'i')
        indices=read(m.loop_triangles,'loops',3,'i')
        uv=read(m.uv_layers.active.data,'uv',2)[indices]
        mats=read(m.loop_triangles,'material_index',1,'i').ravel()
        labels=[mat.name for mat in m.materials]
        if part=='Ivy':
            verts[:,0]-=12.165
            # Never let a stray shelf hanging inside the moving grille edge reach the gameplay throat.
            inside=abs(verts[:,1])<1.745
            verts[inside,2]=np.maximum(verts[inside,2],4.746)
            tags=[1 if 'grain' in label else 0 for label in labels]
        else:
            if 'Waterborne' in obj.name:
                verts[:,2]=-.317+(verts[:,2]-verts[:,2].min())
                tags=[7]*len(labels)
            else:
                tags=[6 if 'compact' in name else int(name[-1])+1 if 'leaf tone' in name else 0 for name in labels]
        P.append(verts);T.append(tri+base_index);UV.append(uv);ID.append(np.asarray(tags)[mats])
        base_index+=len(verts)
    emit(part,*[np.concatenate(seq) for seq in (P,T,UV,ID)])
def group(head):return next(c for c in bpy.data.collections if c.name.startswith(head+' ')).objects
ivy=[o for o in [*group('03'),*group('06')] if o.name.startswith('SM_HM_A22_') and
    11.45<o.location.x<12.12 and abs(o.location.y)<3.21 and o.location.z>3.8]
combine('Ivy',ivy)
# Preserve the authored fan edges, fold UVs and in-between leaves; the distant bed remains seed driven.
leaves=[o for o in group('07') if o.name.startswith('T3 litter |') and
    5.04<max(abs(o.location.x),abs(o.location.y))<9.34 and
    min(math.hypot(o.location.x-s*4.09,o.location.y+s*5.65) for s in (-1,1))>1.0]
floating=[o for o in group('10') if 'Waterborne' in o.name]
combine('Autumn',leaves+floating)
print('HM41 retained',len(ivy),len(leaves),len(floating),flush=True)
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
