from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import bpy,bmesh,numpy as np,json,pickle,math
from mathutils import Vector
from collections import defaultdict
import studio as st,author,levels,parallax
from math import sqrt,cos,sin,pi
def panel(s,lod):
    # Curved end, cropped corners, shallow central crown and a three-cut bright bevel.
    nx,ny=((72,44),(36,24),(18,14))[lod]
    vs=[];fs=[];uvs=[]
    def add(x,y,z):
        vs.append([x,y*s,z])
        return len(vs)-1
    def poly(ind,uv):
        if s>0:ind=ind[::-1];uv=uv[::-1]
        # Triangulate for a stable tangent space in the three mesh resolutions.
        for i in range(1,len(ind)-1):
            fs.append([ind[j] for j in (0,i,i+1)])
            uvs.append([uv[j] for j in (0,i,i+1)])
    def chart(i):
        x,y,z=vs[i]
        return (2048.-s*(x-609.5)*39,1024.+(z-42.61)*39)
    def outline(q):
        z=q*20.84
        x0=563.-sqrt(max(0,4.6**2-max(0.,abs(z)-16.24)**2))
        x1=638.58+22*sqrt(max(0,1.-q*q))
        return x0,x1
    front=[]
    for j in range(ny+1):
        q=-cos(j*pi/ny)
        x0,x1=outline(q)
        arr=[]
        for i in range(nx+1):
            u=i/nx
            x=x0+(x1-x0)*u
            z=42.61+20.84*q
            y=18.94+.14*(1-q*q)*sin(pi*u)
            arr.append(add(x,y,z))
        front.append(arr)
    for j in range(ny):
        for i in range(nx):
            indices=[front[j][i],front[j][i+1],front[j+1][i+1],front[j+1][i]]
            poly(indices,[chart(t) for t in indices])
    edge=front[0][:-1]+[q[-1] for q in front[:-1]]+front[-1][:0:-1]+[q[0] for q in front[:0:-1]]
    rim=np.array([vs[i] for i in edge])[:,[0,2]]
    a=np.roll(rim,-1,axis=0)-rim;ds=np.linalg.norm(a,axis=1)
    l=a/ds[:,None]
    out=l+np.roll(l,1,axis=0);out=out[:,[1,0]]*[1,-1]
    out=out/np.linalg.norm(out,axis=1)[:,None]
    sx=18+np.r_[0,np.cumsum(ds)]/ds.sum()*4060
    prev=edge;z0=22
    for radius,y,z1 in [(0.20,18.915,48),(.39,18.73,74),(.48,18.43,100),(.48,17.16,157)]:
        ring=[add(x,y,z) for x,z in rim+out*radius]
        for k in range(len(ring)):
            k1=(k+1)%len(ring)
            poly([prev[k1],prev[k],ring[k],ring[k1]],[(sx[k+1],z0),(sx[k],z0),(sx[k],z1),(sx[k+1],z1)])
        prev=ring;z0=z1
    centre=add(607.,17.16,42.61)
    def back(i):return ((vs[i][0]-557)*38.6+17,1969+(vs[i][2]-42.61)*2.73)
    for k in range(len(prev)):
        v=[prev[(k+1)%len(prev)],prev[k],centre]
        poly(v,[back(i) for i in v])
    uv=np.array(uvs,'f');uv[:,:,1]+=2048 if s>0 else 0
    return np.array(vs),np.array(fs),uv/4096.

def mesh(collection,name,points,tri,uv,groups,mat,rig=None):
    g=bpy.data.meshes.new(name)
    g.from_pydata(((points-[500,0,0])*.001).tolist(),[],tri.tolist())
    g.update();g.polygons.foreach_set('use_smooth',np.ones(len(tri),bool))
    tex=g.uv_layers.new(name='UV0');tex.data.foreach_set('uv',np.array(uv,'f').ravel())
    bm=bmesh.new();bm.from_mesh(g)
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle()>1.26:e.smooth=False
    bm.to_mesh(g);bm.free();g.update()
    g.materials.append(mat);obj=bpy.data.objects.new(name,g);collection.objects.link(obj)
    if not rig:
        obj['joint']='tag_sling';obj['sheet']=2
    else:
        obj.parent=rig
        for k,idx in groups.items():obj.vertex_groups.new(name=k).add(idx,1.,'REPLACE')
        obj.modifiers.new('Rigid bone follower','ARMATURE').object=rig
    return obj

def cap_trim(v):
    x=v[:,0]
    a=np.clip((x-766)/14.,0,1)
    v[:,2]+=.28+1.92*a*a*(3.-2.*a)

def tables(materials,rig):
    pieces=pickle.load((WORK/'seated.pkl').open('rb'));counts={}
    for lod in (1,2):
        col=bpy.data.collections.new('0%d  /  LOD%d • light'%(lod+2,lod));st.scene.collection.children.link(col)
        counts[lod]=0
        for j,label in enumerate(st.labels):
            groups=defaultdict(list);P=[];F=[];UV=[]
            def include(triple,bone):
                p,f,uv=triple
                groups[bone].extend(range(len(P),len(P)+len(p)))
                F.extend(f+len(P));P.extend(p);UV.extend(uv)
            if j<2:
                for p in pieces:
                    if p['sheet']==j:
                        if p['name'].startswith('22 '):cap_trim(p['v'])
                        include(levels.lower(p,lod),p['bone'])
            else:
                for s in (-1,1):include(panel(s,lod),'tag_sling')
            mesh(col,'AP_'+label+'_LOD'+str(lod),np.asarray(P),np.asarray(F),UV,groups,materials[j],rig)
            counts[lod]+=len(F)
        col.hide_render=True;col.hide_viewport=True
    counts[0]=sum(len(q.data.polygons) for q in st.scene.objects if q.get('joint'))
    (MASTER/'Levels.json').write_text(json.dumps(counts))
    print('LOD',counts)
def finish(m,label):
    nd=m.node_tree.nodes
    pr=next(n for n in nd if n.type=='BSDF_PRINCIPLED')
    normal=next(n for n in nd if n.type=='NORMAL_MAP')
    if label=='Walnut':
        normal.inputs['Strength'].default_value=.65
        pr.inputs['Coat Roughness'].default_value=.236
        pr.inputs['Coat IOR'].default_value=1.455
        pr.inputs['Specular IOR Level'].default_value=.35
    elif label=='Bluing':
        normal.inputs['Strength'].default_value=.235
        pr.inputs['Anisotropic'].default_value=.26
        pr.inputs['Coat Roughness'].default_value=.225
    else:parallax.connect(m,MASTER)
def studio():
    st.setup()
    st.work=author.work=WORK
    st.master=author.master=MASTER;st.review=REVIEW
    scene=st.scene
    for ob in list(scene.objects):
        if ob.get('sheet')==2 or ob.name.startswith('15 '):bpy.data.objects.remove(ob,do_unlink=True)
        elif ob.name.startswith('22 ') and ob.type=='MESH':
            v=np.array([a.co for a in ob.data.vertices])*1000+[500,0,0]
            cap_trim(v)
            ob.data.vertices.foreach_set('co',np.array((v-[500,0,0])*.001,'f').ravel())
            ob.data.update()
    for ob in scene.objects:
        if ob.type=='LIGHT':
            if 'Silk' in ob.name:ob.data.size_y=.51;ob.data.energy=9.25
            if 'Brush' in ob.name:ob.data.energy=2.3
            if 'High edge' in ob.name:ob.data.energy=8.6
            if 'Ribbon' in ob.name:ob.data.energy=1.6
            if 'Bounce' in ob.name:ob.data.energy=2.4;ob.data.size_y=.27
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.43
    for n in scene.world.node_tree.nodes:
        if n.type=='BACKGROUND' and n.inputs[0].is_linked:n.inputs[1].default_value=.33
    mats=[]
    for j,label in enumerate(st.labels):
        mat=author.pbr(label);finish(mat,label);mats.append(mat)
        for ob in scene.objects:
            if ob.get('sheet',-1)==j:
                ob.data.materials.clear();ob.data.materials.append(mat)
    for s,code in [(-1,'Obverse'),(1,'Reverse')]:
        mesh(scene.collection.children[0],'30 • Chased silver | '+code,*panel(s,0),{},mats[2])
    rig=author.rig_scene()
    if 'trial' in st.args:
        for v in st.args[1:]:st.render(v,1760,14,'Dev_')
        return
    tables(mats,rig)
    st.camera('Hero',3840);st.devices();scene.cycles.samples=40
    for ob in bpy.data.images:
        if ob.source=='FILE' and ob.filepath and not ob.packed_file:
            ob.pack();ob.filepath='//Textures/'+Path(ob.filepath).parent.name+'/'+Path(ob.filepath).name
    scene.render.filepath='//R4_Hero.png'
    scene.render.image_settings.color_mode='RGB'
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER/'AutumnPheasant.blend'),compress=True,relative_remap=False)
if __name__=='__main__':studio()
