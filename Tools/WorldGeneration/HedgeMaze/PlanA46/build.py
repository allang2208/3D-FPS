"""V46 coplanar wall kit, dimensions in metres. The door is authored in its solved local frame."""
import bmesh,bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA46'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(base/'PlanA39/HM39_T3_SunkenSpring.blend'),load_ui=False)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A46_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.asarray(t,dtype='i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_));me.update(calc_edges=True)
    tags=ids if np.ndim(ids)==2 else np.stack((np.repeat(ids,3),np.zeros(t.size)),1)
    for key,arr in [('UVMap',uv),('Organ',tags)]:
        me.uv_layers.new(name=key).data.foreach_set('uv',np.asarray(arr,dtype='f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    if not part.startswith(('Spray','Crown')):
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for e in bm.edges:
            if len(e.link_faces)==2:e.smooth=e.calc_face_angle(0.)<.86
        bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    if '_L' not in part:pieces.append(ob)
    me.materials.append(bpy.data.materials.new('Spring_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    if '_L' not in part:kit[asset_key]=dict(name=name,triangles=len(t),lods=[])
    else:kit[asset_key]['lods'].append(dict(file=name+'.fbx',triangles=len(t)))
    print('HM46 exported',part,len(t),flush=True)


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
    asset_key=key
    p=np.array(V)
    tri=np.array(T,dtype='i')
    xyz=p[tri]
    # Pin both sides at a joint. The geometric shell itself never varies in depth.
    x,y,z=p.T
    pin=np.clip(np.minimum(z,Z1-z)/.28,0.,1.)
    if part in ('Run','Course'):
        pin*=np.clip((1.6-abs(y))/.22,0.,1.)*np.clip(-x/.11,0.,1.)
        if part=='Course':pin*=np.clip((3.2-z)/.25,0.,1.)
    elif part=='Return':
        pin*=np.clip((.8-abs(x))/.18,0.,1.)*np.clip(-y/.11,0.,1.)*np.clip((3.2-z)/.26,0.,1.)
    elif part in ('Open','Closed','Dock'):
        pin*=np.clip((3.20-abs(y))/.23,0.,1.)*np.clip((2.-x)/.23,0.,1.)
        pin*=np.clip((z-5.4)/.28,0.,1.) if part=='Closed' else np.zeros(len(p))
    else:pin*=0.
    ids=np.stack([pin[tri.ravel()],np.zeros(tri.size)],axis=1)
    axis=np.argmax(abs(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])),axis=1)
    uv=np.empty((len(tri),3,2),'f')
    for i,axes in enumerate(([1,2],[0,2],[0,1])):
        uv[axis==i]=xyz[axis==i][:,:,axes]*.42
    p[:,1]*=-1.
    emit(part,p,tri,uv,ids)

def band(part,key,path,h0,h1,levels):
    begin()
    def ring(z,side):return [(q[side][0],q[side][1],z) for q in path]
    for j in (0,1):
        patch([ring(z,j) for z in np.linspace(h0,h1,levels+1)])
        patch([ring((h0,h1)[j],side) for side in (0,1)])
    for i in (0,-1):
        patch([[(x,y,z) for x,y in path[i]] for z in np.linspace(h0,h1,levels+1)])
    finish(part,key)

# Width matches the solver. Nominal face is always -15.7 cm; the rigid core is recessed.
for part,key,h in [('Run','wall_run46',9.60),('Course','wall_clad_a',3.20)]:
    band(part,key,[((-.157,y),(.104,y)) for y in np.linspace(-1.6,1.6,17)],0.,h,round(h/.2))
band('Return','wall_end_160',[((x,-.157),(x,.105)) for x in np.linspace(-.8,.8,9)],0.,3.20,16)
band('Cap','wall_top_320',[((-.8,y),(.8,y)) for y in (-1.6,1.6)],-.126,-.007,1)
band('Inside','wall_inside46',[((-.24+.083*cos(t),-.24+.083*sin(t)),(-.24+.344*cos(t),-.24+.344*sin(t))) for t in np.linspace(0.,pi*.5,7)],0.,9.6,12)
band('Outside','wall_outside46',[((-.157*cos(t),.157*sin(t)),(0.,0.)) for t in np.linspace(0.,pi*.5,9)],0.,9.6,12)

# An open arch needs only a low pier infill. Above the stone cap the side
# blends into the tangent of the corridor. No post-sized bulge on the wall.
for dock in (False,True):
    begin()
    def profile(z):
        t=min(1.,max(0.,(z-3.38)/.87));t=t*t*(3.-2.*t)
        end=.80 if dock else 2.
        y1=2.493 if dock else 3.043
        bottom=[(-.157,3.2),(-.157,2.826),(-.157,2.62),(-.152,2.59),(-.134,2.568),(-.10,2.55),
                (.09,2.55),(.34,2.55),(.44,2.55),(.48,2.566),(.523,2.602),(.56,2.76),(.60,2.937),(.632,3.01),(.68,3.043),(end,y1)]
        if dock:
            bottom=bottom[:8]+[(.365,2.55),(.39,2.547),(.411,2.54),(.442,2.52),(.47,2.50),(.49,2.493),(.55,2.493),(.8,2.493)]
        top=[(-.157*cos(a),3.2-.157*sin(a)) for a in np.linspace(0.,pi/2,6)]
        for i in range(6,16):
            v=(i-5)/10.
            top.append((v*end,3.043+(y1-3.043)*v))
        return [((1.-t)*x+t*u,(1.-t)*y+t*v) for (x,y),(u,v) in zip(bottom,top)]
    wing_levels=[Z0,0.,1.7,3.38,*np.linspace(3.38,4.25,14)[1:],6.,8.,Z1]
    for s in (-1,1):
        def outer(z):return [(x,y*s,z) for x,y in profile(z)]
        # Complete the section behind the outward face so the back is never visible in oblique views.
        def hidden(z):return [(x,(3.2+.12*sin(pi*k/15.))*s,z) for k,x in enumerate(np.linspace(.104,.80 if dock else 2.,16))]
        for fn in [outer,hidden]:patch([fn(z) for z in wing_levels])
        for z in [Z0,Z1]:patch([outer(z),hidden(z)])
        for i in (0,-1):patch([[outer(z)[i],hidden(z)[i]] for z in wing_levels])
    finish('Dock' if dock else 'Open','wall_dock46' if dock else 'wall_open46')

# The two enclosed courts keep the original opening curve and grille clearance.
J=2.45
def h0(y):return float(arch(min(abs(y),J)))-.011
def front(y,t,back):
    u=abs(y);sign=1 if y>=0 else -1
    # Front and rear contours roll out of the aperture by 6 cm.
    lip=.06*(1.-min(1.,max(0.,(u-J)/.37)))**2
    yy=y+sign*lip*min(1.,u/J)
    zz=h0(y)+.062
    z=Z0+(zz-Z0)*(t+1.) if t<0 else zz+(Z1-zz)*t
    d=0.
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
for open_top in (False,):
    begin()
    upper=np.linspace(0.,1.,29)
    legs=np.linspace(-1.,0.,19)
    heights=[*legs[:-1],*upper]
    if not open_top:
        ys=np.linspace(-J,J,67)
        for back in (0,1):
            patch([[front(y,t,back) for y in ys] for t in upper])
        patch([[inner(y,0.,i) for y in ys] for i in range(8)])
        patch([[front(y,1.,back) for y in ys] for back in (0,1)])
    for sign in (1,-1):
        wing=sign*np.linspace(J,3.20,13)
        for back in (0,1):
            patch([[front(y,t,back) for y in wing] for t in heights])
        patch([[inner(sign*J,t,i) for i in range(8)] for t in legs])
        # Split the bottom face at the same stations as the rounded doorway.
        def underside(y,i):
            a=front(y,-1.,False);b=front(y,-1.,True)
            if i==0:return a
            if i==7:return b
            if abs(abs(y)-J)<.00001:return inner(sign*J,-1.,i)
            return tuple(np.asarray(a)+(np.asarray(b)-np.asarray(a))*i/7.)
        patch([[underside(y,i) for i in range(8)] for y in wing])
        patch([[front(y,1.,s) for y in wing] for s in (0,1)])
        # Split the end cap at exactly the same steps as the sill.
        def station(t,i):
            return np.asarray(front(sign*3.2,t,0))*(1.-i/7.)+np.asarray(front(sign*3.2,t,1))*i/7.
        patch([[station(t,i) for i in range(8)] for t in heights[:-1]])
        last=[idx(station(heights[-2],i)) for i in range(8)]
        a,b=[idx(front(sign*3.2,1.,s)) for s in (0,1)]
        T.extend((a,x,y) for x,y in zip(last,last[1:]))
        T.append((a,last[-1],b))

    finish('Closed','wall_closed46')

exec(compile((here/'leaves.py').read_text(encoding='utf8'),str(here/'leaves.py'),'exec'),globals())
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
