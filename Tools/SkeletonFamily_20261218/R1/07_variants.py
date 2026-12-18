"""Bake per-gun meshes in their native game frames, retaining old adapter/neck where applicable."""
from pathlib import Path
import numpy as np,json,sys,bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
t=Path(__file__).resolve().parent;sys.path.insert(0,str(t))
from layouts import specs,variant,package
w=t.parents[2]/'Work'/t.parent.name/t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
frames=json.loads((w/'frames.json').read_text())
args=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=str(prod/'SK_Frame_R3.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
src=sorted([o for o in scene.objects if o.name.startswith('SKT_')],key=lambda o:o.name)
assert len(src)==8
for c in scene.collection.children:
 if c.name.startswith('GAME'):c.hide_viewport=False
for o in scene.objects:
 if o.type=='MESH':o.hide_set(True)
def project(raw,idx,row):
    label,family,x0,x1,width,top,bottom,slope,L,Z,rise=row
    # The earlier artist rig has its own root, not a normalized bounding box.
    a=(raw[:,1]-.065)*100.;h=(raw[:,2]-.0615)*100.;b=(raw[:,0]-.000688)*100.
    bend=np.clip((a-1.)/14,0,1)
    span=L*23.021
    if label=='SVCH':
        # Short visual family. Distribute length change over both rails, keep heel depth.
        x=np.interp(a,[-1.35,.24,1.6,12.52,23.03],[x0,x1,x1+1.17,span-9.73,span])
        dh=rise; b*=.95
    else:
        # The same toe and crown remain in their previous position. Only the front
        # cover and the blank part of the upper rail take up the difference.
        x=np.interp(a,[-1.35,.24,1.16,6.7,13.5,23.1],[x0,x1,x1+.89,6.7+max(0,x1-1.7)*.54,13.5,23.1])
        dh=0.
    if idx==1:
        # Distinguish the adapter from the concentric decorative end rings.
        vmask=np.clip((.95-a)/.72,0,1)
        # Alter the front waist without scaling all eight subassemblies.
        b=b*(1.+vmask*(width/1.612-1.))
        h=h*(1.+vmask*np.where(h>=0,top/2.1-1.,bottom/2.1-1.))
        x+=slope*h*np.clip((x1-x)/(x1-x0),0,1)
        if label=='BlackFalcon':
            # Cover the end face of the lower trim without touching the visible beam.
            h=np.where(h<0,h*(1.+.24*vmask),h)
    elif idx==2:
        if label=='BlackFalcon':
            # Retain clearance below the receiver-facing end of the lower rail.
            x=np.where(h < -1.13,np.interp(a,[3.64,4.8,14.3],[5.16,6.12,14.3]),x)
    if label in ('M870','Super90'):
        # Retained shotgun neck is sloped. Blend the measured cant into its carrier.
        b=b+.081-.0047*x
        h=h-.532+.0393*x
    if label=='A762':b-=.011
    return np.column_stack((x,b,h*Z+dh))
def mesh(name,q,faces,slot):
    me=bpy.data.meshes.new(name)
    me.from_pydata(q.tolist(),[],faces.tolist());me.update()
    mo=bpy.data.objects.new(name,me);scene.collection.objects.link(mo)
    me.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),bool));me.set_sharp_from_angle(angle=np.deg2rad(35))
    uv=me.uv_layers.new(name='UV0_Surface')
    v=q[faces]
    u=np.zeros((len(faces),3,2),'f')
    u[:,0,:]=(.1,.1);u[:,1,:]=(.9,.1);u[:,2,:]=(.1,.9)
    uv.data.foreach_set('uv',u.ravel())
    return mo
def extras(row):
    label,k,*_=row
    if label not in ('Super90','M870'):
        # Cosmetic collar under the opening on vented or tapering receiver skins.
        profiles={
         'A762Rail':[(.40,.71,.50),(.52,.80,.55),(1.94,.87,.67),(2.08,.91,.76),(2.32,.93,.88)],
         'HK416':[(-.56,.73,.57),(-.30,.93,.74),(.55,.93,.75),(.82,.96,.80)],
         'M4':[(-.22,1.07,1.07),(-.14,1.11,1.11),(.56,1.11,1.11),(.73,1.03,1.03)],
         'Saiga12K':[(.018,1.28,1.32),(.12,1.39,1.45),(.35,1.39,1.45),(.52,1.27,1.33),(2.49,1.28,1.33),(2.67,1.35,1.36),(3.07,1.35,1.36)]}
        if label not in profiles:return []
        rings=profiles[label]
        R,C=np.array(frames[k]['R']),np.array(frames[k]['C'])
        v=[];faces=[];N=48
        for x,half,high in rings:
            for u in np.linspace(0,np.pi*2,N,endpoint=False):
                a=np.cos(u);b=np.sin(u)
                power=.57 if label in ('Saiga12K','A762Rail') else 1.
                v.append([x,half*np.sign(a)*abs(a)**power,high*np.sign(b)*abs(b)**power])
        for i in range(len(rings)-1):
            for j in range(N):
                a=i*N+j;b=i*N+(j+1)%N
                faces.extend([[a,b,b+N],[a,b+N,a+N]])
        for offset,side in [(0,-1),(N*(len(rings)-1),1)]:
            center=len(v);v.append([v[offset][0],0.,0.])
            for j in range(N):
                f=[center,offset+j,offset+(j+1)%N]
                faces.append(f[::side])
        ob=mesh('ContinuousCollar',(np.asarray(v)@R+C)*[.01,-.01,.01],np.asarray(faces)[:,::-1],'M_SKF_NeckSteel')
        return [ob]
    d=np.load(w/'Donors'/(k+'.npz'));p,f,m=d['p'],d['f'],d['m']
    # Dedicated traditional neck surfaces remain in the authored coordinate system.
    out=[]
    for slot in frames[k]['connectors']:
        inds,ix=np.unique(f[m==slot].ravel(),return_inverse=True)
        verts=p[inds].copy()
        if label=='M870' and slot==4:verts[:,1]-=.049
        if label=='Super90' and slot==3:verts[:,1]-=.036
        ob=mesh('Neck_'+str(slot),verts*np.array([.01,-.01,.01]),ix.reshape(-1,3),
                'M_SKF_NeckPolymer' if label=='Super90' and slot==3 else 'M_SKF_NeckSteel')
        out.append(ob)
    return out
record={};target=prod/'Exports';target.mkdir(exist_ok=True)
for row in specs:
    label,family=row[:2]
    if args and label not in args:continue
    R,C=np.array(frames[family]['R']),np.array(frames[family]['C'])
    obs=[]
    for part in src:
        obj=part.copy();obj.data=part.data.copy();scene.collection.objects.link(obj)
        obj.name=label+'_'+part.name;ob_id=int(part.name[-2:])
        p=np.zeros((len(obj.data.vertices),3),'f')
        obj.data.vertices.foreach_get('co',p.ravel())
        q=project(p.astype(float),ob_id,row)
        v=(q@R+C)*[.01,-.01,.01]
        obj.data.vertices.foreach_set('co',np.ascontiguousarray(v,'f').ravel());obj.data.update()
        obj.hide_viewport=False;obj.hide_render=False;obj.hide_set(False)
        obs.append(obj)
    necks=extras(row)
    for ob in necks:
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.uv.smart_project(angle_limit=np.deg2rad(58),island_margin=.003,margin_method='FRACTION',scale_to_bounds=True)
        bpy.ops.object.mode_set(mode='OBJECT')
    obs+=necks
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0];bpy.context.view_layer.update()
    asset=package(label,family);name=asset.split('/')[-1]
    folder=target/label;folder.mkdir(exist_ok=True)
    fbx=folder/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
    verts=[];tris=[];groups=[]
    for o in obs:
        o.data.calc_loop_triangles()
        a=np.array([v.co[:] for v in o.data.vertices])*[100,-100,100]
        faces=np.array([f.vertices[:] for f in o.data.loop_triangles])
        groups.extend([o.name]*len(faces));tris.append(faces+sum(len(p) for p in verts));verts.append(a)
    np.savez_compressed(w/(label+'.npz'),p=np.concatenate(verts),f=np.concatenate(tris),g=groups)
    record[label]=dict(mesh=asset,frame=family,triangles=len(groups),file=fbx.relative_to(prod).as_posix())
    print(label,asset,len(groups),flush=True)
    for o in obs:bpy.data.objects.remove(o,do_unlink=True)
prior=prod/'profiles.json'
if args and prior.exists():record={**json.loads(prior.read_text()),**record}
prior.write_text(json.dumps(record,indent=2))
