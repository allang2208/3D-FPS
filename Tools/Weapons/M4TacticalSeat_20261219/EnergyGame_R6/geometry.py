"""R5 to R6 retopology. Outer hard surface forms retain construction profiles. Small relief becomes projection sources."""
import sys, bpy, bmesh,json, numpy as np
from pathlib import Path
from mathutils import Vector
from math import pi,cos,sin
dst,tmp=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:2])
src=dst.parent/'EnergyFinish_R5'
def op(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    return bpy.context.scene
sc=op(src/'M4_Energy_Finish_R5.blend')
groups=json.loads(sc['mapset'])
def read(seq,attr,n,dtype='f'):
    r=np.empty(len(seq)*n,dtype);seq.foreach_get(attr,r);return r.reshape(-1,n)
def unit(x):return x/np.maximum(1.e-12,np.linalg.norm(x,axis=-1,keepdims=True))
def field(ob,me):
    me.calc_loop_triangles()
    M=np.array(ob.matrix_world)
    p=(read(me.vertices,'co',3)@M[:3,:3].T+M[:3,3])*1000.
    n=read(me.corner_normals,'vector',3)
    f=read(me.loop_triangles,'vertices',3,'i')
    lid=read(me.loop_triangles,'loops',3,'i')
    return p,f,n[lid],lid
high={};formed={};hi_order=['Guard','Receiver','Emitter']
for group,cols in groups.items():
    for col in cols:
        for ob in bpy.data.collections[col].all_objects:
            me=ob.data;p,f,n,l=field(ob,me)
            high[ob.name]=(p[f],n,read(me.uv_layers['UV0'].data,'uv',2)[l],hi_order.index(group))
            if ob.name.startswith(('EA cell • vertical window plate','EA • graphite optical gasket','EA • lamp contact')):
                formed[ob.name]=(p,f,n)
np.savez(tmp/'high.npz',p=np.vstack([h[0] for h in high.values()]).astype('f'),n=np.vstack([h[1] for h in high.values()]).astype('f'),uv=np.vstack([h[2] for h in high.values()]).astype('f'),m=np.concatenate([np.full(len(h[0]),h[3],'i') for h in high.values()]),oi=np.concatenate([np.full(len(h[0]),i,'i') for i,h in enumerate(high.values())]),names=list(high))
print('R5 surfaces',len(high),flush=True)
sc=op(dst.parent/'EnergyFinish_R4'/'EA_R4_Construction.blend')
dg=bpy.context.evaluated_depsgraph_get()
# Profiles hidden in the relief bake. The contact discs and apertures remain modeled.
relief=('Index','Recessed driver','Crown • micro','Microknurl','Azimuth','Witness • copper','Escutcheon • trace','Slide • vents','Slide • trace','Shoulder • scribe','Torque registration','Datum •','Mid •','Inset • copper','Milled vent','Vane • copper','Vane • relief','Inner rake','Turned dark fillet','Iris • aperture','Shoulder engraving')
rotated={'Conductor • elastomer seat':(1,72,36),'Brushed copper':(1,96,48),'Insulation collar':(1,80,40),'Exchange jacket':(1,72,32),'Receiver • coupling':(1,72,32),'Extension boss':(1,72,36),'End ring':(1,72,36),'Ring / index':(1,72,28),'Reactor surround':(0,96,56),'Reactor occluder':(0,96,56),'Outer bearing':(0,96,56),'Copper trace':(0,96,56),'Rotor • seat':(0,88,48),'Rotor • kerf':(0,88,48),'Core • rim':(0,84,48),'Throat •':(0,96,48),'Optical • stand':(0,112,56),'Optical • backing':(0,96,48),'Iris • rim':(0,94,44),'Spool':(1,72,36),'Field concentrator':(1,88,48),'Winding':(1,88,48),'Return lip':(1,88,48),'Field / inner':(1,72,48),'Countersink':(0,96,32),'Fine copper':(0,96,32),'Closed socket':(0,80,28),'Turned bezel':(0,56,24),'Seat • shadow':(0,32,16),'Cap':(0,16,12),'Bezel •':(0,112,56)}
data={};tags=[]
def lathe(P,ax,k,n):
    grid=P.reshape(-1,k,3)
    other=[q for q in range(3) if q!=ax];center=grid[0].mean(0)
    # Recalculate a uniform ring even when circumference resolution changes.
    ang=np.arange(n)*2*np.pi/n
    out=grid.mean(axis=1)[:,None,:].repeat(n,axis=1)
    for i,osc in enumerate([np.cos(ang),np.sin(ang)]):
        a=other[i];out[:,:,a]+=np.ptp(grid[:,:,a],axis=1)[:,None]*.5*osc
    return out.reshape(-1,3)
def store(label,p,f,n,kind=None):
    cross=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
    good=np.linalg.norm(cross,axis=1)>1.e-6
    if not good.any():return
    f=f[good];n=n[good];g=unit(cross[good]);mask=(n*g[:,None]).sum(2)<.29
    n=np.where(mask[:,:,None],g[:,None],n)
    ids,fi=np.unique(f,return_inverse=True);data[label]=(p[ids],fi.reshape(-1,3),unit(n),kind)
def radial(ob,P,ax,k,n):
    if len(P)%k:return False
    h=len(P)//k
    if h<2:return False
    p=lathe(P,ax,k,n)
    iscap=any(len(poly.vertices)>6 for poly in ob.data.polygons)
    if ob.name.startswith('Seat • shadow'):
        p[-n:,0]+=np.sign(p[:,0].mean())*np.ptp(p[:,1])*.023
    f=[]
    for i in range(h-1 if iscap else h):
        a=i*n;b=((i+1)%h)*n
        for j in range(n):
            t=(j+1)%n;f.extend([[a+j,a+t,b+t],[a+j,b+t,b+j]])
    if iscap:
        a=(h-1)*n
        f.extend([[0,i+1,i] for i in range(1,n-1)])
        f.extend([[a,a+i,a+i+1] for i in range(1,n-1)])
    f=np.array(f,dtype='i')
    v=p[f]-p.mean(0);cn=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    if np.sum(cn*v[:,0])<0:f=f[:,::-1].copy();cn*=-1
    no=unit(cn)[:,None,:].repeat(3,axis=1)
    axis=np.eye(3)[ax]
    rad=unit(p-p.mean(0)-(p[:,ax]-p[:,ax].mean())[:,None]*axis)
    ring=2*n*(h-1 if iscap else h)
    g=no[:ring,0];r=rad[f[:ring]].mean(1)
    no[:ring]=unit((g@axis)[:,None,None]*axis+rad[f[:ring]]*((g*unit(r)).sum(1)[:,None,None]))
    store(ob.name,p,f,no,[ax,n,h,iscap])
    return True
for ob in sc.objects:
    for mod in ob.modifiers:
        if mod.type=='BEVEL':mod.segments=1;mod.miter_outer='MITER_SHARP'
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for name,(tri,hn,hu,group) in high.items():
    if name in formed:
        store(name,*formed[name]);continue
    if name.startswith(relief):continue
    ob=bpy.data.objects.get(name)
    if not ob:raise ValueError(name)
    me=ob.data;p,f,n,li=field(ob,me)
    spec=next((v for k,v in rotated.items() if name.startswith(k)),None)
    if spec and not name.startswith('Captive') and radial(ob,p,*spec):continue
    if name.startswith('Captive driver'):
        # Bake the six-lobe cut onto a slightly recessed steel disc in the R5 copper rim.
        pts=p[:192].copy();pts[96:,0]=p[:,0].min()+.065
        if radial(ob,pts,0,96,24):continue
    if name.startswith('Knurl • valley'):
        x=np.sign(p[:,0].mean());p[:,0]+=x*.074
        # Flat recessed landing under the diamond field.
    if name.startswith(('Titanium • vented','Titanium • swept','03 | Machined','01 | Root','Shoulder • deflector','Rear sweep','Upper • extruded','Lower • forged','Magazine well','Rear shoe','Ceramic nozzle','Buttress','Bow • dark','Drive • slider','Latch •','Band wrap','Port • lid','RH • six','Well • foot')):
        p,f,n,li=field(ob,ob.evaluated_get(dg).data)
    elif not name.startswith(('Flux • bridge','Bow • curved')):
        n=unit(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]))[:,None,:].repeat(3,1)
    store(name,p,f,n)
for key in ('Action','Front'):
    P=[];F=[];N=[];OI=[];info=[];offset=0
    for name,(p,f,n,kind) in data.items():
        if (high[name][3]==1)!=(key=='Action'):continue
        P.append(p);F.append(f+offset);N.append(n);OI.append(np.full(len(f),len(info),'i'))
        info.append((name,kind,offset));offset+=len(p)
    np.savez(tmp/(key+'_low.npz'),p=np.vstack(P).astype('f'),f=np.vstack(F).astype('i'),n=np.vstack(N).astype('f'),i=np.concatenate(OI))
    (tmp/(key+'.json')).write_text(json.dumps(info,ensure_ascii=False),encoding='utf8')
    print(key,offset,len(info),sum(map(len,F)),flush=True)
(tmp/'relief.json').write_text(json.dumps([n for n in high if n not in data],ensure_ascii=False),encoding='utf8')
