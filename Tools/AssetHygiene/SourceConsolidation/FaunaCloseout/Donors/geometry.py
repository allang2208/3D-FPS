"""Re-export shape topology, mapped weights, UVs, layer keys and the two fitted StyleV1 FBX from packed sources."""
import sys,os,hashlib,json
from pathlib import Path
import bpy,numpy as np
base=Path.cwd().resolve()
exe=Path(bpy.app.binary_path).parent
def require(ok,item):
 if not ok:raise ValueError(str(item))
def stable(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sig(a):return hashlib.sha256(a.tobytes()).hexdigest()
seen=set()
def guard(event,args):
 if event in ('subprocess.Popen','socket.connect','os.system'):raise PermissionError(event)
 if event!='open' or not isinstance(args[0],(str,bytes)):return
 p=Path(os.fsdecode(args[0])).resolve()
 if p.is_relative_to(base):seen.add(p.relative_to(base).as_posix());return
 if not p.is_relative_to(exe):raise PermissionError(p)
def grab(records,attribute,n,dtype='f4'):
 a=np.empty(len(records)*n,dtype=dtype)
 records.foreach_get(attribute,a)
 return a.reshape(-1,n)
def generate(src,out,style):
 require(bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)=={'FINISHED'},src)
 require(not bpy.data.libraries,src)
 arrays={};models={};images={};bones={};motion={}
 for j,mesh in enumerate(sorted(bpy.data.meshes,key=lambda x:x.name)):
  k='m'+str(j)
  arrays[k+'_xyz']=grab(mesh.vertices,'co',3)
  arrays[k+'_loops']=grab(mesh.loops,'vertex_index',1,'i4')
  arrays[k+'_materials']=grab(mesh.polygons,'material_index',1,'i4')
  arrays[k+'_start']=grab(mesh.polygons,'loop_start',1,'i4')
  arrays[k+'_skin']=np.fromiter(((v.index,g.group,g.weight)for v in mesh.vertices for g in v.groups),dtype=[('vertex','i4'),('group','i4'),('weight','f4')])
  for u,uv in enumerate(mesh.uv_layers):arrays[k+'_uv'+str(u)]=grab(uv.uv,'vector',2)
  models[k]=dict(mesh=mesh.name,verts=len(mesh.vertices),polys=len(mesh.polygons),skin=len(arrays[k+'_skin']),uv=[v.name for v in mesh.uv_layers],slots=[m.name if m else None for m in mesh.materials])
 for arm in bpy.data.armatures:
  bones[arm.name]=[[b.name,b.parent.name if b.parent else None,[list(v)for v in b.matrix_local]]for b in arm.bones]
 for j,a in enumerate(sorted(bpy.data.actions,key=lambda x:x.name)):
  k='a'+str(j);channels=[];keys=[];offset=0
  for i,layer in enumerate(a.layers):
   for strip in layer.strips:
    for bag in getattr(strip,'channelbags',[]):
     for f in bag.fcurves:
      pts=f.keyframe_points
      keys.append(np.hstack([grab(pts,name,2)for name in ('co','handle_left','handle_right')]+[grab(pts,'interpolation',1,'i4').astype('f4')]))
      channels.append([i,bag.slot_handle,f.data_path,f.array_index,offset,len(pts)])
      offset+=len(pts)
  arrays[k]=np.concatenate(keys) if keys else np.empty((0,7),dtype='f4')
  motion[k]=dict(name=a.name,keys=offset,channels=channels)
 for img in bpy.data.images:
  if img.source!='FILE':continue
  packed=img.packed_file
  images[img.name]=dict(origin=img.filepath,colors=img.colorspace_settings.name,packed=hashlib.sha256(packed.data).hexdigest()if packed else None)
 mapped={ob.name:[ob.type,ob.parent.name if ob.parent else None,[v.name for v in ob.vertex_groups]] for ob in bpy.data.objects}
 out.mkdir(parents=True)
 (out/'author.json').write_bytes(stable(dict(images=images,objects=mapped,bones=bones,curves=motion,geometry=models)))
 np.savez(out/'geometry.npz',**arrays)
 with np.load(out/'geometry.npz',allow_pickle=False) as v:
  require(set(v.files)==set(arrays) and all(v[n].tobytes()==a.tobytes()for n,a in arrays.items()),src)
 if style and src.parent.name in ('handbrain','maggot'):
  settings=json.loads((src.parents[1]/'settings.json').read_bytes())[src.parent.name]
  meshes=[bpy.data.objects[name]for name in settings['objects']]
  rig=next(m.object for ob in meshes for m in ob.modifiers if m.type=='ARMATURE')
  for ob in meshes:
   for attr in list(ob.data.attributes):
    if attr.name.startswith('Style')or attr.name in ['SurfaceRegion','SculptNail','SculptArea']:ob.data.attributes.remove(attr)
  bpy.ops.object.select_all(action='DESELECT')
  for ob in meshes:ob.select_set(True)
  bpy.context.view_layer.objects.active=meshes[0]
  if len(meshes)>1:bpy.ops.object.join()
  mesh=bpy.context.view_layer.objects.active
  bpy.ops.object.select_all(action='DESELECT');mesh.select_set(True);rig.select_set(True)
  bpy.context.view_layer.objects.active=rig
  export=out/('SK_'+src.parent.name+'_StyleV1.fbx')
  bpy.ops.export_scene.fbx(filepath=str(export),use_selection=True,object_types={'ARMATURE','MESH'},path_mode='STRIP',embed_textures=False,add_leaf_bones=False,bake_anim=False,axis_forward='-Y',axis_up='Z',bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False)
 return dict(meshes=len(models),verts=sum(t['verts']for t in models.values()),actors=len(bones),actions=len(motion),keys=sum(t['keys']for t in motion.values()),images=len(images),pack_count=sum(bool(t['packed'])for t in images.values()),author=sha(out/'author.json'),arrays={name:sig(d)for name,d in arrays.items()})
sys.addaudithook(guard)
cfg=json.loads((base/'index.json').read_bytes());r={}
for h,g in cfg['objects'].items():
 rel=g['owner']
 if not rel.endswith('.blend'):continue
 src=base/'Inputs'/rel
 require(src.is_file()and sha(src)==h,rel)
 r[h]=generate(src,base/'Export'/h,cfg['id']=='MO-DONOR-STYLE-R01')
 print(rel,r[h]['verts'],r[h]['keys'],flush=True)
(base/'geometry.json').write_bytes(stable(dict(models=r,reads=sorted(seen))))
