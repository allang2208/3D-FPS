from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
"""Preserve all grip vertices below the mechanical crown. Fit both lips and the centre of the casting separately."""
from rails import *
def installed(p,k):
    return np.c_[.439-p[:,1],p[:,0]+(25 if k=='angled' else 5),p[:,2]-57.765]
def first(H,fun,lo,hi):
    def hits(d):return bool(H.overlap(tree(*fun(d))))
    if hits(lo) or not hits(hi):raise RuntimeError(('bracket',lo,hi,hits(lo),hits(hi)))
    for _ in range(18):
        c=(lo+hi)*.5
        if hits(c):hi=c
        else:lo=c
    return lo-.00033
def make(i,k):
    key=f'G{i}_'+k
    a.blank();a.mat=a.trim_material();a.collection=bpy.context.collection;a.pieces=[]
    v,t,ids=fixture(batch/'Inputs'/(k+'.bin'))
    base=installed(v,k);height=base[:,2]+57.765
    V,F=get(old/f"assembly_{i}___{k.replace('tactical_','')}.npz")
    near,b=clip(V,F,[-29,-108,-71],[28,82,-32]);H=tree(near,b)
    # Smooth extension of the existing ear tips. Screw shanks and the body have no displacement.
    u=((height-1.25)/2.84).clip(0.,1.)
    weight=u*u*(3.-2.*u)
    use=np.flatnonzero((weight[t]>0.).any(1))
    index,inv=np.unique(t[use].ravel(),return_inverse=True)
    def ears(mm):
        q=base[index].copy();q[:,2]+=mm*weight[index]
        return q,inv.reshape(-1,3)
    shift=first(H,ears,-.85,5.5)
    p=v.copy();p[:,2]+=weight*shift
    # Cast an integral, slightly bevelled bearing across the top of the grip.
    # Choose its height at the lowest rib. No movement of the palm-contact surface.
    y0=25. if k=='angled' else 5.
    mid={'prism':3.5,'angled':23.5}.get(k,5.)
    span={'prism':54.,'angled':54.,'tactical_vertical':48.8}.get(k,31.4)
    def cross(d):
        z=9.99
        return [(-.54,-z+.44),(-.16,-z),(d-.42,-z),(d,-z+.42),(d,z-.42),(d-.42,z),(0.,z),(-.54,z-.44)]
    zdata=np.load(w/f'gap_{i}_{k}.npz')
    co=zdata['Y'];zone=zdata['D'][:,abs(zdata['X']-.439)<10.04].min(1)
    knots=np.linspace(mid-span/2,mid+span/2,int(span/1.15)+2)
    curve=[]
    for y in knots:
        d=zone[abs(co-y)<1.26].min()
        curve.append((y-y0,cross(float(d))))
    a.form('Upper web • fitted',curve,1,.087,along=True)
    x,g,norm,uv=a.collect()
    R=np.array([[0.,1.,0.],[0,0,1],[1.,0.,0.]])
    x=x@R.T;norm=norm@R.T
    def centre(d):
        q=x.copy();q[q[:,2]>1.,2]+=d
        return installed(q,k),g
    rise=first(H,centre,-1.,1.3)
    x[x[:,2]>1.,2]+=rise
    if i==1:
        # The Eclipse crown follows a shallow transverse taper.
        x[x[:,2]>1.,2]-=x[x[:,2]>1.,1]*.0032
        fine=first(H,centre,-.3,.3)
        x[x[:,2]>1.,2]+=fine;rise+=fine
    data=dict(name=k,count=len(v),lip=shift,cast_rise=rise,upper_vertices=int(np.count_nonzero(weight)),faces=len(t))
    q=installed(p,k);u=installed(x,k)
    P=np.vstack((q,u));T=np.vstack((t,g+len(q)))
    whole=tree(V,F)
    data.update(overlaps=len(whole.overlap(tree(P,T))),landed=bool(whole.overlap(tree(P+[0.,0.,.001],T))),lip_contact=bool(whole.overlap(tree(q+[0.,0.,.001],t))),web_contact=bool(whole.overlap(tree(u+[0.,0.,.001],g))))
    print(key,shift,rise,data['overlaps'],data['lip_contact'],data['web_contact'],flush=True)
    if data['overlaps'] or not data['landed']:raise RuntimeError('Bad clearance '+key)
    np.savez(w/(key+'.npz'),p=P,f=T,split=len(t))
    write_mesh(src/(key+'.bin'),x,g,norm,uv)
    ids=np.flatnonzero(weight>0.)
    data['z_cm']=[[int(j),float(p[j,2]*.1)] for j in ids]
    # Blender X outwards, -Y forward. The reference grip retains its actual hand surface.
    casting=a.pieces[0];me=casting.data
    for vtx,z in zip(me.vertices,u):vtx.co=Vector(z*[.001,-.001,.001])
    me.update()
    m=bpy.data.meshes.new('Source grip');m.from_pydata((q*[.001,-.001,.001]).tolist(),[],t.tolist());m.update()
    ob=bpy.data.objects.new(k+' • original with new lip profile',m);a.collection.objects.link(ob)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            z=area.spaces.active;z.clip_start=.00002;z.clip_end=16.
            z.region_3d.view_distance=.123;z.region_3d.view_rotation=Vector((-.86,-.3,-.58)).to_track_quat('-Z','Y')
            z.region_3d.view_location=(0,-mid*.001,-.068);z.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(src/(key+'.blend')),compress=True,relative_remap=True)
    return data
if __name__=='__main__':
    records={}
    for i in (1,2):
        for k in handles:
            records[f'G{i}_'+k]=make(i,k)
            (src/'grips.json').write_text(json.dumps(records,indent=2))
