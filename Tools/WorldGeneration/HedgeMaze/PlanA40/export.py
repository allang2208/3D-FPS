"""Convert approved PlanA39 geometry to local-metre modules. Water remains live in UE."""
import bpy, math, json, os
import numpy as np
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA40'
folder=src/'Meshes';folder.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(base/'PlanA39/HM39_T3_SunkenSpring.blend'),load_ui=False)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
dg=bpy.context.evaluated_depsgraph_get()
kit={}
# Albedo stored linearly as UV1.rg and UV2.r. UV2.g selects a surface profile.
palette={
'ash':(.164,.163,.145),'lintel':(.206,.197,.176),'chalk':(.306,.296,.265),'wet':(.115,.126,.115),
'block':(.158,.152,.134),'grey':(.145,.149,.143),'seam':(.042,.041,.037),'warm':(.188,.171,.142),
'ink':(.027,.066,.093),'smalt':(.046,.115,.156),'jade':(.063,.147,.141),'aqua':(.078,.196,.204),
'pearl':(.329,.297,.218),'biscuit':(.20,.17,.107),'indigo':(.02,.042,.065),'Sunken patinated brass':(.166,.111,.047),
'Calibrated antique brass':(.321,.181,.059),'Deep brass':(.141,.084,.031),'Polished lip':(.484,.299,.128),
'Patinated bearing':(.127,.082,.033),'Rain-washed verdigris':(.051,.149,.115),
'reed':(.057,.115,.032),'olive':(.125,.166,.035),'bluegreen':(.045,.13,.076),'straw':(.26,.138,.032),
'ivory':(.733,.735,.684),'bluewhite':(.577,.636,.644),'honey':(.693,.368,.037),
'Microbubbles':(.81,.87,.93),'Clearwater • falls':(.096,.196,.241)}
def profile(label,part):
    if 'leaf tone' in label or 'dry leaves' in label:return (.232,.116,.043,3.)
    if 'Garden /' in label:return (.051,.123,.027,3.)
    key=next((k for k in sorted(palette,key=len,reverse=True) if label.endswith(k)),None)
    if key is None:raise ValueError(label)
    style=0
    if 'brass' in label or key in ['Polished lip','Patinated bearing']:style=1
    if key=='Rain-washed verdigris':style=2
    if key in ['reed','olive','bluegreen','straw','ivory','bluewhite','honey']:style=3
    if key=='Microbubbles':style=4
    if 'falls' in key:style=5
    if part=='Rose' and not style:style=6
    return (*palette[key],float(style))
def emit(part,p,t,uv,pr,smooth):
    name='SM_HM_A40_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.array(p,'f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.array(t,'i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.array(smooth,dtype=np.bool_))
    me.update(calc_edges=True)
    for key,q in [('UVMap',uv),('Tint',pr[:,:2]),('Profile',pr[:,2:])]:
        q=np.asarray(q,dtype='f').reshape(-1,2).copy()
        q[:,1]=1.-q[:,1]
        me.uv_layers.new(name=key).data.foreach_set('uv',q.ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.new('Spring_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    kit['spring_'+part.lower()]=dict(name=name,triangles=len(t),min=p.min(axis=0).tolist(),max=p.max(axis=0).tolist())
    print(part,len(t),flush=True)
def flatten(part,objects):
    P=[];T=[];UV=[];PR=[];S=[];offset=0
    for obj in objects:
        ev=obj.evaluated_get(dg)
        me=ev.to_mesh();me.transform(ev.matrix_world);me.calc_loop_triangles()
        p=np.empty(3*len(me.vertices),'f');me.vertices.foreach_get('co',p);p=p.reshape(-1,3)
        n=len(me.loop_triangles)
        t=np.empty(3*n,'i');me.loop_triangles.foreach_get('vertices',t)
        m=np.empty(n,'i');me.loop_triangles.foreach_get('material_index',m)
        smooth=np.empty(n,np.bool_);me.loop_triangles.foreach_get('use_smooth',smooth)
        profiles=np.array([profile(mat.name,part) for mat in me.materials],'f')
        P.append(p);T.append(t.reshape(-1,3)+offset);S.append(smooth);offset+=len(p)
        PR.append(np.repeat(profiles[m],3,axis=0))
        # Project at physical scale after all bevels and transforms have been evaluated.
        nor=np.empty(n*3,'f');me.loop_triangles.foreach_get('normal',nor)
        major=np.repeat(np.abs(nor.reshape(-1,3)).argmax(axis=1),3)
        co=p[t]
        uv=np.empty((len(co),2),'f')
        for k,axes in enumerate(([1,2],[0,2],[0,1])):
            sel=major==k;uv[sel]=co[sel][:,axes]/1.38
        UV.append(uv)
        ev.to_mesh_clear()
    emit(part,*[np.concatenate(g) for g in (P,T,UV,PR,S)])
def group(n):return next(c for c in bpy.data.collections if c.name.startswith(n+' ')).objects
flatten('Steps',[o for o in group('02') if 'V6 chipped' not in o.name])
flatten('Font',group('01'))
flatten('Rose',group('08'))
flatten('Bank',[o for o in group('10') if 'Waterborne' not in o.name]+[o for o in group('07') if o.name.startswith('T3 | Windblown') and max(abs(o.location.x),abs(o.location.y))<=4.99])
flatten('Flow',[o for o in group('09') if 'Upwelling' in o.name])
# Keep only horizontal, upward-facing grids. UE SingleLayerWater reads the real opaque floor.
for key,res,r in [('Pool',160,3.80),('Bowl',56,.988)]:
    t=np.linspace(-r,r,res+1,dtype='f')
    x,y=np.meshgrid(t,t)
    if key=='Bowl':
        divisor=np.maximum(1.,(abs(x)+abs(y))/np.maximum(np.maximum(abs(x),abs(y)),.00001)/math.sqrt(2.))
        x=x/divisor;y=y/divisor
    p=np.stack((x.ravel(),y.ravel(),np.zeros(x.size)),axis=1)
    a=np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
    tri=np.stack([a,a+1,a+res+2,a,a+res+2,a+res+1],axis=1).reshape(-1,3)
    emit(key,p,tri,p[tri.ravel(),:2]/(r*2)+.5,np.zeros((tri.size,4)),np.ones(len(tri)))
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
