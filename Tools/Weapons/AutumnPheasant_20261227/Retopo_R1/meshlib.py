import bpy,numpy as np
from paths_r import *
def mikk(m):
    m.update()
    for attempt in range(5):
        trouble={}
        for uv in m.uv_layers:
            m.calc_tangents(uvmap=uv.name)
            t=np.empty(len(m.loops)*3,'f');m.loops.foreach_get('tangent',t)
            trouble[uv.name]=set((np.flatnonzero(np.linalg.norm(t.reshape(-1,3),axis=-1)<.85)//3).tolist())
            m.free_tangents()
        bad=set.union(*trouble.values())
        if not bad:return 0
        if attempt==4:
            for i in bad:
                p=m.polygons[i];print('SLIVER',trouble,p.area,[list(m.vertices[j].co) for j in p.vertices],flush=True)
            return len(bad)
        ns=np.empty(len(m.loops)*3,'f');m.corner_normals.foreach_get('vector',ns);ns=ns.reshape(-1,3)
        if attempt==0:
            # Near-collinear cap fan. Open the sliver in its own plane without
            # moving the whole seam or breaking its welded boundary.
            for i in bad:
                face=m.polygons[i]
                vs=[m.vertices[j] for j in face.vertices]
                j=max(range(3),key=lambda a:(vs[a-1].co-vs[(a+1)%3].co).length)
                side=vs[(j+1)%3].co-vs[j-1].co
                off=vs[j].co-vs[j-1].co
                h=off-off.project(side)
                if 1.e-9<h.length<.0025*side.length:
                    vs[j].co+=h.normalized()*min(.000018,.0025*side.length-h.length)
            m.update()
        for name,faces in trouble.items():
            uv=m.uv_layers[name].data
            for i in faces:
                p=m.polygons[i]
                center=sum((np.array(uv[j].uv) for j in p.loop_indices))/3
                for a,j in enumerate(p.loop_indices):
                    ns[j]=p.normal
                    if attempt>0:
                        angle=.743*attempt+a*2*np.pi/3
                        uv[j].uv=center+np.array([np.cos(angle),np.sin(angle)])*(.44+.12*attempt)/4096
        m.normals_split_custom_set(ns);m.update()
def slots(k):
    if k=='BL01':return read(fit/'Refined/assemblies.json')[k]['slots']
    return list(read(stock/'stocks.json')['725_xuanyu' if k=='Xuanyu' else 'qr_performance']['slots'])
def build(key,t,material=None):
    name=keys[key].stem+('_High' if t=='hi' else '')
    d=np.load(W/(key+'-'+t+'.npz'))
    m=bpy.data.meshes.new(name)
    v,f=d['v'],d['f']
    m.vertices.add(len(v));m.vertices.foreach_set('co',v.ravel())
    m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
    m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    m.update(calc_edges=True)
    for label in slots(key):m.materials.append(material(label,key,t) if material else bpy.data.materials.get(label) or bpy.data.materials.new(label))
    m.polygons.foreach_set('material_index',d['mat'].ravel())
    m.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    uv=m.uv_layers.new(name='UVMap');uv.data.foreach_set('uv',d['uv'].ravel())
    if t=='lo':
        atlas=m.uv_layers.new(name='Projection',do_init=False)
        atlas.data.foreach_set('uv',np.load(W/(key+'-atlas.npy')).ravel())
        m.uv_layers.active_index=0;m.uv_layers[0].active_render=True
    m.update();m.normals_split_custom_set(d['n'].reshape(-1,3))
    ob=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(ob)
    return ob
