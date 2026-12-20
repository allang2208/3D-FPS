"""Editable closed, bevelled channel clamps. Contacts resolved in installed laser space."""
from pathlib import Path
import sys,json,math,bpy,bmesh,numpy as np
from math import sin,cos,pi,tau
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
def blank():bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0
def trim_material():
    m=bpy.data.materials.new('M_Q191_Seat');m.use_nodes=True;nodes=m.node_tree.nodes;link=m.node_tree.links.new;shader=nodes.get('Principled BSDF')
    for i,key in enumerate(('BC','ORM','N_OpenGL')):
        o=nodes.new('ShaderNodeTexImage');o.location=(-770,360-i*330);o.image=bpy.data.images.load(str(art/'QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures'/f'T_Q191_Seat_{key}.png'));o.image.colorspace_settings.name='sRGB' if not i else 'Non-Color'
        if i==0:link(o.outputs[0],shader.inputs['Base Color'])
        if i==1:
            sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-395,-50);link(o.outputs[0],sep.inputs[0])
            link(sep.outputs[1],shader.inputs['Roughness']);link(sep.outputs[2],shader.inputs['Metallic'])
        if i==2:
            n=nodes.new('ShaderNodeNormalMap');n.location=(-391,-326);link(o.outputs[0],n.inputs[1]);link(n.outputs[0],shader.inputs['Normal'])
    return m
def poly(u,z,W,H,r):
    l=u-W/2;a=z-H/2;h=u+W/2;b=z+H/2
    return [(l+r,a),(h-r,a),(h,a+r),(h,b-r),(h-r,b),(l+r,b),(l,b-r),(l,a+r)]
def circ(u,z,r,k=20):return [(u+r*cos(tau*i/k),z+r*sin(tau*i/k)) for i in range(k)]
# d is the distance along the local outward direction, y increases toward the front.
def frame(d,u,v):return (d,-u,v)
def form(name,rows,code,r=.10,along=False,loop=False):
    V=[];F=[];n=len(rows[0][1])
    for i,(z,P) in enumerate(rows):
        V.extend([frame(x,z,y) if along else frame(z,x,y) for x,y in P])
        if i or loop:
            a=(i-1)%len(rows)*n;b=i*n
            F.extend([(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)])
    if not loop:F.extend([list(range(n))[::-1],list(range(len(V)-n,len(V)))])
    return piece(name,V,F,code,r)
def piece(name,V,F,code,r):
    me=bpy.data.meshes.new(name);me.from_pydata(V,[],F);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if r:
        edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.445]
        bmesh.ops.bevel(bm,geom=edges,offset=r,segments=2,clamp_overlap=True,affect='EDGES')
    bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    uv=me.uv_layers.new(name='UVMap')
    a=np.array([v.co[:] for v in me.vertices]);lo=a.min(0);D=np.maximum(.0001,np.ptp(a,0))
    for face in me.polygons:
        no=np.array(face.normal);j=int(abs(no).argmax());t,b=[(1,2),(2,0),(0,1)][j]
        for l in face.loop_indices:
            q=(a[me.loops[l].vertex_index]-lo)/D
            u=q[t] if no[j]>0 else 1-q[t]
            uv.data[l].uv=(.024+.952*u,(code+.057+.886*q[b])/8.)
    me.transform(Matrix.Scale(.001,4));me.update()
    ob=bpy.data.objects.new(name,me);collection.objects.link(ob);me.materials.append(mat)
    pieces.append(ob)
    return ob
def slab(label,P,start,end,code,r=.1):
    return form(label,[(start,P),(end,P)],code,r)

def shell(key,P):
    # Extrude the continuous U section directly into the housing's bottom bevel.
    global pieces
    st=P['station'];tag=key.split('_')[-1]
    flip=sense(st)[1];L,R=sorted([P['start']*flip,P['end']*flip])
    walls=np.array(P['walls'])[::int(flip)]-P['crest']
    if st.startswith('A762_1'):walls[:]=-4.31
    W=P['half']
    if st.startswith('HK416') and tag=='FL':W=12.24
    out=W+1.54
    inner=W+.008
    bright=tag=='BL'
    H,neck,shoulder=(7.92,9.05,25.15) if tag=='RL' else (7.7,8.94,22.7) if bright else (10.3,6.64,14.8)
    # A single manifold bridge with returned edges, no horizontal plinth.
    verts=[];faces=[]
    for end in (0,1):
        y=L if not end else R;e=1 if not end else -1
        stop=max(y+1.,-shoulder) if not end else min(y-1.,shoulder)
        for x,u,width in [(0.,y,out),(.64,y+.4*e,out),(H-1.67,stop-.87*e,out),(H,stop,neck)]:
            for z in [-width,-width+1.532,width-1.532,width]:verts.append(frame(x,u,z))
        for j in (0,1,2,3):
            x=walls[j//2]
            z=[-out,-inner,inner,out][j]
            verts.append(frame(x,y+.64*e,z))
        o=end*20
        for row in range(3):
            for i in range(3):
                a=o+row*4+i;faces.append((a,a+1,a+5,a+4))
        for i in (0,2):faces.append((o+i,o+i+1,o+17+i,o+16+i))
    contour=[1,2,18,19,3,7,11,15,14,13,12,8,4,0,16,17]
    for i,u in enumerate(contour):
        v=contour[(i+1)%len(contour)]
        faces.append((u,v,v+20,u+20))
    case=piece('Direct • full U housing',verts,faces,0,.184)
    for j,(u,v,x) in enumerate(P['inset']):
        mid=(u+v)*.5*flip;ww=v-u
        d=x-P['crest']
        form('Inside key %d'%(j+1),[(d,poly(mid,0,ww-.32,8.88,.38)),(d+.22,poly(mid,0,ww-.10,9.26,.36)),(.16,poly(mid,0,ww,9.4,.36))],3,.044)
    # Only one pair of fasteners per visible side, set directly into the housing.
    pitch=14.82 if tag=='RL' else 14.12 if bright else 11.6
    radius=2.96 if tag!='FL' else 3.51
    depth=1.82 if tag!='FL' else 2.96
    for sign in (-1,1):
        first=len(pieces)
        for u in (-pitch,pitch):
            def disc(label,d1,d2,R,code,n=24):
                form(label,[(out+d,circ(u,depth,radius*R,n)) for d in (d1,d2)],code,0)
            disc('Head seat',-.14,.088,1.,4)
            form('Seat • machined chamfer',[(out+t,circ(u,depth,radius*r,24)) for t,r in [(.01,.978),(.195,.914),(.272,.835),(.27,.774),(.076,.744)]],5 if bright else 3,0,loop=True)
            # Star recess. Chamfer follows the six lobes rather than a printed spot.
            ring=[]
            for t,r,star in [(.031,.716,False),(.28,.72,False),(.393,.667,False),(.393,.36,True),(.302,.321,True),(.036,.316,True)]:
                poly0=[]
                for j in range(36):
                    a=tau*j/36.;rv=radius*r*(1.+.167*cos(6*a) if star else 1.)
                    poly0.append((u+rv*cos(a),depth+rv*sin(a)))
                ring.append((out+t,poly0))
            form('Torx • deep socket',ring,1,0,loop=True)
            disc('Recess • floor',.062,.092,.425,4,18)
        # Fine inset tooling marks follow the side face and leave the top housing unobstructed.
        h=17.62 if tag!='FL' else 11.2
        slab('Side cut • dark',poly(0.,depth,h,2.81,.973),out-.04,out+.076,4,.032)
        slab('Side cut • alloy',poly(0.,depth,h-.57,2.27,.815),out+.05,out+.119,1,.031)
        for u in (-1.63,0.,1.63):
            slab('Index • etched',[(u-.67,depth-.57),(u+.01,depth-.57),(u+.67,depth+.57),(u-.01,depth+.57)],out+.102,out+.142,5 if bright else 3,.016)
        for ob in pieces[first:]:
            for v in ob.data.vertices:
                d,u,z=v.co;v.co=(z,u,sign*d)
            if sign>0:ob.data.flip_normals()
            ob.data.update()
    return case
def collect():
    V=[];F=[];N=[];UV=[];offset=0
    for o in pieces:
        me=o.data;me.calc_loop_triangles()
        t=np.array([tri.vertices[:] for tri in me.loop_triangles])
        loops=np.array([tri.loops[:] for tri in me.loop_triangles])
        n=np.array([v.vector[:] for v in me.corner_normals])[loops]
        if not len(t):raise RuntimeError(o.name)
        v=np.array([v.co[:] for v in me.vertices])*[1000.,-1000.,1000.]
        uv=np.array([u.uv[:] for u in me.uv_layers.active.data])[loops]
        uv[:,:,1]=1-uv[:,:,1]
        V.append(v);F.append(t+offset);N.append(n*[1,-1,1]);UV.append(uv)
        offset+=len(v)
    return np.vstack(V),np.vstack(F),np.vstack(N),np.vstack(UV)

if __name__=='__main__':
    plan=json.loads((batch/'Inputs/plan.json').read_text())
    blank();mat=trim_material();collection=bpy.context.collection
    for key,P in plan.items():
        pieces=[];shell(key,P)
        v,f,n,uv=collect()
        np.savez(w/(key+'_shell.npz'),p=v,f=f,n=n,uv=uv)
        print(key,len(f),flush=True)
