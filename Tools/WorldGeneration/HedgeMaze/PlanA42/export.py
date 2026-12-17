"""Build reusable hedge faces and contiguous drapes from the approved T3 garden."""
import bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA42'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(base/'PlanA39/HM39_T3_SunkenSpring.blend'),load_ui=False)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A42_'+part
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
    kit[asset_key]=dict(name=name,triangles=len(t),min=p.min(axis=0).tolist(),max=p.max(axis=0).tolist())
    print('HM42 exported',part,kit[asset_key]['triangles'],flush=True)

# A full height face for generated rooms. Courses also fit the fixed map's
# varying wall lengths and lintels. Meet on a common edge with zero residual slope.
def panel(part,width,height,phase,end=False):
    nx=round(width*10);nz=round(height*10)
    s,t=np.meshgrid(np.linspace(-1,1,nx+1),np.linspace(0,1,nz+1))
    y=s*width*.5;z=t*height
    w=np.clip((1.-abs(s))*5.,0.,1.)
    if height<5.:w*=np.clip(np.minimum(t,1.-t)*9.,0.,1.)
    rough=.041*np.cos(3.1*y+z+phase)+.034*np.sin(4.51*z-y)+.014*np.sin(15.9*y+12.6*z+phase)
    x=-.157+w*w*rough
    if end:
        p=np.stack((y,x,z),axis=2).reshape(-1,3)
    else:p=np.stack((x,y,z),axis=2).reshape(-1,3)
    a=np.arange(y.size).reshape(y.shape)[:-1,:-1].ravel()
    tri=np.stack((a,a+nx+2,a+1,a,a+nx+1,a+nx+2),axis=1).reshape(-1,3)
    if end:tri=tri[:,::-1]
    uv=np.stack((y,-z),axis=2).reshape(-1,2)
    emit(part,p,tri,uv[tri.ravel()]*.42,np.zeros(len(tri)))
for asset_key,name,w,h,phase,end in [
        ('wall_yew','Yew',3.20,9.60,.42,False),
        ('wall_clad_a','CourseA',3.20,3.20,.84,False),
        ('wall_clad_b','CourseB',3.20,3.20,3.68,False),
        ('wall_end_160','Return',1.60,3.20,.17,True)]:
    panel(name,w,h,phase,end)

def array(seq,key,n,dtype='f'):
    out=np.empty(len(seq)*n,dtype);seq.foreach_get(key,out)
    return out.reshape(-1,n)

def donor(role):
    ob=next(o for o in scene.objects if o.type=='MESH' and o.name.startswith('SM_HM_A22_'+role+'_L1'))
    me=ob.data;me.calc_loop_triangles()
    tags=[1 if 'grain' in slot.name else 0 for slot in me.materials]
    return (array(me.vertices,'co',3),array(me.loop_triangles,'vertices',3,'i'),
        array(me.uv_layers[0].data,'uv',2)[array(me.loop_triangles,'loops',3,'i')],
        np.asarray(tags)[array(me.loop_triangles,'material_index',1,'i').ravel()])
# Distinct silhouettes, never an unrooted scatter of disconnected cards. The
# outermost clusters have space between them, while the darker core stays dense.
recipes=[
 [('CascadeA',-.28,.02,.97,1.31,.01),('CascadeB',.42,-.16,.95,.90,-.09),
  ('ShelfA',-.20,-.81,1.31,1.05,.13),('ShelfB',.45,-1.84,.92,1.04,.10),('CrestB',-.04,.00,1.06,.87,0.)],
 [('CascadeB',.07,-.02,1.07,1.37,-.12),('ShelfB',.01,-.86,1.38,1.14,.08),
  ('ShelfA',.21,-2.15,.72,1.16,-.14),('CrestA',.40,.02,.72,.86,0.)],
 [('CascadeA',-.06,-.04,.92,.79,.11),('ShelfA',-.18,-.87,1.03,.90,.09),('CrestB',.13,.04,.89,.73,0.)],
 [('CascadeB',-.68,-.08,.71,.97,.12),('CascadeA',.57,-.03,.84,1.51,-.09),
  ('ShelfB',.34,-.84,1.21,1.,.10),('ShelfA',-.86,-1.75,.85,.98,.14),
  ('ShelfB',.73,-2.68,.62,.74,-.07),('CrestA',.06,.02,1.06,1.,.01)]]
for i,recipe in enumerate(recipes):
    asset_key='wall_curtain_'+str(i)
    P=[];T=[];UV=[];TAG=[];offset=0
    for j,(name,y,z,span,drop,lean) in enumerate(recipe):
        v,t,uv,tags=donor(name)
        p=v.copy()
        p[:,2]=v[:,2]*drop+z
        p[:,1]=v[:,1]*span+y+lean*v[:,2]
        p[:,0]=v[:,0]*(1.+.054*j)-.031*j+.051*np.cos(v[:,2]*2.4+y+v[:,1])
        # A slight turn across each spray keeps the long strands against the wall.
        p[:,0]+=.038*np.sin(p[:,1]*2.42+1.9*p[:,2]+i)
        P.append(p);T.append(t+offset);UV.append(uv);TAG.append(tags)
        offset+=len(v)
    emit('Curtain'+str(i),*[np.concatenate(a) for a in (P,T,UV,TAG)])
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
