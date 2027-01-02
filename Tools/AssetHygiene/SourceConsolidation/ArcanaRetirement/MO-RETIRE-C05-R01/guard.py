"""Private Blender host, deny Python access outside the work tree and Blender runtime."""
import os,sys,runpy,hashlib,json
from pathlib import Path
import bpy,numpy as np
ROOT=Path.cwd().resolve()
RUNTIME=Path(bpy.app.binary_path).parent.resolve()
arg=sys.argv[sys.argv.index('--')+1:]
name,tool,*more=arg
seen=set()
def guard(event,args):
    if event in ('socket.connect','subprocess.Popen','os.system'):raise PermissionError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    path=Path(os.fsdecode(args[0])).resolve()
    if path.is_relative_to(ROOT):seen.add(path.relative_to(ROOT).as_posix())
    elif not path.is_relative_to(RUNTIME):raise PermissionError(path)
def ensure(v,why):
    if not v:raise ValueError(why)
def mat(m):return [list(v)for v in m]
def digest(v):return hashlib.sha256(v).hexdigest()
def fp(v):return digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
def arr(c,k,w,dtype='f4'):
    a=np.empty(len(c)*w,dtype)
    if len(a):c.foreach_get(k,a)
    return digest(a.tobytes())
def profile():
    d=bpy.data
    ensure(not d.libraries,'external libraries')
    bones={};geo={};actions={};images={};objects={}
    for s in d.armatures:
        for v in s.bones:bones[s.name+'/'+v.name]=[v.parent.name if v.parent else None,mat(v.matrix_local)]
    for o in d.objects:
        objects[o.name]=[o.type,o.parent.name if o.parent else None,[g.name for g in o.vertex_groups],[s.material.name if s.material else None for s in o.material_slots]]
    for m in d.meshes:
        weights=np.fromiter(((v.index,g.group,g.weight)for v in m.vertices for g in v.groups),dtype=[('v','u4'),('g','u4'),('w','f4')])
        geo[m.name]=dict(vertices=len(m.vertices),faces=len(m.polygons),coordinates=arr(m.vertices,'co',3),loops=arr(m.loops,'vertex_index',1,'i4'),
          materials=arr(m.polygons,'material_index',1,'i4'),uv={u.name:arr(u.uv,'vector',2)for u in m.uv_layers},weights=digest(weights.tobytes()),
          shapes={v.name:arr(v.data,'co',3)for v in m.shape_keys.key_blocks}if m.shape_keys else{})
    for a in d.actions:
        curves=[]
        for lyr in a.layers:
            for st in lyr.strips:
                for b in getattr(st,'channelbags',[]):
                    for c in b.fcurves:
                        points=c.keyframe_points
                        curves.append((c.data_path,c.array_index,len(points),arr(points,'co',2),arr(points,'handle_left',2),arr(points,'handle_right',2),arr(points,'interpolation',1,'i4')))
        actions[a.name]=dict(frames=list(a.frame_range),curves=len(curves),keys=sum(x[2]for x in curves),sig=fp(sorted(curves)),markers={x.name:x.frame for x in a.pose_markers})
    for img in d.images:
        if img.source!='FILE'or not img.filepath and not img.packed_file:continue
        if img.packed_file:h=digest(img.packed_file.data)
        else:
            p=Path(bpy.path.abspath(img.filepath)).resolve()
            ensure(p.is_relative_to(ROOT)and p.is_file(),p)
            with p.open('rb')as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        images[img.name]=[h,img.colorspace_settings.name,img.alpha_mode]
    return dict(geometry=geo,bones=bones,objects=objects,images=images,actions=actions,fps=bpy.context.scene.render.fps)
sys.dont_write_bytecode=True
sys.addaudithook(guard)
bpy.context.preferences.filepaths.save_version=0
if more:
    src=(ROOT/more[0]).resolve(strict=True);ensure(src.is_relative_to(ROOT),src)
    bpy.ops.wm.open_mainfile(filepath=str(src),use_scripts=False,load_ui=False)
if tool!='inspect':
    runpy.run_path(str(ROOT/'Tools/HeQue'/tool),run_name='__main__')
    f=Path(bpy.data.filepath).resolve()
    ensure(f.is_relative_to(ROOT) and f.is_file(),f)
    bpy.ops.wm.open_mainfile(filepath=str(f),use_scripts=False,load_ui=False)
out=profile()
for file,value in [(name+'.json',out),(name+'-reads.json',sorted(seen))]:
    with (ROOT/file).open('x',encoding='utf-8')as f:json.dump(value,f,sort_keys=True,ensure_ascii=False)
