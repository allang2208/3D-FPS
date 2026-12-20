"""Read actual render-visible meshes and material graphs of the requested saved version."""
import sys, json,collections
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
key=sys.argv[sys.argv.index('--')+5]
sc=open_file(old if key=='R4' else new)
rec={'revision':key,'materials':{},'uv':{},'external_missing':[],'objects_without_material':[]}
def under(socket,seen):
    for link in socket.links:
        f=link.from_node
        if f.name in seen:continue
        seen.add(f.name)
        for a in f.inputs:under(a,seen)
def info(m):
    if not m.use_nodes:return {'type':'plain'}
    nt=m.node_tree
    connected=set()
    for o in nt.nodes:
        if o.type=='OUTPUT_MATERIAL' and o.is_active_output:under(o.inputs[0],connected)
    res={'object_count':0,'connected_nodes':dict(collections.Counter(o.type for o in nt.nodes if o.name in connected))}
    res['maps']={}
    res['links']=[]
    for o in nt.nodes:
        if o.name not in connected:continue
        if o.type=='TEX_IMAGE':
            im=o.image
            if not im:rec['external_missing'].append(m.name+' : unbound');continue
            p=Path(bpy.path.abspath(im.filepath))
            if not im.packed_file and not p.exists():rec['external_missing'].append(str(p))
            res['maps'][im.name]=dict(path=im.filepath,space=im.colorspace_settings.name,dimensions=list(im.size))
        for v in o.outputs:
            for link in v.links:
                if link.to_node.name in connected or link.to_node.type=='OUTPUT_MATERIAL':
                    res['links'].append([o.name,v.name,link.to_node.name,link.to_socket.name])
    return res
objs=set()
def collect(g):
    if not g.hide_render:
        objs.update(o for o in g.objects if not o.hide_render and o.type=='MESH')
        for c in g.children:collect(c)
collect(sc.collection)
inputs={}
if key=='R5':
    for group in ('Guard','Receiver','Emitter'):
        source=dict(np.load(work/(group+'.npz')))
        uv=source['uv'];parts=source['part']
        active=np.unique(parts)
        mappings={str(source['names'][i]):uv[parts==i] for i in active}
        inputs[group]=mappings
    rec['saved_uv_vs_bake']={group:{'changed':[],'unseen':[],'triangles_compared':0} for group in inputs}
for ob in sorted(objs,key=lambda a:a.name):
    if not ob.data.materials:rec['objects_without_material'].append(ob.name)
    for i,m in enumerate(ob.data.materials):
        if m==None:continue
        if m.name not in rec['materials']:rec['materials'][m.name]=info(m)
        d=rec['materials'][m.name];d['object_count']=d.get('object_count',0)+1
        if m.name.startswith(('EA R4  |','EA R5  |')):
            uv=ob.data.uv_layers.get('UV0')
            z=rec['uv'].setdefault(m.name,{'no_uv':[],'nonfinite':0,'outside':0,'zero_uv_area':0,'triangles':0,'uv_area':0.})
            if not uv:z['no_uv'].append(ob.name);continue
            arr=np.empty(len(uv.data)*2,'f');uv.data.foreach_get('uv',arr);arr=arr.reshape(-1,2)
            z['nonfinite']+=int((~np.isfinite(arr)).sum())
            z['outside']+=int(((arr<-.000001)|(arr>1.000001)).sum())
            ob.data.calc_loop_triangles()
            tr=ob.data.loop_triangles;ids=np.empty(len(tr)*3,'i');tr.foreach_get('loops',ids)
            F=arr[ids.reshape(-1,3)].astype('d')
            if key=='R5':
                group=m.name.split('|')[1].split('•')[0].strip()
                comp=rec['saved_uv_vs_bake'][group]
                before=inputs[group].pop(ob.name,None)
                if before is None or before.shape!=F.shape or not np.array_equal(before,F):
                    comp['changed'].append(ob.name)
                else:
                    comp['triangles_compared']+=len(F)
            P=F[:,1]-F[:,0];Q=F[:,2]-F[:,0];area=np.abs(P[:,0]*Q[:,1]-P[:,1]*Q[:,0])*.5
            z['zero_uv_area']+=int((area<1e-15).sum());z['uv_area']+=float(area.sum());z['triangles']+=len(area)
for k,d in inputs.items():rec['saved_uv_vs_bake'][k]['unseen']=list(d.keys())
rec['render_meshes']=len(objs)
print(rec.get('saved_uv_vs_bake',{}),flush=True)
(dest/(key+'_material_nodes.json')).write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8')
print(rec['uv'],rec['external_missing'],rec['objects_without_material'],flush=True)
for m,d in rec['materials'].items():print(m,d['object_count'],[(n,v['dimensions'],v['space']) for n,v in d.get('maps',{}).items()])
