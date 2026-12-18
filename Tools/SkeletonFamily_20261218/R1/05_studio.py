"""Blender authoring, game export and isolated review of the illustrated stock."""
from pathlib import Path
import bpy,sys,numpy as np,json,pickle
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent;root=tool.parents[2]
name=tool.parent.name;wk=root/'Work'/name/tool.name;prod=Path('F:/FPSGAMEData/ArtProduction')/name/tool.name
rev=Path('F:/FPSGAMEData/ArtReviews')/name/tool.name
args=sys.argv[sys.argv.index('--')+1:]
final='final' in args
pbr=final or 'pbr' in args
dst=rev if final else wk
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name='SKELETON    /    SERIES 03'
pk,ch,labels,pal,parts=pickle.load(open(wk/('uv.pkl' if pbr else 'model.pkl'),'rb'))
def coll(name):
 c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
new=coll('01   /   Skeleton  •  03')
source=coll('02   /   Original silhouette • hidden')
studio=coll('03   /   Studio')
mats={}
def mat(n):
 if n in mats:return mats[n]
 key=('Anodized','Steel','Polymer','Rubber')[n] if pbr else list(pal)[n]
 m=bpy.data.materials.new('M_SKF_'+key);m.use_nodes=True
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 if not pbr:
  rgb,r,met,_=pal[key]
  bs.inputs['Base Color'].default_value=(*[(x/255)**2.2 for x in rgb],1.)
  bs.inputs['Roughness'].default_value=r;bs.inputs['Metallic'].default_value=met
 else:
  bs.location=(160,30);nt.nodes.get('Material Output').location=(600,30)
  def tex(k,dx,dy):
   t=nt.nodes.new('ShaderNodeTexImage')
   t.image=bpy.data.images.load(str((prod if final else wk)/'PBR'/('T_SKF_'+k+'.png')),check_existing=True)
   t.image.colorspace_settings.name='sRGB' if k=='BaseColor' else 'Non-Color'
   t.location=dx,dy;t.label=k+'  4K';return t
  color=tex('BaseColor',-735,510)
  orm=tex('ORM',-735,132)
  normal=tex('NormalGL',-735,-248)
  sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-392,140);nt.links.new(orm.outputs[0],sep.inputs[0])
  blend=nt.nodes.new('ShaderNodeMixRGB');blend.blend_type='MULTIPLY';blend.inputs[0].default_value=.27;blend.location=(-110,380)
  nt.links.new(color.outputs[0],blend.inputs[1]);nt.links.new(sep.outputs[0],blend.inputs[2])
  nt.links.new(blend.outputs[0],bs.inputs['Base Color']);nt.links.new(sep.outputs[1],bs.inputs['Roughness']);nt.links.new(sep.outputs[2],bs.inputs['Metallic'])
  nm=nt.nodes.new('ShaderNodeNormalMap');nm.location=(-258,-262);nm.uv_map='UV0_Surface'
  nt.links.new(normal.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],bs.inputs['Normal'])
  nt.nodes.active=color
 mats[n]=m;return m
def map_mat(i):
 if not pbr:return int(i)
 key=list(pal)[i];kind=pal[key][3]
 if kind=='rubber':return 3
 if kind=='poly':return 2
 if key in ('tube','satin','edge','flute'):return 1
 return 0
def emit(label,p,f,idx,coll,uv=None):
 me=bpy.data.meshes.new(label)
 me.from_pydata(p.tolist(),[],f.tolist());me.update()
 obj=bpy.data.objects.new(label,me);coll.objects.link(obj)
 keys,ind=np.unique(idx,return_inverse=True)
 for k in keys:me.materials.append(mat(k))
 me.polygons.foreach_set('material_index',np.asarray(ind,'i').ravel())
 me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
 me.set_sharp_from_angle(angle=np.deg2rad(33));me.update()
 if uv is not None:
  coords=uv.copy();coords[:,:,1]=1.-coords[:,:,1]
  ul=me.uv_layers.new(name='UV0_Surface')
  ul.data.foreach_set('uv',np.ascontiguousarray(coords,'f').ravel())
 if coll==new:
  # Preserve large side and end planes independently of perimeter fillets.
  fc=np.zeros((len(f),3),'f');me.polygons.foreach_get('normal',fc.ravel())
  sharp=np.max(abs(fc),axis=1)>.999999
  cn=np.zeros((len(me.loops),3),'f');me.corner_normals.foreach_get('vector',cn.ravel())
  close=np.repeat(sharp,3)&(np.sum(cn*np.repeat(fc,3,axis=0),axis=1)>.94)
  cn[close]=np.repeat(fc,3,axis=0)[close];me.normals_split_custom_set(cn.tolist())
  obj['Game parent']='WPN_root';obj['Slot']='stock / skeleton'
 return obj
for o in pk:
 p=o['p']
 # Same origin, axis reflection and scale as the shipped 191 donor.
 xyz=np.column_stack((p[:,2]+.688,p[:,0]+46.,90.-p[:,1]))*.001
 emit(o['label'],xyz,o['f'][:,::-1],np.array([map_mat(k) for k in o['mat']]),new,o['packed'][:,::-1] if pbr else None)
if not pbr and (wk/'original.npz').exists():
 d=np.load(wk/'original.npz')
 emit('Original shape  /  neutral material groups',d['p'],d['f'],np.array([list(pal).index(k) for k in ['frame','handle','rubber','frame']])[d['m']],source)
source.hide_render=source.hide_viewport=True
sc.render.engine='CYCLES'
pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
for d in pref.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
sc.cycles.samples=26 if final else 8;sc.cycles.use_denoising=True;sc.cycles.max_bounces=4
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.07
wr=bpy.data.worlds.new('Graphite sweep');sc.world=wr;wr.use_nodes=True
nt=wr.node_tree;nt.nodes.clear()
wall=nt.nodes.new('ShaderNodeBackground');wall.inputs[0].default_value=(.044,.052,.063,1)
env=nt.nodes.new('ShaderNodeBackground');env.inputs[0].default_value=(.54,.59,.66,1);env.inputs[1].default_value=.40
path=nt.nodes.new('ShaderNodeLightPath');mix=nt.nodes.new('ShaderNodeMixShader');out=nt.nodes.new('ShaderNodeOutputWorld')
for a,b in [(path.outputs[0],mix.inputs[0]),(env.outputs[0],mix.inputs[1]),(wall.outputs[0],mix.inputs[2]),(mix.outputs[0],out.inputs[0])]:nt.links.new(a,b)
centre=Vector((.000688,.171,.029))
def light(label,v,power,w,h,col):
 d=bpy.data.lights.new(label,'AREA');d.shape='RECTANGLE';d.size=w;d.size_y=h;d.energy=power;d.color=col
 o=bpy.data.objects.new(label,d);studio.objects.link(o);o.location=centre+Vector(v);o.rotation_euler=Vector(v).to_track_quat('Z','Y').to_euler()
light('01 / long softbox',(.16,-.15,.24),1.87,.41,.13,(1,.942,.86))
light('02 / upper rim',(-.156,.086,.19),2.43,.38,.065,(.78,.881,1))
light('03 / rear',(.04,.245,.079),1.48,.205,.17,(.985,.911,.85))
light('04 / face',(.225,.02,.012),.346,.31,.15,(.92,.95,1))
light('05 / toe',(.045,-.13,-.14),.612,.28,.075,(.78,.865,1))
light('06 / reverse',(-.22,.013,.047),.834,.285,.144,(.962,.967,1))
shots={}
def camera(k,pt,v,span,ratio):
 d=bpy.data.cameras.new(k);d.type='ORTHO';d.ortho_scale=span;d.clip_start=.001;d.clip_end=5.
 o=bpy.data.objects.new(k,d);studio.objects.link(o);o.location=Vector(pt)+Vector(v).normalized()*.75;o.rotation_euler=Vector(v).to_track_quat('Z','Y').to_euler()
 shots[k]=o,ratio
camera('Hero',centre,(1,.455,.303),.262,.608)
camera('Side',centre,(1,0,0),.274,.516)
camera('Reverse',centre,(-1,-.31,.184),.27,.575)
camera('Inlay',(.0,.236,.054),(1,.213,.26),.139,.572)
camera('Heel',(.0,.27,.018),(.532,1,.318),.147,.91)
camera('Seat',(.0,.091,.061),(1,-.61,.366),.111,.614)
camera('Cheek',(.0,.179,.071),(.446,.22,1),.15,.507)
sc.camera=shots['Hero'][0];sc.render.resolution_x=2350;sc.render.resolution_y=1429
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
for scr in bpy.data.screens:
 for area in scr.areas:
  if area.type!='VIEW_3D':continue
  v=area.spaces.active;v.lens=50;v.clip_start=.0008;v.show_region_toolbar=False;v.overlay.show_overlays=False;v.show_gizmo=False
  v.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion()
  v.region_3d.view_location=centre;v.region_3d.view_distance=.201;v.region_3d.view_perspective='ORTHO'
  v.shading.type='RENDERED';v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
if final:
 dst.mkdir(exist_ok=True,parents=True)
 bpy.ops.object.select_all(action='DESELECT')
 # Bake a lighter in-game LOD0 from independent copies. Do not collapse the master.
 game=coll('GAME   /   LOD0 • hidden')
 summary={}
 for ob in list(new.objects):
  proxy=ob.copy();proxy.data=ob.data.copy();game.objects.link(proxy)
  proxy.name='SKT_'+ob.name[:2];proxy.data.name=proxy.name
  bpy.context.view_layer.objects.active=proxy;proxy.select_set(True)
  de=proxy.modifiers.new('View mesh','DECIMATE')
  de.ratio=[.30,.44,.35,.28,.38,.28,.38,.35][int(ob.name[:2])-1]
  de.use_collapse_triangulate=True
  bpy.ops.object.modifier_apply(modifier=de.name)
  proxy.data.calc_loop_triangles()
  summary[proxy.name]=[len(ob.data.polygons),len(proxy.data.loop_triangles)]
  proxy.select_set(False)
 (prod/'geometry.json').write_text(json.dumps(summary,indent=2))
 print('GAME',sum(s[1] for s in summary.values()))
 for ob in game.objects:ob.select_set(True)
 bpy.context.view_layer.objects.active=game.objects[0]
 bpy.ops.export_scene.fbx(filepath=str(prod/'SM_SK_Frame_R3.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
 bpy.ops.object.select_all(action='DESELECT')
 game.hide_render=game.hide_viewport=True
 bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(prod/'SK_Frame_R3.blend'),compress=True)
for k in args:
 use='Side' if k=='Old' else 'Hero' if k=='Game' else k
 if use not in shots:continue
 sc.camera,ratio=shots[use];source.hide_render=k!='Old';new.hide_render=k=='Old'
 if final:
  game.hide_render=k!='Game'
  new.hide_render=k=='Game'
 sc.render.resolution_x=(2360 if use in ('Hero','Side','Reverse') else 1720) if final else 1216
 sc.render.resolution_y=round(sc.render.resolution_x*ratio)
 sc.render.filepath=str(dst/(k+'.png'))
 bpy.ops.render.render(write_still=True)
 print('STUDIO',k,flush=True)
