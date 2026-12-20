"""A762 local-space rail, shoe and grip models. Reference meshes never enter exports."""
from pathlib import Path
import bpy,bmesh,numpy as np,math,sys,json
from math import sin,cos,pi,tau
from mathutils import Matrix,Vector
src,w,batch,base=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
root=Path(__file__).resolve().parents[3];sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import source,raw
bpy.context.preferences.filepaths.save_version=0
bind=np.array(json.loads((batch/'Inputs/frames.json').read_text())['root_rest'])
print('RIG BASIS',bind,flush=True)
(src/'bind.json').write_text(json.dumps(bind.tolist()))
def blank():bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0
def trim_material():
    m=bpy.data.materials.new('M_Q191_Seat');m.use_nodes=True;nodes=m.node_tree.nodes;link=m.node_tree.links.new;shader=nodes.get('Principled BSDF')
    for i,key in enumerate(('BC','ORM','N_OpenGL')):
        o=nodes.new('ShaderNodeTexImage');o.location=(-770,360-i*330);o.image=bpy.data.images.load(str(base/'QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures'/f'T_Q191_Seat_{key}.png'));o.image.colorspace_settings.name='sRGB' if not i else 'Non-Color'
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
def frame(d,u,v):
    if mount=='bottom':return (.56+v,-u,-d)
    if mount=='top':return (.56+v,-u,d)
    return (.56+sign*d,-u,height+v)
def form(name,rows,code,r=.10,along=False,loop=False):
    V=[];F=[];n=len(rows[0][1])
    for i,(z,P) in enumerate(rows):
        V.extend([frame(x,z,y) if along else frame(z,x,y) for x,y in P])
        if i or loop:
            a=(i-1)%len(rows)*n;b=i*n
            F.extend([(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)])
    if not loop:F.extend([list(range(n))[::-1],list(range(len(V)-n,len(V)))])
    me=bpy.data.meshes.new(name);me.from_pydata(V,[],F);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if r:
        edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.445]
        bmesh.ops.bevel(bm,geom=edges,offset=r,segments=1,clamp_overlap=True,affect='EDGES')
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
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);me.materials.append(mat)
    pieces.append(ob)
    return ob
def slab(label,P,start,end,code,r=.1):
    return form(label,[(start,P),(end,P)],code,r)
def screw(u,v,x,rad):
    slab('Screw • inset',circ(u,v,rad),x-.23,x+.29,4,.055)
    form('Screw • machined lip',[(x+d,circ(u,v,rad*rr)) for d,rr in [(.04,.99),(.37,.98),(.43,.84),(.287,.753),(.04,.752)]],7,.0,loop=True)
    form('Screw • key',[(x+d,circ(u,v,rad*rr,12)) for d,rr in [(.195,.716),(.329,.671),(.322,.346),(.185,.29)]],3,0,loop=True)
    slab('Dark hex drive',circ(u,v,rad*.356,6),x+.294,x+.304,4,0.)
def teeth(start,num,depth,step,hw):
    for j in range(num):
        Y=start+step*j
        band=[(depth-3.97,-hw+.82),(depth-2.73,-hw),(depth-1.99,-hw),(depth,-hw+1.98),(depth,hw-1.98),(depth-1.99,hw),(depth-2.73,hw),(depth-3.97,hw-.82)]
        form('Land %02d • '%(j+1)+mount,[(Y-2.68,band),(Y+2.68,band)],0,.142,along=True)
        if j<num-1 and (j%3==2):
            slab('Recess • witness',poly(Y+step*.5,0,.61,4.12,.17),depth-3.91,depth-3.726,5,.037)
def geom(o):
    m=o.data;m.calc_loop_triangles()
    a=np.empty(3*len(m.vertices),'f');m.vertices.foreach_get('co',a)
    t=np.empty(3*len(m.loop_triangles),'i');m.loop_triangles.foreach_get('vertices',t)
    T=np.array(o.matrix_world);return (a.reshape(-1,3)@T[:3,:3].T+T[:3,3])*1000,t.reshape(-1,3)
def save_rig(k,name,reference=None):
    V=[];F=[];N=[];UV=[];offset=0
    for ob in pieces:
        me=ob.data;p,f=geom(ob);loops=np.array([list(t.loops) for t in me.loop_triangles])
        V.append(p);F.append(f+offset);offset+=len(p)
        n=np.array([v.vector[:] for v in me.corner_normals])[loops]
        N.append(n)
        uv=np.array([v.uv[:] for v in me.uv_layers[0].data])[loops];uv[:,:,1]=1.-uv[:,:,1]
        UV.append(uv)
    p=np.vstack(V);t=np.vstack(F);n=np.vstack(N);uv=np.vstack(UV)
    np.savez(w/f'{name}.npz',p=p,f=t)
    matbind=bind if k>=0 else np.eye(4)
    pos=(p*.001@matbind[:3,:3].T+matbind[:3,3])/[.01,-.01,.01]
    no=(n@matbind[:3,:3].T)*[1,-1,1];no/=np.maximum(np.linalg.norm(no,axis=2,keepdims=True),1e-8)
    with (src/(name+'.bin')).open('wb') as h:
        h.write((json.dumps(dict(vertices=len(p),triangles=len(t),uv_sets=2,bone='WPN_root'))+'\n').encode())
        for data in [pos.astype('f'),t.astype('i'),no.astype('f'),uv.astype('f'),uv.astype('f')]:data.tofile(h)
    # Reference receives no export. Store in the same art frame so the rail can be edited in place.
    v,f=raw(source(base,k,1)/'receiver.bin') if reference is None else reference
    me=bpy.data.meshes.new('Equipped LOD0 reference');me.from_pydata((v*.001).tolist(),[],f.tolist());me.update()
    body=bpy.data.objects.new('Reference • equipped frame 0',me);bpy.context.collection.objects.link(body);body.hide_select=True
    bpy.ops.object.select_all(action='DESELECT')
    for ob in pieces:ob.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0]
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active;a.clip_start=.00012;a.clip_end=20.;a.region_3d.view_distance=.56;a.region_3d.view_location=(0,-.319,.054)
            a.region_3d.view_rotation=(-Vector((1.,-.29,-.39))).to_track_quat('-Z','Y')
            a.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(src/(name+'.blend')),compress=True,relative_remap=True)
    print(name,len(pieces),len(t),'tris',flush=True)

def start():
    global pieces,mat
    blank();mat=trim_material();pieces=[]
def spine(low,front,back):
    global mount
    mount='bottom'
    mid=(back+front)*.5;span=front-back
    # One hard register for all five unchanged hand poses.
    form('Belly • flush keel',[(-low,poly(mid,0,span,16.65,2.6)),(-28.37,poly(mid,0,span-.9,17.62,2.7)),(-28.,poly(mid,0,span-1.47,16.85,2.81))],0,.081)
    for s in (-1.,1.):
        slab('Belly • edge',poly(mid,s*8.69,span-7.,.64,.25),-29.32,-28.51,3,.072)
    for j in (-1.,1.):
        for d in (0,1,2):
            y=mid+j*(span*.5-4.65-d*2.6)
            slab('Belly • knurl',poly(y,0,1.22,9.7,.43),-28.17,-27.695,1,.077)
start()
for sign,mount in ((1,'left'),(-1,'right')):
    height=59.
    # The flat land is tangent to the lower shoulder of the moulding. Recess two keys into the existing slots.
    slab('M-LOK • sculpted saddle',poly(302,0,83.9,13.44,3.37),21.60028,23.49,1,.28)
    for y in (278.,326.):
        slab('Captured lug',poly(y,0,17.5,5.24,1.42),19.86,22.03,4,.21)
    slab('Isolation strip',poly(302,0,82.9,13.11,3.11),23.34,23.79,4,.092)
    slab('CNC • longitudinal web',poly(302,0,82.58,15.84,3.89),23.69,25.37,0,.175)
    for d in (-1.,1.):
        slab('Milled return',poly(302,7.665*d,64.5,1.1,.27),23.77,24.57,3,.092)
    teeth(271.4,7,29.,10.2,12.87)
    for y in (264.95,339.05):screw(y,0,25.37,2.56)
    for j in (-1,1):
        slab('Rail • index',poly(302+j*25.47,0,.62,4.4,.19),25.26,25.45,7,.041)
spine(30.7998,352.,246.)
save_rig(0,'FactoryTwin')
start()
for sign,mount in ((1,'left'),(-1,'right')):
    # Rear face contacts the existing five rail teeth. Leave the exposed coil windows clear above.
    height=49.
    slab('EM • saddle landing',poly(418.4,2.18,50.4,10.14,1.43),25.70026,26.73,4,.143)
    for edge in (-1,1):
        z=2.2+edge*5.61
        slab('EM • keeper',poly(418.4,z,49.78,1.65,.59),24.88,26.97,3,.139)
    slab('EM • relieved spreader',poly(418.4,0,56.7,24.48,4.53),26.45,27.54,1,.185)
    slab('EM • bearing',poly(418.4,0,42.8,23.72,2.66),27.44,28.07,0,.119)
    for j in [-1.,1.]:
        screw(418.4+j*24.96,0,27.54,2.46)
        for k in range(3):
            slab('EM • copper marks',poly(418.4+j*24.42,5.52+k*1.16,3.94-k*.62,.54,.17),27.42,27.608,5,.051)
        slab('EM • back flange',poly(418.4,10.18*j,41.4,1.2,.36),25.89,26.83,0,.126)
spine(29.49986,351.,246.)
save_rig(1,'EMKeeper')

def interface(key):
    # Strip only the old top plate and two end blocks. Keep the hand-contact geometry and all fitted transforms.
    with (batch/'Inputs'/(key+'.bin')).open('rb') as h:
        nv,ni=np.fromfile(h,'<i4',2);v=np.fromfile(h,'<f4',nv*3).reshape(-1,3).astype('d')
        f=np.fromfile(h,'<i4',ni).reshape(-1,3);ids=np.fromfile(h,'<i4')
    remove=ids==0
    if key!='angled':
        # Classify whole pieces by welded connectivity to avoid leaving half a bevel.
        import collections
        faces=np.where(ids==ids.max())[0];groups=collections.defaultdict(set)
        for j in faces:
            for q in v[f[j]]:groups[tuple(q.round(3))].add(int(j))
        todo=set(map(int,faces))
        while todo:
            stack=[todo.pop()];part=set(stack)
            while stack:
                for q in v[f[stack.pop()]]:
                    more=groups[tuple(q.round(3))]&todo
                    stack.extend(more);part.update(more);todo.difference_update(more)
            part=sorted(part)
            if v[f[part],2].max()>27.9:remove[part]=True
    else:
        # Only the top of the integrated Resonance housing is above the new landing.
        z=v[:,2];m=z>21.5
        z[m]=21.5+(z[m]-21.5)*.686
    old=v[f[~remove]].reshape(-1,3)
    if old[:,2].max()>27.1 or old[:,2].max()<26.4:raise ValueError(key+' unexpected interface')
    data=dict(deleted=np.where(remove)[0].tolist(),count=len(f),nv=len(v),moved_above=21.5 if key=='angled' else None)
    (src/(key+'.json')).write_text(json.dumps(data))
    np.savez(w/(key+'_original.npz'),p=v,f=f[~remove])
    print(key,len(data['deleted']),old[:,2].max(),flush=True)
    return v,f[~remove]
for key in ['angled','vertical','tactical_vertical','canted','prism']:
    reference=interface(key)
    start();mount='top'
    # Shallow crown on a continuous support. The left-hand grip surface is below this assembly.
    slab('Grip • isolator',poly(300,0,64.5,19.65,2.23),25.89,27.36,4,.21)
    slab('Grip • crown',poly(300,0,67.,20.62,2.74),26.99,27.99956,1,.155)
    if key=='angled':
        slab('Resonance • stepped shoulder',poly(300,0,70.,18.44,2.76),24.98,26.67,0,.216)
    else:
        for j in [-1,1]:
            y=300+j*(20. if key=='canted' else 30.45)
            slab('Grip • keeper bridge',poly(y,0,8.6,24.24,1.19),24.42,27.59,3,.216)
    for sign,mount in ((1,'left'),(-1,'right')):
        height=23.5
        if key=='angled':
            slab('Resonance • lateral lock',poly(300,2.39,57.2,3.06,1.08),8.38,10.85,0,.165)
            for j in (-1.,1.):
                screw(300+j*21,2.47,10.86,1.27)
        else:
            span=40. if key=='canted' else 60.9
            for j in [-1.,1.]:
                y=300+j*span*.5
                slab('Grip • angled shoulder',poly(y,.03,9.13,8.19,1.48),10.83,13.48,0,.24)
                slab('Grip • recessed collar',poly(y,.11,7.08,6.44,1.27),13.43,13.68,1,.09)
                screw(y,.11,13.695,2.59)
            slab('Grip • spine',poly(300,2.12,span-7.8,2.26,.59),10.69,12.,0,.174)
            for j in (-1.,0.,1.):
                slab('Grip • index',poly(300+j*3.,2.12,1.7,.49,.13),11.76,12.08,7,.033)
    save_rig(-1,key,reference)


# The light uses its own reduced A762 housing and fitted sockets. Only replace the old interface.
for side in [1,2]:
    key='light'+str(side)
    with (batch/'Inputs'/(key+'.bin')).open('rb') as h:
        nv,ni=np.fromfile(h,'<i4',2);v=np.fromfile(h,'<f4',nv*3).reshape(-1,3).astype('d')
        f=np.fromfile(h,'<i4',ni).reshape(-1,3);ids=np.fromfile(h,'<i4')
    data=dict(deleted=np.where(ids==1)[0].tolist(),count=len(f),nv=len(v))
    (src/(key+'.json')).write_text(json.dumps(data))
    start();mount='side';sign=1;sy=307.027;height=62.006
    # Two separated clamp cheeks and a full flat bearing. Coordinates are relative to the light's local origin.
    slab('Lamp • dovetail contact',poly(sy,0,39.8,14.94,1.8),22.44,23.66,1,.122)
    slab('Lamp • backing seal',poly(sy,0,39.6,14.57,1.78),23.51,24.05,4,.07)
    form('Lamp • stepped rib',[(23.92,poly(sy,0,39.2,14.48,1.69)),(25.76,poly(sy,0,34.2,13.3,1.63)),(29.,poly(sy,0,28.7,12.69,1.48)),(34.0,poly(sy,0,26.1,12.06,1.45))],0,.17)
    for j in [-1.,1.]:
        slab('Lamp • jaws',poly(sy,j*7.13,29.,1.63,.61),23.37,27.26,3,.095)
        for k in [-1.,1.]:
            slab('Lamp • keeper',poly(sy+k*10.6,j*7.32,3.6,1.61,.46),24.69,28.08,0,.124)
        slab('Lamp • end',poly(sy+16.07*j,0,5.1,10.43,1.15),23.89,25.77,0,.12)
        screw(sy+16.07*j,0.,25.78,2.06)
    save_rig(-1,key,(v,f[ids==0]))
