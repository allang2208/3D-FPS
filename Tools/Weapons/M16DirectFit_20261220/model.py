"""R3 single-piece, native-coordinate device housings, grip seats and factory rail."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
import r3 as a
from mathutils.bvhtree import BVHTree
import bpy
def tree(v,t):return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
def cat(first,second):
    v,t=first;p,f=second
    return np.vstack((v,p)),np.vstack((t,f+len(v)))
def fit(target,mesh):
    # Positive Z approaches the underside. Keep 4 microns to avoid coplanar flicker.
    v,t=mesh
    near=crop(target,v.min(0)-[1,1,8],v.max(0)+[1,1,8])
    geo=tree(v,t)
    def hits(z):return geo.overlap(tree(near[0]-[0,0,z],near[1]))
    lo,hi=-6.,1.05
    if hits(lo) or not hits(hi):raise RuntimeError(('station',v.min(0),v.max(0),len(hits(lo)),len(hits(hi))))
    for _ in range(15):
        mid=(lo+hi)*.5
        if hits(mid):hi=mid
        else:lo=mid
    return lo-.004
def blank():
    a.blank();a.mat=a.trim_material();a.collection=bpy.context.collection;a.pieces=[]
def group(name):
    c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);a.collection=c;a.pieces=[]
    return c
def guide(name,v,t,color,role='Reference'):
    me=bpy.data.meshes.new(name)
    used,faces=np.unique(t.ravel(),return_inverse=True)
    me.from_pydata((v[used]*[.001,-.001,.001]).tolist(),[],faces.reshape(-1,3)[:,::-1].tolist())
    mat=bpy.data.materials.new(role);mat.diffuse_color=(*color,1)
    ob=bpy.data.objects.new(name,me);a.collection.objects.link(ob);me.materials.append(mat)
    return ob
def apply(R,tr):
    from mathutils import Matrix
    flip=np.diag([1.,-1.,1.])
    mat=Matrix((flip@R@flip).tolist()).to_4x4();mat.translation=(flip@tr*.001).tolist()
    for ob in a.pieces:ob.data.transform(mat);ob.data.update()
def store_blend(key):
    for ar in bpy.context.screen.areas:
        if ar.type=='VIEW_3D':
            from mathutils import Vector
            sp=ar.spaces.active;sp.clip_start=.0002;sp.shading.color_type='MATERIAL'
            sp.overlay.show_overlays=False;sp.region_3d.view_distance=.365
            sp.region_3d.view_location=Vector((0.,-.353,.035))
            sp.region_3d.view_rotation=Vector((.95,-.27,.28)).to_track_quat('-Z','Y')
            sp.region_3d.view_perspective='ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(src/(key+'.blend')),compress=True,relative_remap=True)
def rail():
    group('01  /  Contoured factory rail')
    # Narrow saddles sit either side of the line of vent holes. Cross sections follow the tapered guard.
    def bed(y):
        z=59.28+(y-385.)*.0178
        return [(-11.3,z-.45),(-10.5,z),(-8.75,z),(-7.75,z-.6),(-6.7,58.16),(6.7,58.16),(7.75,z-.6),(8.75,z),(10.5,z),(11.3,z-.45),(11.3,58.07),(8.1,56.69),(-8.1,56.69),(-11.3,58.07)]
    a.form('Twin curved bearing runners',[(y,bed(y)) for y in [386.,397.,412.,442.,473.,494.,504.]],0,.153,along=True)
    section=[(-8.12,56.82),(8.12,56.82),(8.12,55.44),(7.24,54.81),(-7.24,54.81),(-8.12,55.44)]
    a.form('Undercut rail web',[(386.,section),(504.,section)],1,.13,along=True)
    for i in range(10):
        y=395.5+11*i
        shape=[(-7.8,56.5),(7.8,56.5),(10.55,54.82),(10.55,53.24),(8.26,52.0),(-8.26,52.0),(-10.55,53.24),(-10.55,54.82)]
        a.form('Rail shoulder %02d'%(i+1),[(y-3.03,shape),(y+3.03,shape)],0,.138,along=True)
        if i in [0,1,8,9]:
            a.form('Captive collar',[(x,a.circ(y,0,r,24)) for x,r in [(51.91,2.27),(52.11,2.64),(52.24,2.62)]],1,0)
            a.form('Dark recessed land',[(x,a.circ(y,0,r,24)) for x,r in [(51.87,1.97),(52.,2.13)]],4,0)
            a.form('Hex recess',[(x,a.circ(y,0,r,24)) for x,r in [(51.82,1.72),(51.7,1.55),(51.7,.9),(51.85,.83)]],3,0,loop=True)
            a.form('Hex floor',[(x,a.circ(y,0,.87,6)) for x in (51.796,51.88)],4,0)
    # All rail lofts except the socket caps are already in WPN coordinates.
    for ob in a.pieces:
        if ob.name.startswith(('Hex','Captive','Dark')):
            for vert in ob.data.vertices:
                x,y,z=vert.co;vert.co=(z,y,x)
            ob.data.flip_normals();ob.data.update()
    v,t,n,uv=a.collect()
    z=fit(body(0),(v,t));p=np.array([-.0,0.,z]);apply(np.eye(3),p)
    mesh_write(src/'factory_rail.bin',v+p,t,n,uv)
    np.savez(tmp/'rail.npz',v=v+p,f=t)
    save(src/'rail.json',dict(lift=z,crest=52.+z,triangles=len(t)))
    return (v+p,t),z
def profile(k,g,lift):
    grip=g in grips
    if k==1:
        y=306.986 if grip else 444.03
        x=-.16 if grip else -.264
        z=56.856 if grip else 56.84
        ledges=[-16.446,-5.482,5.482,16.446] if grip else [-10.964,0,10.964]
        half=10.68;span=27.31 if grip else 21.86
        walls=-4.42;depth=-2.27;key=4.29
    elif k==2 and not grip:
        x,y,z=-.262,447.035,56.183
        half=10.73;span=20.35;walls=-2.84;ledges=[-6.8,6.8];depth=-.229;key=5.39
    elif k==0 and not grip:
        x,y,z=0.,445.,52.+lift
        half=10.575;span=21.94;walls=-4.19;ledges=[-11.,0,11.];depth=-2.67;key=4.28
    else:
        x,y,z=-.16,305.,57.13 if not k else 56.55
        half=8.67 if not k else 9.25;span=25.;walls=0.;ledges=[];depth=0.;key=0.
    P=dict(station='M16',start=-span,end=span,walls=[walls,walls],crest=0.,half=half,inset=[[u-key*.5,u+key*.5,depth] for u in ledges])
    return P,np.array([x,y,z])
def make(k,g,target,lift):
    key=f'{k}_{g}';grip=g in grips
    c=group(('Grip  /  ' if grip else 'Device  /  ')+g)
    q=np.load(tmp/(key+'_open.npz'));p,f,mid=q['v'],q['f'],q['mid']
    opt,origin=profile(k,g,lift)
    if grip:
        opt.update(grip=True,height=float(origin[2]-mid[2]+1.26),neck=8.95,shoulder=17.4 if g in ('canted','vertical') else 21.8,pitch=15.5)
        if k!=1:
            opt['walls']=[-.014,-.014]
            if g in ('vertical','canted'):opt['height']+=2.0
    a.shell('M16_'+('RL' if grip else g),opt)
    v,t,n,uv=a.collect()
    face=(v@M.T+origin,t)
    z=fit(target,face);origin[2]+=z
    v=v@M.T+origin;n=n@M.T
    apply(M,origin)
    if grip:
        shift=np.zeros(3)
        mesh_write(src/(key+'.bin'),v,t,n,uv)
    else:
        h={'RL':7.92,'BL':7.7,'FL':10.3}[g]
        shift=origin-mid-[0.,0.,h-.28]
        mesh_write(src/(key+'.bin'),(v-offset(k,g))@M,t,n@M,uv)
        (shift@M*.1).astype('f').tofile(src/(key+'.shift'))
    p=p+shift
    combined=cat((p,f),(v,t))
    np.savez(tmp/(key+'_model.npz'),v=combined[0],f=combined[1],housing=len(f))
    guide('Retained shell  /  '+g,p,f,(.13,.17,.22),'Retained finish proxy')
    c.hide_viewport=g not in ('angled','RL');c.hide_render=c.hide_viewport
    print('FORM',key,'rise',round(z,4),'translation',shift.round(2),'tri',len(t),flush=True)
    return dict(center=origin.tolist(),seat_delta=z,profile=opt,new_faces=len(t),translation=shift.tolist())
def main():
    table={}
    for k in range(3):
        blank();target=body(k)
        if k==0:
            part,lift=rail();target=cat(target,part)
        if k==2:
            data=np.load(tmp/'astral.npz');target=(data['v'],data['f'])
        group('00  /  Receiver reference')
        guide('Root space',*crop(target if k!=0 else body(0),[-75.,90.,-30.],[80.,593.,185.]),(.34,.4,.47))
        for g in tags+grips:table[f'{k}_{g}']=make(k,g,target,lift)
        store_blend(['M16_Factory','M16_DawnVerdict','M16_AstralOrrery'][k])
        save(src/'jaws.json',table)
if __name__=='__main__':main()
