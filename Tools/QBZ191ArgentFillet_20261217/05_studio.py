# Argent, 191 reference set. Standalone Blender authoring and review.
import bpy,sys,math,json,os,pickle
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1];name=tool.name
wk=root/'Work'/name
art=Path('F:/FPSGAMEData/ArtProduction')/name
review=Path('F:/FPSGAMEData/ArtReviews')/name
args=sys.argv[sys.argv.index('--')+1:]
final='final' in args
pbr='plain' not in args
texdir=art/'PBR' if final else wk/'PBR'
dest=review if final else wk
if 'baseline' in args:
 assert 'nosave' in args
 dest=wk/'Baseline'
 wk=wk.parent/'QBZ191ArgentProw_20261217'
 art=art.parent/'QBZ191ArgentProw_20261217'
 texdir=art/'PBR'
dest.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name='ARGENT   /   191   /   R3.1'
with bpy.data.libraries.load(str(art/'Inputs/native.blend'),link=False) as (a,b):
 b.objects=[key for key in a.objects if not any(s in key.lower() for s in ('magazine','drum','qbz_rail_tooth'))]
def coll(n):
 c=bpy.data.collections.new(n);sc.collection.children.link(c);return c
rigcol=coll('RIG  /  QBZ191 native bind')
refs=coll('FIT  /  factory options [off]')
variants=coll('FIT  /  accessory options [off]')
for ob in b.objects:
 if ob.type=='ARMATURE':r=ob;rigcol.objects.link(ob);continue
 if not ob.name.startswith('FIT'):continue
 if ob.name.startswith('FIT • SM_'):variants.objects.link(ob)
 else:refs.objects.link(ob)
refs.hide_render=variants.hide_render=True
refs.hide_viewport=variants.hide_viewport=True
r.hide_render=True;r.hide_set(True);r.data.pose_position='REST'
bpy.context.view_layer.update()
T=Matrix(json.loads((wk/'base_pose.json').read_text())['T'])
S=1.22/1502.;mid=795.;level=306.35
def local(s,t,d):return Vector((d*S+.000688,(s-mid)*S,(level-t)*S+.060775))
def point(s,t,d):return T@local(s,t,d)
def direction(a,b,c):return T.to_3x3()@Vector((a,b,c))
pk,ch,labels,palette,groups=pickle.load((wk/('uv.pkl' if pbr else 'model.pkl')).open('rb'))
keys=list(palette);collections={k:coll(k) for k in groups}
atlas=['A   /   Receiver','B   /   Argent and amber','C   /   Carbon and grip']
def linear(x):
 u=x/255.
 return u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4
def material(name):
 m=bpy.data.materials.new(name);m.use_nodes=True
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');bs.location=(480,0);nt.nodes.get('Material Output').location=(880,0)
 return m,nt,bs
def plain(key):
 rgb,rough,metal,s=palette[key];m,nt,bs=material(key)
 bs.inputs['Base Color'].default_value=(*map(linear,rgb),1);m.diffuse_color=bs.inputs['Base Color'].default_value
 bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 if key in ['heat','line','fire','goldlit']:
  bs.inputs['Emission Color'].default_value=bs.inputs['Base Color'].default_value;bs.inputs['Emission Strength'].default_value=3.
 return m
protos={k:plain(k) for k in keys}
def mapped(i,glass):
 m,nt,bs=material('M_AG_'+('C • smoked window' if glass else atlas[i]))
 m.diffuse_color=(.08,.08,.08,1)
 def texture(f,x,y):
  path=texdir/('T_AG_'+chr(65+i)+'_'+f+'.png')
  im=bpy.data.images.load(str(path),check_existing=True)
  if f!='BaseColor':im.colorspace_settings.name='Non-Color'
  n=nt.nodes.new('ShaderNodeTexImage');n.image=im;n.location=(x,y);n.label=f+'  /  4096';n.width=240
  return n
 color=texture('BaseColor',-810,390);orm=texture('ORM',-810,70);n=texture('NormalGL',-810,-260)
 split=nt.nodes.new('ShaderNodeSeparateColor');split.location=(-470,33);nt.links.new(orm.outputs[0],split.inputs[0]);split.label='AO  •  Roughness  •  Metal'
 nt.links.new(split.outputs[1],bs.inputs['Roughness']);nt.links.new(split.outputs[2],bs.inputs['Metallic'])
 ao=nt.nodes.new('ShaderNodeMixRGB');ao.blend_type='MULTIPLY';ao.inputs[0].default_value=.35;ao.location=(-79,290);ao.label='Cavity lift / 35%'
 nt.links.new(split.outputs[0],ao.inputs[2]);nt.links.new(color.outputs[0],ao.inputs[1]);nt.links.new(ao.outputs[0],bs.inputs['Base Color'])
 normal=nt.nodes.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.98;normal.location=(-262,-275)
 nt.links.new(n.outputs[0],normal.inputs['Color']);nt.links.new(normal.outputs[0],bs.inputs['Normal'])
 finish=texture('Finish',-810,-610)
 split_finish=nt.nodes.new('ShaderNodeSeparateColor');split_finish.label='Coat / Coat roughness / Anisotropic'
 split_finish.location=(-477,-571)
 nt.links.new(finish.outputs[0],split_finish.inputs[0])
 nt.links.new(split_finish.outputs[0],bs.inputs['Coat Weight'])
 nt.links.new(split_finish.outputs[1],bs.inputs['Coat Roughness'])
 nt.links.new(split_finish.outputs[2],bs.inputs['Anisotropic'])
 nt.links.new(normal.outputs[0],bs.inputs['Coat Normal'])
 bs.inputs['Coat IOR'].default_value=1.52
 tangent=nt.nodes.new('ShaderNodeTangent');tangent.location=(-219,-751);tangent.direction_type='UV_MAP';tangent.uv_map='UV0_Atlas'
 nt.links.new(tangent.outputs[0],bs.inputs['Tangent'])
 m['Finish channels']='R coat amount / G coat roughness / B anisotropy (UV0)'
 bs.inputs['Specular IOR Level'].default_value=.44 if glass else (.46,.433,.267,.183)[i]
 emission=texture('Emissive',-810,-920)
 nt.links.new(emission.outputs[0],bs.inputs['Emission Color'])
 bs.inputs['Emission Strength'].default_value=4.7
 nt.nodes.active=color
 return m
if pbr:mats=[mapped(i,False) for i in range(3)]
# The graphic details share the B texture atlas but travel with their own sight.
components=[]
for o in pk:
 if not o['label'].startswith('15.1'):
  components.append(o);continue
 xx=o['p'][o['f']][:,:,0].mean(1)
 for key,label,bone,mask in [('16_FRONT','16.1  /  Front accents','WPN_FrontSight',xx<600.),('17_REAR','17.1  /  Rear accents','WPN_RearSight',xx>600.)]:
  ii,ff=np.unique(o['f'][mask].flatten(),return_inverse=True)
  comp=dict(o,part=key,label=label,bone=bone,atlas_id=1,p=o['p'][ii],f=ff.reshape((-1,3)))
  for key2 in ('uv','mat','ch','packed'):
   if key2 in o:comp[key2]=o[key2][mask]
  components.append(comp)
pk=components
body=[];original={}
for j,o in enumerate(pk):
 p=o['p'];g=o.get('atlas_id',groups[o['part']])
 X=np.column_stack((p[:,2]*S+.000688,(p[:,0]-mid)*S,(level-p[:,1])*S+.060775))
 M=np.array(T);v=X@M[:3,:3].T+M[:3,3]
 mesh=bpy.data.meshes.new(o['label']);f=o['f'][:,::-1].copy()
 anchor=T@r.data.bones['WPN_root'].matrix_local.inverted()@r.data.bones[o['bone']].matrix_local
 pivot=anchor.translation if o['bone']!='WPN_root' else Vector((np.min(v,axis=0)+np.max(v,axis=0))*.5)
 mesh.from_pydata((v-np.array(pivot)).tolist(),[],f.tolist());mesh.update()
 obj=bpy.data.objects.new(o['label'],mesh);collections[o['part']].objects.link(obj)
 obj.location=pivot;original[obj.name]=pivot.copy();body.append(obj)
 if pbr:
  mesh.materials.append(mats[g])
  uv=mesh.uv_layers.new(name='UV0_Atlas',do_init=False)
  coords=o['packed'][:,::-1,:].copy();coords[:,:,1]=1.-coords[:,:,1]
  uv.data.foreach_set('uv',np.ascontiguousarray(coords,'f').ravel())
 else:
  for k in keys:mesh.materials.append(protos[k])
  mesh.polygons.foreach_set('material_index',o['mat'].astype('i'))
 mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
 mesh.set_sharp_from_angle(angle=math.radians(31));mesh.update()
 # Keep broad satin lands optically flat; do not pull their large
 # triangulated polygons into the normals of the adjacent rolled lip.
 capsets={'21_STOCK':(21.03,18.56),'22_PAD':(21.92,),'24_STOCKCAP':(21.67,19.27),'02_TRIM':(24.,24.56)}
 if o['part'] in capsets:
  normals=np.empty((len(mesh.loops),3),dtype='f')
  mesh.corner_normals.foreach_get('vector',normals.ravel())
  vi=f.reshape(-1);dep=p[vi,2]
  across=np.array(direction(1,0,0).normalized())
  for depth in capsets[o['part']]:
   mask=(np.abs(abs(dep)-depth)<.00012)&(abs(normals@across)>.86)
   normals[mask]=np.sign(dep[mask,None])*across
  mesh.normals_split_custom_set(normals.tolist())
  mesh.update()
 group=obj.vertex_groups.new(name=o['bone']);group.add(list(range(len(v))),1.,'REPLACE')
 arm=obj.modifiers.new('191 • '+o['bone'],'ARMATURE');arm.object=r
 obj['SOURCE_SLOT']=o['part'];obj['GAME_BIND']=o['bone'];obj['TextureSet']=atlas[g]
 obj['source_family']='ue_qbz191'
bpy.context.view_layer.update()
with bpy.data.libraries.load(str(art/'Inputs/addons.blend'),link=False) as (lib,add):
 add.objects=[k for k in lib.objects if k.startswith('FIT • ') and not any(s in k.lower() for s in ('magazine','drum'))]
for ob in add.objects:
 if ob:variants.objects.link(ob)
fit=json.loads((wk/'mounts.json').read_text())
used={}
for ob in list(variants.objects)+list(refs.objects):
 key=ob.name.split(' • ')[-1]
 row=fit.get(key)
 if row is None:continue
 rm=Matrix(row['matrix'])
 if key.startswith('SM_QBZ191_') and ('brake' in key or 'suppressor' in key):
  rm.translation.y+=(922.+(161.-mid)*1.22-row['bounds'][3])/1502
 elif row['native']=='fore':
  rm.translation.z-=(342.4+(337.6-level)*1.22-row['bounds'][1])/1502
 elif row['native']=='optic':
  rm.translation.z-=(342.4+(263.92-level)*1.22-row['bounds'][4])/1502
 ob.matrix_world=T@rm;ob.data.materials.clear();ob.data.materials.append(protos['handle'] if key in ['QBZ_PistolGrip','QBZ_Stock'] else protos['frame'])
 ob['QBZ191_variant']=key;ob['reference_only']=True
 used[key]=[list(x) for x in rm]
anchors=coll('SNAP  /  native and presentation anchors')
for key,matrix in {'Game root':Matrix.Identity(4),'Magazine · empty':Matrix(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0']),'Crown · skin':Matrix.Translation(local(161,305.3,0)),'Upper':Matrix(used['holographic']),'Lower':Matrix(used['vertical']),'RearGrip':Matrix(used['QBZ_PistolGrip']),'Stock':Matrix(used['QBZ_Stock'])}.items():
 e=bpy.data.objects.new('Seat • '+key,None);anchors.objects.link(e);e.matrix_world=T@matrix;e.empty_display_size=.014;e.empty_display_type='ARROWS'
anchors.hide_render=anchors.hide_viewport=True
bpy.context.view_layer.update()
def choose(keys=(),omit=()):
 for ob in body:ob.hide_render=ob['SOURCE_SLOT'] in omit
 for c in [refs,variants]:
  c.hide_render=c.hide_viewport=not bool(keys)
  for ob in c.objects:ob.hide_render=ob.name.split(' • ')[-1] not in keys
def explode(do):
 for ob in body:
  k=ob['SOURCE_SLOT'][:2];v=original[ob.name]
  dx,dy,dz={'14':(-116,0,0),'13':(-75,-33 if 'Upper' in ob.name else (33 if 'Lower' in ob.name else 0),0),
   '11':(-30,-48,0),'12':(-22,75,0),'15':(0,-105,0),'16':(0,-147,0),'17':(0,-147,0),
   '18':(0,104,0),'20':(30,86,0),'21':(115,52,0),'22':(167,52,0),'23':(100,-44,0),'24':(59,0,0),
   '07':(40,-78,-17),'08':(5,72,0),'02':(48,9,0),'05':(0,103,0),'06':(-5,83,0),'09':(0,-59,0),'03':(-13,45,76),'04':(0,-25,-38)}.get(k,(0,0,0))
  ob.location=v+(direction(dz*S,dx*S,-dy*S) if do else Vector((0,0,0)))
def export_parts():
 index={}
 for k,collection in collections.items():
  sub=bpy.data.scenes.new('AG • '+k);cc=bpy.data.collections.new('AG • '+k);sub.collection.children.link(cc);records=[]
  for ob in collection.objects:
   copy=bpy.data.objects.new('AG • '+ob.name,ob.data.copy());cc.objects.link(copy)
   copy.data.transform(T.inverted()@ob.matrix_world)
   for prop in ('GAME_BIND','SOURCE_SLOT','TextureSet'):copy[prop]=ob[prop]
   copy.vertex_groups.new(name=ob['GAME_BIND']).add(list(range(len(copy.data.vertices))),1.,'REPLACE')
   records.append({'object':ob.name,'group':ob['GAME_BIND'],'atlas':ob['TextureSet'],'triangles':len(ob.data.polygons)})
  bpy.data.libraries.write(str(art/'Parts'/('AG_'+k+'.blend')),{sub},path_remap='RELATIVE_ALL',compress=True,fake_user=True)
  index[k]=records
  bpy.data.scenes.remove(sub)
 (art/'assembly.json').write_text(json.dumps({'base':'QBZ191_RearGripSections_Editable.blend','space':'WPN_root','source':'ue_qbz191','parts':index,'slot_matrices':used,'T': [list(row) for row in T]},indent=2,ensure_ascii=False),encoding='utf-8')
studio=coll('STUDIO  /  cameras and softboxes')
sc.render.engine='CYCLES'
try:
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
 for d in pref.devices:d.use=d.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
 print('render device',sc.cycles.device,flush=True)
except Exception as e:print(e)
sc.cycles.samples=16 if final else 8;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5;sc.cycles.transparent_max_bounces=10
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.render.film_transparent=False;sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.12
world=bpy.data.worlds.new('Gunmetal studio');sc.world=world;world.use_nodes=True
wn=world.node_tree;wn.nodes.clear()
env=wn.nodes.new('ShaderNodeBackground');env.inputs[0].default_value=(.446,.454,.468,1);env.inputs[1].default_value=.39
flat=wn.nodes.new('ShaderNodeBackground');flat.inputs[0].default_value=(.071,.071,.074,1)
lightpath=wn.nodes.new('ShaderNodeLightPath')
mixer=wn.nodes.new('ShaderNodeMixShader')
wn.links.new(lightpath.outputs['Is Camera Ray'],mixer.inputs[0]);wn.links.new(env.outputs[0],mixer.inputs[1]);wn.links.new(flat.outputs[0],mixer.inputs[2])
wn.links.new(mixer.outputs[0],wn.nodes.new('ShaderNodeOutputWorld').inputs[0])
def frame(s,t,d,ray,up):
 z=ray.normalized();x=up.cross(z).normalized();y=z.cross(x)
 return Matrix((x,y,z)).transposed().to_4x4()
def soft(key,p,energy,width,height,rgb):
 li=bpy.data.lights.new(key,'AREA');li.shape='RECTANGLE';li.energy=energy;li.size=width;li.size_y=height;li.color=rgb
 ob=bpy.data.objects.new(key,li);studio.objects.link(ob);ob.location=point(575,328,0)+direction(*p)
 ob.rotation_euler=frame(0,0,0,direction(*p),direction(0,0,1)).to_euler()
soft('K • long silk',(.34,-.16,.51),12.53,1.156,.336,(1,.965,.921))
soft('L • negative edge',(-.41,.06,.43),12.68,1.18,.313,(.973,.975,1))
soft('F • tip',(.15,-.68,.16),3.5,.58,.31,(.891,.915,1))
soft('R • tail',(-.1,.65,.28),2.9,.54,.13,(1.,.933,.875))
soft('Key screen',(.67,.24,.018),.753,.96,.39,(1,.972,.941))
soft('Key reverse',(-.67,-.23,.015),.761,.94,.4,(1,.976,.954))
soft('B • lift',(.13,.03,-.42),.131,.95,.14,(.875,.89,.93))
soft('G • return',(-.23,-.02,-.33),.077,.84,.11,(.95,.94,1))
lighting_before=set(studio.objects)
# Wide warm wall reflections for brushed metal. Neutral center, warm shoulder.
for sign,tag in ((1,'Sun'),(-1,'Moon')):
 soft(tag+' • broad wall',(.55*sign,0,.118),1.11,1.12,.166,(1.,.976,.925))
 soft(tag+' • gold return',(.38*sign,.005,-.281),.39,.36,.092,(.90,1.,.975))
soft('Top • overcast',(-.145,0,.61),1.62,1.03,.22,(1,.978,.944))
comparison_lights=set(studio.objects)-lighting_before
def camera(k,s,t,d,axis,up,span,h,description):
 data=bpy.data.cameras.new(k);data.type='ORTHO';data.ortho_scale=span*S;data.lens=62;data.clip_start=.002;data.clip_end=20
 ob=bpy.data.objects.new(k, data);studio.objects.link(ob)
 ray=direction(*axis).normalized();ob.location=point(s,t,d)+ray*1.45
 ob.rotation_euler=frame(0,0,0,ray,direction(*up)).to_euler()
 ob['aspect']=h;ob['note']=description;return ob
U=(0,0,1)
shots={
'Focus':camera('16 • Hero close',253,306,0,(1,-.442,.356),U,198,.516,'Original redline angle'),
'Under':camera('17 • Lower arc',253,306,0,(-1,-.34,-.33),U,198,.528,'Lower arc'),

'Blade':camera('13 • Prow L',259,303,0,(1,0,0),U,245,.465,'Prow left'),
'Obverse':camera('14 • Prow R',259,303,0,(-1,0,0),U,245,.465,'Prow right'),
'Crest':camera('15 • Prow above',259,305,0,(0,0,1),(-1,0,0),245,.453,'Prow overhead'),

'Left':camera('01 • Port',576,352,0,(1,0,0),U,1116,.31,'Reference side'),
'Right':camera('02 • Reverse',576,352,0,(-1,0,0),U,1116,.31,'Reverse'),
'Top':camera('03 • Deck',576,305,0,(0,0,1),(-1,0,0),1116,.144,'Overhead'),
'Hero':camera('04 • Three quarter',574,350,0,(1,-.442,.356),U,1090,.43,'Three quarter'),
'Front':camera('05 • Segments',382,298,0,(1,-.32,.274),U,461,.422,'Armour'),
'Palm':camera('06 • Palm',840,381,0,(1,.23,.153),U,331,.801,'Graphite grip'),
'Yoke':camera('07 • Frame',908,333,0,(-1,.314,.246),U,450,.607,'Tail'),
'Split':camera('08 • Exploded',596,347,0,(1,-.126,.392),U,1360,.444,'Breakdown'),
'Mix':camera('09 • Factory mix',556,349,0,(1,-.143,.21),U,1360,.393,'Assembly options'),
'Alternative':camera('10 • Accessory mix',558,348,0,(-1,.18,.146),U,1430,.398,'Second fit'),
'Detail':camera('11 • Receiver',708,318,0,(-1,-.157,.2),U,372,.55,'Receiver'),
'Node':camera('12 • Nose',218,302,0,(1,-.601,.368),U,303,.542,'Prow'),
}
def resolution(k):
 full=k in ('Left','Right','Top','Hero','Split','Mix','Alternative')
 width=(3480 if full else 2160) if final else (1720 if full else 1280)
 sc.render.resolution_x=width;sc.render.resolution_y=round(width*shots[k]['aspect'])
sc.camera=shots['Hero'];resolution('Hero')
def add_lens():
 graph=bpy.data.node_groups.new("Amber / lens glow","CompositorNodeTree")
 graph.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
 render=graph.nodes.new("CompositorNodeRLayers");render.location=(-410,0)
 halo=graph.nodes.new("CompositorNodeGlare");halo.location=(-90,0)
 for k,v in [('Type','Fog Glow'),('Quality','High')]:
  if halo.inputs.get(k):
   try:halo.inputs[k].default_value=v
   except Exception as e:print('glare choice',e)
 if hasattr(halo,'glare_type'):halo.glare_type='FOG_GLOW'
 out=graph.nodes.new('NodeGroupOutput');out.location=(280,0)
 print('GLARE',[(x.name,str(x.default_value)) for x in halo.inputs if hasattr(x,'default_value')],flush=True)
 for k,value in [('Threshold',1.64),('Strength',.64),('Size',.21),('Smoothness',.21)]:
  i=halo.inputs.get(k)
  if i:i.default_value=value
 graph.links.new(render.outputs['Image'],halo.inputs['Image']);graph.links.new(halo.outputs['Image'],out.inputs[0])
 sc.compositing_node_group=graph
if 'noglow' not in args:add_lens()
bpy.context.view_layer.update()
studio.hide_viewport=False
for c in [refs,variants,anchors,rigcol]:
 sc.collection.children.unlink(c);sc.collection.children.link(c)
r.hide_set(True)
for ob in body:ob.select_set(False)
bpy.context.view_layer.objects.active=body[0]
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type!='VIEW_3D':continue
  v=area.spaces.active
  v.overlay.show_overlays=False;v.show_gizmo=False;v.show_region_toolbar=False
  v.lens=50;v.clip_start=.001
  cam=sc.camera
  v.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
  v.region_3d.view_perspective='ORTHO';v.region_3d.view_distance=.66
  v.region_3d.view_location=cam.location-cam.rotation_euler.to_quaternion()@Vector((0,0,1.45))
  v.shading.type='RENDERED';v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
  v.shading.use_scene_lights=True;v.shading.use_scene_world=True
sc['REVISION']='R3.1 • filleted shoulder / split prow'
sc['SOURCE']='ue_qbz191 / native 191 rest • exterior only, magazine not included'
sc['GUIDE']='01 / 02 / 03 = port / reverse / deck. The two FIT collections are off by default and are not deliverable geometry.'
sc['ATLAS']='Three unique 4096 x 4096 UV sets / metal-roughness / emission'
if final and 'nosave' not in args:
 choose();explode(False);bpy.context.view_layer.update()
 export_parts()
 bpy.ops.file.pack_all()
 bpy.ops.wm.save_as_mainfile(filepath=str(art/'Blend/QBZ191_Argent_R3_1.blend'),relative_remap=True,compress=True)
 print('MASTER SAVED',flush=True)
for k in args:
 if k not in shots:continue
 explode(k=='Split')
 if k=='Mix':
  choose(['QBZ_PistolGrip','QBZ_Stock','QBZ_Part12','SM_QBZ191_brake','vertical','holographic'],['14_TIP','20_GRIP','21_STOCK','22_PAD','23_BEAM','16_FRONT','17_REAR','18_TRAY'])
 elif k=='Alternative':
  choose(['SM_416_RearGrip','SM_416_Stock','SM_QBZ191_suppressor','prism_scope_2x','prism'],['14_TIP','20_GRIP','21_STOCK','22_PAD','23_BEAM','16_FRONT','17_REAR','18_TRAY'])
 else:choose()
 sc.camera=shots[k];resolution(k);sc.render.filepath=str(dest/(k+'.png'))
 sc.cycles.samples=(24 if k!='Hero' else 36) if final else 7
 bpy.context.view_layer.update()
 bpy.ops.render.render(write_still=True)
 print('RENDER',k,flush=True)
