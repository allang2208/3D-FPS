"""Local vertical indicator revision to the R4 texture master. Keep untouched islands in place."""
from pathlib import Path
import sys,json,math,shutil
import bpy,numpy as np
from mathutils import Vector,geometry
from math import cos,sin,pi
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import old,new,work,dest,open_file,camera,cams
sc=open_file(old)
raw=dest/'BakeSource'
components=json.loads(sc['mapset'])
receiver=bpy.data.collections[components['Receiver'][0]]
optic=next(a for a in sc.collection.children if a.name.startswith('08 '))
receiver_mat=next(m for m in bpy.data.materials if m.name.startswith('EA R4  |  Receiver'))
for m in bpy.data.materials:
    if m.name.startswith('EA R4  |'):m.name=m.name.replace('R4','R5')
for o in list(receiver.objects)+list(optic.objects):
    if o.name.startswith(('EA cell • cover','Index • ')):
        bpy.data.objects.remove(o,do_unlink=True)
for im in bpy.data.images:
    if im.name.startswith('T_EA_') and im.name.endswith('.png'):
        sub=im.name.split('_')[2]
        im.filepath=str(dest/'Textures_4K'/sub/im.name)
for k in ['Guard','Emitter']:
    shutil.copytree(old.parent/'Textures_4K'/k,dest/'Textures_4K'/k,dirs_exist_ok=True)
# R4 had a small number of zero-area triangles in the baked fillets. Only affected objects are triangulated.
# Preserve existing corner normals. Micro islands use the unused outer margin of Receiver.
def read(seq,attr,c,ty='f'):
    a=np.empty(len(seq)*c,ty);seq.foreach_get(attr,a);return a.reshape(len(seq),c)
def area(uv):
    ab=uv.astype('d')[:,1:]-uv.astype('d')[:,:1]
    return abs(ab[:,0,0]*ab[:,1,1]-ab[:,0,1]*ab[:,1,0])*.5
def tri_area(p):
    q=p.astype('d')
    return .5*np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1)
def cleaned(key):
    data=dict(np.load(raw/('R4_'+key+'.npz')))
    P=data['p'];U=data['uv'];idx=data['part'];tags=data['names']
    valid=np.ones(len(P),bool);dropped=0;charts=0
    for i in np.unique(idx[(area(U)<1e-15)|(tri_area(P)<1.e-10)]):
        ob=bpy.data.objects[str(tags[i])];oldmesh=ob.data;oldmesh.calc_loop_triangles()
        faces=read(oldmesh.loop_triangles,'vertices',3,'i')
        loops=read(oldmesh.loop_triangles,'loops',3,'i')
        pts=read(oldmesh.vertices,'co',3)
        L=read(oldmesh.uv_layers['UV0'].data,'uv',2)[loops]
        N=read(oldmesh.corner_normals,'vector',3)[loops]
        inds=np.flatnonzero(idx==i)
        if len(faces)!=len(inds) or not np.allclose(L,U[inds],atol=1.e-6):raise ValueError('R4 texture and mesh versions differ: '+ob.name)
        # Quantize only coincident corner identities. Positions of the kept vertices are unmodified.
        _,first,remap=np.unique(np.round(pts.astype('d')*1e9),axis=0,return_index=True,return_inverse=True)
        v=pts[first];F=remap.ravel()[faces]
        keep=(tri_area(P[inds])>=1.e-10)&(tri_area(v[F]*1000)>1.e-10)
        valid[inds[~keep]]=False;dropped+=int((~keep).sum())
        for ti in np.flatnonzero((area(L)<1e-15)&keep):
            if key!='Receiver' or charts>=224:raise ValueError('Unexpected allocation')
            x=11+charts*18
            L[ti]=np.array([[x,4081],[x+7,4081],[x,4089]],dtype='f')/4096
            charts+=1
        U[inds]=L
        me=bpy.data.meshes.new(ob.name+' • repaired')
        me.from_pydata(v.tolist(),[],F[keep].tolist());me.update()
        me.materials.append(ob.data.materials[0])
        uv=me.uv_layers.new(name='UV0');uv.data.foreach_set('uv',L[keep].ravel())
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
        me.normals_split_custom_set(N[keep].reshape(-1,3).tolist())
        me.update();ob.data=me
    if key=='Receiver':
        target=np.array([x.startswith(('EA cell • cover','Index • ')) for x in tags])
        valid &= ~target[idx]
    print(key,'removed',dropped,'micro UVs',charts,flush=True)
    return {k:(v[valid] if k!='names' else list(v)) for k,v in data.items()}
for key in ['Guard','Emitter']:
    Q=cleaned(key)
    np.savez(work/(key+'.npz'),**Q)
Q=cleaned('Receiver')
extra=[]
def strip(rows):
    a=[];n=len(rows[0][0])
    for i in range(1,len(rows)):
        for j in range(n):
            a.append([(i-1)*n+j,(i-1)*n+(j+1)%n,i*n+(j+1)%n,i*n+j])
    return a
def rect(u,z,w,h,r,n=6):
    return [(u+(w/2-r)*x+r*cos((j+i/n)*pi/2),z+(h/2-r)*y+r*sin((j+i/n)*pi/2)) for j,(x,y) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]
def ramp(P,r,steps=5):
    # Local tangent arcs on the existing R4 plate silhouette.
    out=[]
    for i,b in enumerate(P):
        B=Vector(b);A=(Vector(P[i-1])-B).normalized();C=(Vector(P[(i+1)%len(P)])-B).normalized()
        ct=B+(A+C).normalized()*r/math.sin(A.angle(C)/2)
        q=B+A*r/math.tan(A.angle(C)/2)-ct
        t=math.atan2(q.y,q.x)
        for j in range(steps+1):
            w=t+(pi-A.angle(C))*j/steps
            out.append((ct.x+r*cos(w),ct.y+r*sin(w)))
    return out
def build(label,s,V,F,ids,fn,mat=None,group=None,smooth=False):
    me=bpy.data.meshes.new(label)
    pts=[(-d*s*.001,-u*.001,z*.001) for u,z,d in V]
    me.from_pydata(pts,[],F if s>0 else [f[::-1] for f in F]);me.update()
    me.materials.append(mat or receiver_mat)
    uv=me.uv_layers.new(name='UV0')
    coords=np.array([fn(float(np.float32(u)),float(np.float32(z)),d) for u,z,d in V],dtype='f')/4096
    li=read(me.loops,'vertex_index',1,'i').ravel()
    uv.data.foreach_set('uv',coords[li].ravel())
    for face in me.polygons:face.use_smooth=smooth
    ob=bpy.data.objects.new(label,me);(group or receiver).objects.link(ob)
    ob['revision']='R5'
    me.update();me.calc_loop_triangles()
    tr=me.loop_triangles;vi=read(tr,'vertices',3,'i');loops=read(tr,'loops',3,'i')
    if mat is None:
        pid=read(tr,'polygon_index',1,'i').ravel()
        extra.append(dict(p=np.array([(d*s,u,z) for u,z,d in V],dtype='f')[vi],
          n=read(me.corner_normals,'vector',3)[loops]*np.array([-1,-1,1],dtype='f'),
          uv=coords[vi],m=np.asarray(ids,'i')[pid],part=np.full(len(tr),len(Q['names']),'i')))
        Q['names'].append(ob.name)
    return ob
def inside(P,x,z):
    return all((b[0]-a[0])*(z-a[1])-(b[1]-a[1])*(x-a[0])>=-1e-6 for a,b in zip(P,P[1:]+P[:1]))
Z=18.68
CENTRES=(143.27,149.18)
def faceplate(s):
    P=[(102.2,26.67),(107.62,32.09),(154.44,32.09),(161.09,26.87),(161.09,7.76),(102.2,-1.46)][::-1]
    # The upper land stays flat. A radiused bevel catches light on the cut edges.
    out=ramp(P,.544)
    def contract(K):
        return [(u+(132-u)*K/29,z+(15.88-z)*K/16.55) for u,z in out]
    outline=contract(.304)
    holes=[rect(u,Z,3.19,16.28,.856) for u in CENTRES]
    V=[];E=[]
    for loop in [outline]+holes:
        a=len(V)
        V.extend([Vector(q) for q in loop]);E.extend((a+i,a+(i+1)%len(loop)) for i in range(len(loop)))
    v,e,f,*_=geometry.delaunay_2d_cdt(V,E,[],1,1.e-6)
    verts=[(p.x,p.y,17.81) for p in v];faces=[]
    for face in f:
        pt=sum((v[k] for k in face),Vector((0.,0.)))/len(face)
        if not any(inside(h,pt.x,pt.y) for h in holes):faces.append(face)
    codes=[1]*len(faces)
    def sweep(rows,codes_per_row,inverse=False):
        base=len(verts)
        for ring,d in rows:verts.extend((x,y,d) for x,y in ring)
        for j,local in enumerate(strip(rows)):
            if inverse:local=local[::-1]
            faces.append([base+i for i in local]);codes.append(codes_per_row[j//len(rows[0][0])])
    sweep([(out,17.218),(contract(.03),17.582),(contract(.096),17.724),(contract(.19),17.789),(outline,17.81)],[1]*4)
    for i,u in enumerate(CENTRES):
        sweep([(holes[i],17.81),(rect(u,Z,2.986,16.076,.754),17.785),
               (rect(u,Z,2.61,15.7,.566),17.591),(rect(u,Z,2.562,15.652,.542),17.43)],
              [1,2,6])
    def uv(x,z,d):return (2552+s*(x-131.645)*9.08,(1450 if s==1 else 1710)+(z+1.5)*7.12)
    build('EA cell • vertical window plate',s,verts,faces,codes,uv)
def insert(s,index,x):
    # Chart reserved for each inset. Blank metal around the window remains the R4 silver.
    offset=0 if s>0 else 2
    left=236+64*(index+offset)
    def uv(u,z,d):return (left+26+(u-x)*s*19,261+(z-Z)*30.8)
    layers=[(rect(x,Z,w,h,r,9),d) for w,h,r,d in
        [(2.555,15.64,.535,17.425),(2.404,15.5,.48,17.599),(2.218,15.321,.423,17.622),
         (1.908,15.008,.382,17.452),(1.761,14.846,.35,17.395)]]
    pts=[(u,z,d) for p,d in layers for u,z in p]
    faces=strip(layers);color=np.repeat([4,6,4,10],40).tolist()
    faces.append(list(range(len(pts)-40,len(pts))));color.append(10)
    build('EA • graphite optical gasket',s,pts,faces,color,uv)
    # End caps sit behind the lens, below the edge. Small copper return rather than a glowing badge.
    for j in (-1,1):
        v=Z+j*6.96;P=rect(x,v,1.12,.24,.084,3)
        build('EA • lamp contact',s,[(a,b,17.416) for a,b in P],[list(range(len(P)))],[7],lambda u,z,d:(1009+82*(offset+index)+(u-x)*42,2343+30*(j>0)+(z-v)*66))
    for lens in (False,True):
        V=[];F=[]
        for j in range(41):
            a=j/20.-1
            for k in range(17):
                b=k/8.-1.
                wide=.877 if lens else .625;H=7.39 if lens else 6.541
                h=H-(.28 if lens else .133)*abs(b)**6
                height=17.469+.171*(1.-b*b)**.7*(1.-a**12)**.58 if lens else 17.414
                V.append((x+wide*b,Z+a*h,height))
                if j and k:
                    f=len(V)-1;F.append([f-18,f-17,f,f-1])
        if lens:
            build('EA • window | low-reflection glass',s,V,F,[],lambda u,z,d:((u-x+1)*2048,2048+(z-Z)*259),mat=glass,group=optic,smooth=True)
        else:
            # Dedicated non-overlapping islands for the emitters and alpha mask.
            build('EA • vertical guide',s,V,F,[],lambda u,z,d:((offset+index)*1024+512+(u-x)*s*612,2048+(z-Z)*297),mat=light,group=optic)
glass=bpy.data.materials['EA  /  Smoked sapphire  /  index'].copy();glass.name='EA R5 | Smoke • AR front'
for n in glass.node_tree.nodes:
    if n.type=='BSDF_PRINCIPLED':
        n.inputs['Roughness'].default_value=.216
        n.inputs['Coat Weight'].default_value=.68
        n.inputs['Coat Roughness'].default_value=.137
    if n.type=='MAP_RANGE':n.inputs[3].default_value=.293
light=bpy.data.materials.new('EA R5 | Vertical emitter')
light.use_nodes=True
for s in (1,-1):
    faceplate(s)
    for j,x in enumerate(CENTRES):insert(s,j,x)
for a in ('p','n','m','uv','part'):Q[a]=np.concatenate([Q[a]]+[item[a] for item in extra])
np.savez(work/'Receiver.npz',**Q)
sc['source_path']='../EnergyFinish_R4/M4_Energy_Finish_R4.blend'
sc['purpose']='R5  /  paired optical windows in the EA-04 cover'
sc['notes']='R4 except flush status lights and degenerate UV repairs. Receiver texture layout is local to R5.'
sc.render.filepath='//EA_R5.png'
camera(sc,*cams['Status'])
bpy.ops.wm.save_as_mainfile(filepath=str(work/'R5_unbound.blend'),relative_remap=True,compress=True)
