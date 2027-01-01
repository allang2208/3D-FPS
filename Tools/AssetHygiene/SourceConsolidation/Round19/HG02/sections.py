"""Blender 5.1 -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P sections.py -- <SourceAssets> <new folder> [baseline.json]"""
import sys,json,hashlib,shutil,runpy
from pathlib import Path
import bpy,numpy as np
from io_scene_fbx import parse_fbx
args=sys.argv[sys.argv.index('--')+1:]
root,out=[Path(i).resolve() for i in args[:2]]
out.mkdir(parents=True,exist_ok=False)
source='PitViper2011Integration20261002'
si='PitViper2011SICompensator20261002'
files=[Path(si)/'author_body_sections.py']
poses={'single':'Single','l':'Dual/l','r':'Dual/r'}
for k,rel in poses.items():
    files.extend([Path(source)/rel/x for x in ['authoring.json',f'PitViper2011_{k}_Editable.blend']])
report=dict(blender=bpy.app.version_string,sources={},results={})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for p in files:
    q=out/p
    q.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(root/p,q)
    if sha(root/p)!=sha(q):raise ValueError(p)
    report['sources'][p.as_posix()]=sha(q)
for rel in poses.values():
    name=json.loads((out/source/rel/'authoring.json').read_text())['mesh']
    if Path(name).name!=name:raise ValueError(name)
runpy.run_path(str(out/files[0]),run_name='__main__')
def fbx(p):
    h=hashlib.sha256()
    def walk(n):
        h.update(n.id)
        h.update(bytes(n.props_type))
        for x in n.props:
            h.update(x.tobytes() if hasattr(x,'tobytes') else repr(x).encode())
        for c in n.elems:walk(c)
    for n in parse_fbx.parse(str(p))[0].elems:
        if n.id in (b'Objects',b'Connections',b'GlobalSettings',b'Definitions',b'Takes'):walk(n)
    return h.hexdigest()
def scene(p):
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
    if bpy.data.libraries:raise ValueError('linked scenes')
    h=hashlib.sha256()
    def add(v):h.update(repr(v).encode())
    def col(a,k,n,typ=np.float32):
        ar=np.empty(len(a)*n,dtype=typ)
        if len(a):a.foreach_get(k,ar)
        h.update(ar.tobytes())
    for ob in sorted(bpy.context.scene.objects,key=lambda x:x.name):
        add((ob.name,ob.type,np.asarray(ob.matrix_world).tolist()))
        m=ob.data
        if ob.type=='ARMATURE':
            for b in m.bones:add((b.name,b.parent and b.parent.name,np.array(b.matrix_local).tolist(),tuple(b.tail_local)))
        if ob.type!='MESH':continue
        col(m.vertices,'co',3)
        col(m.loops,'vertex_index',1,np.int32)
        col(m.polygons,'loop_total',1,np.int32)
        col(m.polygons,'material_index',1,np.int32)
        col(m.corner_normals,'vector',3)
        add([x and x.name for x in m.materials])
        add([g.name for g in ob.vertex_groups])
        for v in m.vertices:add([(g.group,g.weight) for g in v.groups])
        for l in m.uv_layers:
            add(l.name)
            col(l.data,'uv',2)
        for k in m.shape_keys.key_blocks if m.shape_keys else []:
            add((k.name,k.value,k.relative_key.name))
            col(k.data,'co',3)
    for a in sorted(bpy.data.actions,key=lambda a:a.name):
        add(a.name)
        for l in a.layers:
            for s in l.strips:
                for c in s.channelbags:
                    for fc in c.fcurves:
                        add((fc.data_path,fc.array_index))
                        col(fc.keyframe_points,'co',2)
    return dict(digest=h.hexdigest(),objects=len(bpy.context.scene.objects),actions=len(bpy.data.actions),packed=sorted(sha256(i.packed_file.data) for i in bpy.data.images if i.packed_file))
def sha256(s):return hashlib.sha256(s).hexdigest()
prior=json.loads(Path(args[2]).read_text()) if len(args)==3 else None
for k,rel in poses.items():
    path=Path(si)/'Integration20261003'/rel
    def fingerprint(folder):
        blend=folder/path/f'PitViper2011_{k}_CompensatorSections.blend'
        mesh=folder/path/json.loads((out/source/rel/'authoring.json').read_text())['mesh']
        return dict(scene=scene(blend),fbx=fbx(mesh))
    old=prior['results'][k]['baseline'] if prior else fingerprint(root)
    new=fingerprint(out)
    report['results'][k]=dict(baseline=old,current=new,equal=old==new)
(out/'sections.json').write_text(json.dumps(report,indent=2),encoding='utf8')
if not all(x['equal'] for x in report['results'].values()):raise ValueError('section comparison differs')
