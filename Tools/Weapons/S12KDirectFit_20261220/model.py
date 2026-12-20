"""S12K fitted meshes in WPN_root object space. Editable assembly and UE trim overlays."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
import r3 as a
from mathutils.bvhtree import BVHTree
from mathutils import Matrix,Vector
import bpy
def assembly(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    a.collection=c;a.pieces=[]
    return c
def reference(name,v,f,rgb):
    ii,inv=np.unique(f.reshape(-1),return_inverse=True)
    x=bpy.data.meshes.new(name);x.from_pydata((v[ii]*[.001,-.001,.001]).tolist(),[],inv.reshape(-1,3)[:,::-1].tolist())
    m=bpy.data.materials.new(name+' proxy');m.diffuse_color=(*rgb,1.)
    x.materials.append(m);ob=bpy.data.objects.new(name,x)
    a.collection.objects.link(ob)
def orient(rot,pos,idx=0):
    flip=np.diag([1.,-1.,1.])
    tr=Matrix((flip@rot@flip).tolist()).to_4x4()
    tr.translation=(flip@pos*.001).tolist()
    for obj in a.pieces[idx:]:
        obj.data.transform(tr);obj.data.update()
def seat_fit(shell,normal,direction):
    # Solve one low, even seam for the contact face. No change to the handguard.
    v,t,_,_=a.collect()
    r,s=shell
    bounds=(v.min(0)-3,v.max(0)+3)
    bb=r[s]
    mask=((bb.max(1)>=bounds[0])&(bb.min(1)<=bounds[1])).all(1)
    ii,ff=np.unique(s[mask].ravel(),return_inverse=True)
    hull=BVHTree.FromPolygons(r[ii].tolist(),ff.reshape(-1,3).tolist(),all_triangles=True)
    vec=np.eye(3)[normal]*direction
    def touches(x):
        return bool(hull.overlap(BVHTree.FromPolygons((v+vec*x).tolist(),t.tolist(),all_triangles=True)))
    low=-1.5;high=1.5
    if touches(high) or not touches(low):raise RuntimeError('Fit envelope '+a.collection.name)
    for _ in range(13):
        mid=(low+high)/2.
        if touches(mid):low=mid
        else:high=mid
    offset=high+.012
    orient(np.eye(3),vec*offset)
    return offset
def side(k):
    kind=k[:2];side=1 if k[-1]=='1' else -1
    origin=np.array([.8+20.7*side,385.,46. if kind=='FL' else 44.])
    rot=np.diag([float(side),1.,float(side)])
    def wall(y,z):
        v=guard.ray_cast((60.*side,origin[1]+y,origin[2]+side*z),(-side,0,0),74.)[0]
        if v is None:raise RuntimeError(k+' footprint')
        return (v[0]-.8)*side-20.7
    rows=[]
    for y in [-19.1,-18.,-15.,-10.,-6.,0.,6.,10.,15.,18.,19.1]:
        edge=9.14-max(0,abs(y)-17.6)*.72
        path=[(wall(y,z),z) for z in np.linspace(-edge,edge,15)]
        path.extend([(-4.48,edge),(-3.76,7.57),(-3.76,-7.57),(-4.48,-edge)])
        rows.append((y,path))
    a.form('S12K | swept contact shoe',rows,2,.102,along=True)
    web=[(-4.22,-7.57),(-3.62,-7.90),(-2.6,-7.09),(-2.6,7.09),(-3.62,7.90),(-4.22,7.57)]
    a.form('Steel | recessed web',[(-18.34,web),(18.34,web)],1,.096,along=True)
    land=[(-4.08,-7.44),(-2.56,-9.49),(-1.16,-9.49),(-.036,-7.62),(-.036,7.62),(-1.16,9.49),(-2.56,9.49),(-4.08,7.44)]
    for i,y in enumerate([-15.,-5.,5.,15.]):
        a.form('Short rail | crest %02d'%(i+1),[(y-2.89,land),(y+2.89,land)],0,.106,along=True)
    # The rail and clamp are one installed mesh. The two sides are independent.
    prm=dict(station='S12K',start=-16.65,end=16.65,half=9.53,walls=[-3.57,-3.57],
             crest=0.,height={'RL':7.78,'BL':7.60,'FL':8.47}[kind],pitch=10.52,
             screw_radius=2.37,screw_height=2.31,neck=7.56 if kind!='FL' else 6.84,
             shoulder=15.67,sweep={'RL':6.7,'BL':5.2,'FL':9.2}[kind],
             inset=[[y-1.94,y+1.94,-2.44] for y in (-10.,0.,10.)])
    a.shell('S12K_'+kind,prm)
    if kind=='FL':
        # Short flared top following the cylindrical case; case and glass stay rigid.
        a.form('Light | upper cradle',[(7.05,a.poly(10.,0,29.,12.4,1.45)),(9.81,a.poly(12.5,0,27.4,12.,1.9))],1,.22)
    orient(rot,origin)
    return seat_fit(target,0,side)
def lower(k):
    # The underside is gently convex. Trace it in local space and close the
    # crown against the old boot at each grip's *existing* attachment station.
    span={'angled':33.6,'prism':30.85,'vertical':21.6,'canted':21.6,'tactical_vertical':27.4}[k]
    width={'angled':10.91,'prism':10.54,'vertical':11.94,'canted':11.94,'tactical_vertical':12.22}[k]
    bottom={'angled':6.56,'prism':6.10,'vertical':5.90,'canted':5.90,'tactical_vertical':6.05}[k]
    rows=[]
    for y in [-span,-span+1.25,-span+3.5,-span*.47,0.,span*.47,span-3.5,span-1.25,span]:
        radius=width-.87*max(0.,abs(y)-span+1.25)
        pts=[]
        for x in np.linspace(-radius,radius,35):
            hit=guard.ray_cast((float(x)+.8,300.+y,-35.),(0,0,1),64.)[0]
            if hit is None:raise RuntimeError('Underside missing '+k)
            pts.append((x+.8,hit[2]))
        heel=bottom+max(0.,abs(y)-span+2.4)*.315
        pts.extend([(.8+radius,heel+1.57),(.8+radius-1.27,heel),(.8-radius+1.27,heel),(.8-radius,heel+1.57)])
        rows.append((300.+y,pts))
    a.form('Saddle | '+k,rows,0,.125,along=True)
    # Inlaid hardware high in the metal shoe, clear of the original finger area.
    for side in (-1,1):
        for y in (-span*.59,span*.59):
            x=width
            pos=np.array([.8,300.+y,9.75])
            first=len(a.pieces)
            a.form('Saddle | screw rim',[(x+h,a.circ(0.,0.,r))for h,r in [(-.16,1.77),(.075,1.83),(.236,1.55),(.239,1.32),(.032,1.32)]],3,.018,loop=True)
            a.form('Saddle | fastener',[(x+h,a.circ(0.,0.,r,18))for h,r in [(-.13,1.35),(.25,1.24),(.31,1.10),(.311,.67)]],1,.027)
            a.form('Saddle | recessed hex',[(x+h,a.circ(0.,0.,.59,6))for h in [.30,.319]],4,0)
            orient(np.diag([side,1.,side]),pos,first)
    return seat_fit(target,2,-1)
def finish():
    for screen in bpy.context.screen.areas:
        if screen.type=='VIEW_3D':
            sp=screen.spaces.active;sp.clip_start=.0002;sp.shading.color_type='MATERIAL'
            sp.overlay.show_overlays=False
            sp.region_3d.view_distance=.341;sp.region_3d.view_location=(0.,-.335,.016)
            sp.region_3d.view_rotation=Vector((.89,-.55,.37)).to_track_quat('-Z','Y')
            sp.region_3d.view_perspective='ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(src/'S12K_DirectFit_R3.blend'),compress=True,relative_remap=True)
def main():
    global guard,target
    a.blank();a.mat=a.trim_material()
    assembly('00 | Finish11 fore-end reference')
    body=np.load(inputs/'shell.npz');target=body['p'],body['f']
    q=np.load(inputs/'guard.npz')
    guard=BVHTree.FromPolygons(q['p'].tolist(),q['f'].tolist(),all_triangles=True)
    v,t=target
    reference('S12K | contact guide',v,t[(v[t][:,:,1].max(1)>155)],(.18,.22,.26))
    limits={}
    for k in tags+grips:
        c=assembly(('01 | Tactical I | ' if k[-1]=='1' else '02 | Tactical II | ' if k[-1]=='2' else '03 | Grip | ')+k)
        offset=side(k) if k in tags else lower(k)
        v,t,n,uv=a.collect()
        mesh_write(src/(k+'.bin'),v,t,n,uv)
        retained=np.load(tmp/(k+'_shell.npz'))
        reference('Original body | '+k,retained['v'],retained['f'],(.12,.16,.17))
        c.hide_viewport=k not in ('RL1','FL2','angled');c.hide_render=c.hide_viewport
        limits[k]=dict(seat_adjust_mm=offset,trim_triangles=len(t),trim_min=v.min(0).tolist(),trim_max=v.max(0).tolist())
        print(k,offset,len(t),flush=True)
    save(src/'mount_limits.json',limits)
    finish()
main()
