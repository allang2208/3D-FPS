"""Build reusable hedge faces and contiguous drapes from the approved T3 garden."""
import bmesh,bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA44'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(base/'PlanA39/HM39_T3_SunkenSpring.blend'),load_ui=False)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A44_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.asarray(t,dtype='i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_));me.update(calc_edges=True)
    tags=np.stack((np.repeat(ids,3),np.zeros(t.size)),1)
    for key,arr in [('UVMap',uv),('Organ',tags)]:
        me.uv_layers.new(name=key).data.foreach_set('uv',np.asarray(arr,dtype='f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    if part in ['Run','Elbow','Portal','OpenJamb']:
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for e in bm.edges:
            if len(e.link_faces)==2:e.smooth=e.calc_face_angle(0.)<.86
        bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    pieces.append(ob)
    me.materials.append(bpy.data.materials.new('Spring_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    kit[asset_key]=dict(name=name,triangles=len(t),min=p.min(axis=0).tolist(),max=p.max(axis=0).tolist())
    print('HM44 exported',part,kit[asset_key]['triangles'],flush=True)


pieces=[]
exec((here.parent/'PlanA37/section.py').read_text(encoding='utf8'))
from math import sin,cos,pi,sqrt
Z0=-.055
Z1=9.60
# End stations are exact and never displaced by leaf noise. Construct in UE
# local metres, then reverse Y in FBX space for the asymmetric corner.
def begin():
    global V,T,indices
    V=[];T=[];indices={}
def idx(point):
    k=tuple(round(float(x),6) for x in point)
    if k not in indices:
        indices[k]=len(V);V.append(point)
    return indices[k]
def patch(rows):
    last=None
    for ps in rows:
        row=[idx(p) for p in ps]
        if last:
            for a,b,c,d in zip(last,last[1:],row[1:],row):
                for tri in [(a,b,c),(a,c,d)]:
                    if len(set(tri))==3:T.append(tri)
        last=row
def finish(part,key):
    global asset_key
    asset_key='spring_'+key+'44'
    p=np.array(V);p[:,1]*=-1.
    tri=np.array(T,dtype='i')
    xyz=p[tri]
    axis=np.argmax(abs(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])),axis=1)
    uv=np.empty((len(tri),3,2),'f')
    for i,axes in enumerate(([1,2],[0,2],[0,1])):
        uv[axis==i]=xyz[axis==i][:,:,axes]*.21
    emit(part,p,tri,uv,np.zeros(len(tri)))
def grain(s,z):
    return .051*sin(s*1.94+z*.62)+.027*cos(z*3.71-s*.83)+.016*sin(s*11.7+z*8.1)
# A curved solid return from the end of one wall to the beginning of the
# next. Match front, rear and sill vertices of the 3.20 m straight module.
for turn in (False,True):
    begin()
    def surface(t,h,rear):
        z=Z0+(Z1-Z0)*h
        wave=grain(t*3.2,z)*(sin(pi*t)**2)*(.46 if turn else 1.)
        if not turn:return (.104 if rear else -.157+wave,3.2*t-1.6,z)
        r=.624 if rear else .363-wave
        return (-.52+r*cos(t*pi*.5),-.52+r*sin(t*pi*.5),z)
    ts=np.linspace(0.,1.,13 if turn else 37);hs=np.linspace(0.,1.,81)
    for face in (0,1):
        patch([[surface(t,h,face) for t in ts] for h in hs])
        patch([[surface(t,face,side) for t in ts] for side in (0,1)])
    # Terminate the facing in the opaque core. Adjacent pieces share the
    # leading seam. There is no second visible end plate on that boundary.
    for t in (0,1):
        patch([[surface(t,h,side) for side in (0,1)] for h in hs])
    finish('Elbow' if turn else 'Run','turn' if turn else 'run')
# Portal: a continuous front and back, curved corridor corners, doorway
# reveals, rolled soffit and covered shoulders. Keep V37 gameplay clearance.
J=2.45
def h0(y):return float(arch(min(abs(y),J)))-.011
def front(y,t,back):
    u=abs(y);sign=1 if y>=0 else -1
    # Front and rear contours roll out of the aperture by 6 cm.
    lip=.06*(1.-min(1.,max(0.,(u-J)/.37)))**2
    yy=y+sign*lip*min(1.,u/J)
    zz=h0(y)+.062
    z=Z0+(zz-Z0)*(t+1.) if t<0 else zz+(Z1-zz)*t
    d=grain(y,z)*min(1.,max(0.,(3.2-u)/.28))**2*min(1.,abs(u-J)/.29+max(0.,t)*4.)**2
    if u<J:d*=min(1.,t*6.)
    if back and u>J:
        v=(u-J)/.75
        if v>.5:
            f=(v-.5)*pi
            return (1.757+.243*(1.-cos(f)),sign*(2.80+.243*sin(f)),z)
        yy=sign*(2.51+.29*v*2.)
        d*=sin(2.*pi*v)**2
    return ((1.757-d) if back else (-.157+d),yy,z)
def inner(y,t,step):
    raw=front(y,t,False)
    # Section 0 and 7 use the exact front and rear boundaries.
    if step==0:return raw
    if step==7:return front(y,t,True)
    x,roll=[(-.149,.50),(-.12,.14),(-.076,0.),(1.676,0.),(1.72,.14),(1.749,.50)][step-1]
    z=h0(y)
    if t<0:z=Z0+(z-Z0)*(t+1.)
    return (x,y+(raw[1]-y)*roll,z+(raw[2]-z)*roll)
for open_top in (False,True):
    begin()
    upper=np.linspace(0.,1.,57)
    legs=np.linspace(-1.,0.,33)
    heights=[*legs[:-1],*upper]
    if not open_top:
        ys=np.linspace(-J,J,99)
        for back in (0,1):
            patch([[front(y,t,back) for y in ys] for t in upper])
        patch([[inner(y,0.,i) for y in ys] for i in range(8)])
        patch([[front(y,1.,back) for y in ys] for back in (0,1)])
    for sign in (1,-1):
        wing=sign*np.linspace(J,3.20,17)
        for back in (0,1):
            patch([[front(y,t,back) for y in wing] for t in heights])
        patch([[inner(sign*J,t,i) for i in range(8)] for t in legs])
        if open_top:
            def open_edge(t,k):
                a=np.array(inner(sign*J,0.,k))
                b=np.array(front(sign*J,1.,0))*(1.-k/7.)+np.array(front(sign*J,1.,1))*k/7.
                if k==0 or k==7:return front(sign*J,t,k==7)
                return a*(1.-t)+b*t
            patch([[open_edge(t,k) for k in range(8)] for t in upper])
        # Split the bottom face at the same stations as the rounded doorway.
        def underside(y,i):
            a=front(y,-1.,False);b=front(y,-1.,True)
            if i==0:return a
            if i==7:return b
            if abs(abs(y)-J)<.00001:return inner(sign*J,-1.,i)
            return tuple(np.asarray(a)+(np.asarray(b)-np.asarray(a))*i/7.)
        patch([[underside(y,i) for i in range(8)] for y in wing])
        if open_top:
            patch([[np.asarray(front(y,1.,0))*(1.-i/7.)+np.asarray(front(y,1.,1))*i/7. for y in wing] for i in range(8)])
        else:
            patch([[front(y,1.,s) for y in wing] for s in (0,1)])
        # Split the end cap at exactly the same steps as the sill.
        def station(t,i):
            return np.asarray(front(sign*3.2,t,0))*(1.-i/7.)+np.asarray(front(sign*3.2,t,1))*i/7.
        patch([[station(t,i) for i in range(8)] for t in heights[:-1]])
        if open_top:
            patch([[station(t,i) for i in range(8)] for t in heights[-2:]])
        else:
            last=[idx(station(heights[-2],i)) for i in range(8)]
            a,b=[idx(front(sign*3.2,1.,s)) for s in (0,1)]
            T.extend((a,x,y) for x,y in zip(last,last[1:]))
            T.append((a,last[-1],b))
    finish('OpenJamb' if open_top else 'Portal','open' if open_top else 'portal')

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

def append(v,t,uv,tags):
    global offset
    P.append(v);T.append(t+offset);UV.append(uv);ID.append(tags)
    offset+=len(v)
def reset():
    global P,T,UV,ID,offset
    P=[];T=[];UV=[];ID=[];offset=0
def assembly(part):
    emit(part,*[np.concatenate(k) for k in (P,T,UV,ID)])
# Directly take complete Cascade/Shelf islands, folded laminae and curved
# shoots from V39. No plane sprites, random triangle cuts or per-leaf rotation.
clusters=[
 [('CascadeB',-.31,.04,.98,1.32),('CascadeA',.63,-.31,.75,.91),
  ('ShelfB',-.29,-.83,1.28,1.16),('ShelfA',-.54,-2.13,.8,1.24),('ShelfB',.72,-1.52,.77,.82)],
 [('CascadeA',.48,.03,.91,1.41),('CascadeB',-.69,-.12,.66,1.03),
  ('ShelfA',.42,-.71,1.38,.88),('ShelfB',-.43,-1.67,.9,1.17),('ShelfA',.66,-2.52,.72,.86)],
 [('CascadeA',-.04,.04,.89,.77),('ShelfB',-.25,-.76,1.22,.98),('ShelfA',.63,-1.26,.73,.87)]]
for j,items in enumerate(clusters):
    reset()
    for i,(role,y,z,width,drop) in enumerate(items):
        v,t,uv,tags=donor(role);p=v.copy()
        p[:,0]=v[:,0]*(.96+.032*i)-.02*i
        p[:,1]=v[:,1]*width+y
        p[:,2]=v[:,2]*drop+z
        append(p,t,uv,tags)
    asset_key='spring_drape44_'+'abc'[j]
    assembly('Drape'+'ABC'[j])
# Two interleaved rows, with full branches on slightly different phases.
# The front band is about 2.84 m wide on a 3.20 m meter bay. Reserve gaps
# between tips rather than producing a rigid horizontal bar.
for j in range(2):
    reset()
    for i,(cx,cy,width,high) in enumerate([(-.104,-.085,2.84,.408),(.178,.135,2.62,.482),(.42,-.33,2.01,.324)]):
        v,t,uv,tags=donor('Crest'+'AB'[(j+i)%2]);p=v.copy()
        p[:,0]=cx+v[:,0]*(.78-.06*i)
        p[:,1]=cy*(-1 if j else 1)+(v[:,1]-(v[:,1].min()+v[:,1].max())*.5)*width/np.ptp(v[:,1])
        p[:,2]=v[:,2]*high/v[:,2].max()
        p[:,2]*=.88+.11*np.sin(3.59*p[:,1]+1.8*j+2.64*i)
        append(p,t,uv,tags)
    asset_key='spring_crown44_'+'ab'[j]
    assembly('Crown'+'AB'[j])
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')

# Deliver reusable parts and an editable assembly, separate from the UE preview.
library=bpy.data.scenes.new('V44 | Spring wall')
library.unit_settings.system='METRIC'
library.render.engine='CYCLES'
library.world=scene.world
models=bpy.data.collections.new('01 | Local modules');library.collection.children.link(models)
sample=bpy.data.collections.new('02 | Door and inside corners');library.collection.children.link(sample)
models.hide_render=True;models.hide_viewport=True
green=next(m for m in bpy.data.materials if m.name.endswith('Dense clipped yew'))
leaf=next(m for m in bpy.data.materials if m.name.endswith('Garden / leaf'))
wood=next(m for m in bpy.data.materials if m.name.endswith('twisted grain'))
objects={}
for ob in pieces:
    models.objects.link(ob);key=ob.name.split('A44_')[1];objects[key]=ob
    me=ob.data;me.materials.clear()
    if key.startswith(('Drape','Crown')):
        me.materials.append(leaf);me.materials.append(wood)
        for f in me.polygons:f.material_index=int(me.uv_layers[1].data[f.loop_start].uv.x>.5)
    else:me.materials.append(green)
def place(key,p,yaw=0,span=3.2):
    copy=objects[key].copy();sample.objects.link(copy);copy.location=p
    copy.rotation_euler.z=yaw;copy.scale.y=span/3.2
place('Portal',(0,0,0))
for s in (-1,1):
    place('Run',(0,s*4.54,0),0,2.68)
    place('Elbow',(0,s*6.4,0),0 if s<0 else pi/2)
    place('Run',(-2.12,s*6.4,0),s*pi/2)
    place('Run',(2.60,s*3.2,0),s*pi/2,1.2)
    place('DrapeA' if s>0 else 'DrapeB',(-.22,s*4.54,9.48),0,2.68)
    place('CrownB' if s>0 else 'CrownA',(0,s*4.54,9.57),0,2.68)
    place('CrownA' if s>0 else 'CrownB',(0,s*1.6,9.57))
    place('DrapeC',(-2.12,s*6.18,9.48),s*pi/2)
    place('CrownA',(-2.12,s*6.4,9.57),s*pi/2)
for item in scene.objects:
    if item.location.x<11.4 or abs(item.location.y)>3.23:continue
    if item.name.startswith(('SM_HM_V11_BotanicalVineArch','A22 | Gothic gate pillar','Normandy | Door lantern','V8 | Scroll bracket')) or (item.name.startswith('SM_HM_A22_') and item.location.z>3.8):
        copy=item.copy();sample.objects.link(copy);copy.location.x-=12.
bpy.ops.file.pack_all()
bpy.data.libraries.write(str(src/'HM44_SpringWall.blend'),{library},compress=True,fake_user=True)
