import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V5'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V5'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V5'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

import pickle,os
args=sys.argv[sys.argv.index('--')+1:]
final='final' in args
checking='check' in args
pbr=final or checking
texdir=art/'PBR' if final else wk/'PBR'
dest=review if final else wk
dest.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
with bpy.data.libraries.load(str(wk/'native.blend'),link=False) as (a,b):
 b.objects=list(a.objects)
def coll(n):
 c=bpy.data.collections.new(n); sc.collection.children.link(c);return c
rigcol=coll('RIG  /  native game bind')
refs=coll('REF  /  factory · comparison only')
variants=coll('REF  /  original accessory options')
for ob in b.objects:
 if ob.type=='ARMATURE':r=ob;rigcol.objects.link(ob);continue
 if ob.name.startswith('FIT • SM_'):variants.objects.link(ob)
 else: refs.objects.link(ob)
refs.hide_render=variants.hide_render=True
refs.hide_viewport=variants.hide_viewport=True
r.hide_render=True;r.hide_set(True)
r.data.pose_position='REST'
bpy.context.view_layer.update()
T=Matrix(json.loads((wk/'base_pose.json').read_text())['T'])
def point(s,t,d):
 return T@Vector((d/1502+.000688,(s-922)/1502,(342.4-t)/1502+.060775))
def direction(a,b,c):
 return T.to_3x3()@Vector((a,b,c))
with open(wk/('uv.pkl' if pbr else 'model.pkl'),'rb') as file:pk,ch,labels,palette,groups=pickle.load(file)
keys=list(palette)
collections={k:coll(k) for k in groups}
atlas=['A • Body and crown rail','B • Carbon and helix','C • Magazine and palm','D • Stock and cheek']
def linear(x):
 u=x/255.
 return u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4
def material(name):
 m=bpy.data.materials.new(name);m.use_nodes=True
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');bs.location=(480,0);nt.nodes.get('Material Output').location=(880,0)
 return m,nt,bs
def smoke(m,nt,bs):
 out=nt.nodes.get('Material Output')
 tran=nt.nodes.new('ShaderNodeBsdfTransparent');tran.location=(480,250);tran.inputs[0].default_value=(.912,.91,.879,1)
 mix=nt.nodes.new('ShaderNodeMixShader');mix.location=(750,145);out.location=(1010,120)
 mix.inputs[0].default_value=.235
 nt.links.new(tran.outputs[0],mix.inputs[1]);nt.links.new(bs.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs['Surface'])
 if hasattr(m,'surface_render_method'):m.surface_render_method='DITHERED'
 bs.inputs['IOR'].default_value=1.49
 bs.inputs['Coat Weight'].default_value=.069
 bs.inputs['Specular IOR Level'].default_value=.18
def plain(key):
 rgb,rough,metal,s=palette[key];m,nt,bs=material(key)
 bs.inputs['Base Color'].default_value=(*map(linear,rgb),1);m.diffuse_color=bs.inputs['Base Color'].default_value
 bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 if key=='transparent':smoke(m,nt,bs)
 return m
protos={k:plain(k) for k in keys}
def mapped(i,glass):
 m,nt,bs=material('M_OBS_'+('C • smoked window' if glass else atlas[i]))
 m.diffuse_color=(.08,.08,.08,1)
 def texture(f,x,y):
  path=texdir/('T_OBS_'+chr(65+i)+'_'+f+'.png')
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
 if glass:
  smoke(m,nt,bs)
  opa=texture('Opacity',-810,-945)
  mix=next(nd for nd in nt.nodes if nd.type=='MIX_SHADER')
  nt.links.new(opa.outputs[0],mix.inputs[0])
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
 nt.nodes.active=color
 return m
if pbr: mats=[mapped(i,False) for i in range(4)]+[mapped(2,True)]
body=[]
for j,o in enumerate(pk):
 p=o['p']
 X=np.column_stack((p[:,2]/1502+.000688,(p[:,0]-922)/1502,(342.4-p[:,1])/1502+.060775))
 M=np.array(T);v=X@M[:3,:3].T+M[:3,3]
 mesh=bpy.data.meshes.new(o['label'])
 f=o['f'][:,::-1].copy()
 mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update()
 obj=bpy.data.objects.new(o['label'],mesh);collections[o['part']].objects.link(obj);body.append(obj)
 if pbr:
  mesh.materials.append(mats[groups[o['part']]])
  if o['part']=='04_MAG':
   mesh.materials.append(mats[4]);mesh.polygons.foreach_set('material_index',(o['mat']==keys.index('transparent')).astype('i'))
  uv=mesh.uv_layers.new(name='UV0_Atlas',do_init=False)
  coords=o['packed'][:,::-1,:].copy()
  coords[:,:,1]=1-coords[:,:,1]
  uv.data.foreach_set('uv',np.ascontiguousarray(coords,'f').ravel())
 else:
  for k in keys:mesh.materials.append(protos[k])
  mesh.polygons.foreach_set('material_index',o['mat'].astype('i'))
 mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
 mesh.set_sharp_from_angle(angle=math.radians(32))
 mesh.update()
 group=obj.vertex_groups.new(name=o['bone']);group.add(list(range(len(v))),1.,'REPLACE')
 arm=obj.modifiers.new('Native • '+o['bone'],'ARMATURE');arm.object=r
 obj['SOURCE_SLOT']=o['part'];obj['GAME_BIND']=o['bone'];obj['TextureSet']=atlas[groups[o['part']]]
 obj['source_family']='ue_qbz191'
# Reference components are non-rendering until the optional comparison passes.
with bpy.data.libraries.load(str(wk/'addons.blend'),link=False) as (db,px):px.objects=list(db.objects)
for ob in px.objects:variants.objects.link(ob)
fit=json.loads((wk/'mounts.json').read_text())
for ob in list(variants.objects)+list(refs.objects):
 key=ob.name.split(' • ')[-1]
 row=fit.get(key)
 if row is None:continue
 rm=Matrix(row['matrix'])
 if key.startswith('SM_QBZ191_') and key.rsplit('_',1)[-1] in ('brake','suppressor'):
  rm.translation.y+=(119.65-row['bounds'][3])/1502
 elif row['native']=='fore':
  rm.translation.z-=(381.02-row['bounds'][1])/1502
 elif row['native']=='optic':
  rm.translation.z-=.00022
 ob.matrix_world=T@rm
 ob.data.materials.clear()
 ob.data.materials.append(protos['handle'] if key in ['QBZ_PistolGrip','QBZ_Magazine','QBZ_Stock','SM_QBZ191_drum'] else protos['frame'])
 ob['QBZ191_variant']=key;ob['reference_only']=True
 row['fitted']=[list(x) for x in rm]
# A cosmetic, closed transition on the two wider *preview* skins only.
# Reuse the finish and UV of the same decorative band of the reference set.
# The core 8 assets and factory sources stay untouched.
def wide_trim():
 elm=next(v for v in pk if v['label'].startswith('12 '))
 tri=elm['f']
 xyz=elm['p']
 adj={}
 for f in tri.tolist():
  for ii in f:adj.setdefault(ii,set()).update(f)
 j=int(np.where(abs(xyz[:,0]-115.)<.01)[0][0])
 group={j};todo=[j]
 while todo:
  for ii in adj[todo.pop()]:
   if ii not in group:todo.append(ii);group.add(ii)
 use=np.isin(tri[:,0],list(group))
 ids,ft=np.unique(tri[use].reshape(-1),return_inverse=True)
 y=xyz[ids].copy()
 y[:,0]=118.2+(y[:,0]-115)*.55
 y[:,1]=342.4+(y[:,1]-342.4)*1.58
 y[:,2]*=1.58
 mesh=bpy.data.meshes.new('Alternate • cosmetic transition')
 mesh.from_pydata([point(*v) for v in y],[],ft.reshape(-1,3)[:,::-1].tolist())
 mesh.update()
 mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
 mesh.set_sharp_from_angle(angle=math.radians(32))
 if pbr:
  mesh.materials.append(mats[1])
  uv=mesh.uv_layers.new(name='UV0_Atlas',do_init=False)
  tx=elm['packed'][use,::-1,:].copy();tx[:,:,1]=1.-tx[:,:,1]
  uv.data.foreach_set('uv',np.ascontiguousarray(tx,'f').ravel())
 else:mesh.materials.append(protos['tube'])
 ob=bpy.data.objects.new('FIT • WideTrim',mesh)
 variants.objects.link(ob)
 ob['reference_only']=True;ob['QBZ191_variant']='WideTrim'
 ob['show_with']='SM_QBZ191_titanium_brake / SM_QBZ191_suppressor'
 for key in ('SM_QBZ191_titanium_brake','SM_QBZ191_suppressor'):
  fit[key]['visual_trim']='FIT • WideTrim'
 return ob
trim=wide_trim()

magpose=Matrix(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0'])
anchors=coll('SNAP  /  game sockets')
anchors.hide_render=True
for namekey,socket in {
 'Base':Matrix.Identity(4),'Original magazine seat':magpose,
 'Extended end socket':Matrix.Translation((.000688,(119.65-922)/1502,.060775)),
 'Cheek overlay':Matrix.Translation((.000688,(1159-922)/1502,.073)),
 'Grip':Matrix.Translation((.000688,.004,.022)),
 'Stock':Matrix.Translation((.000688,.0557,.0615)),
 'Lower cosmetic pad':Matrix(fit['vertical']['fitted']),
 'Optic':Matrix(fit['holographic']['fitted'])}.items():
 e=bpy.data.objects.new('Anchor • '+namekey,None);anchors.objects.link(e);e.matrix_world=T@socket
 e.empty_display_size=.012;e.empty_display_type='ARROWS'
anchors.hide_viewport=True
def choose(replacements=(),omit=()):
 if 'SM_QBZ191_titanium_brake' in replacements or 'SM_QBZ191_suppressor' in replacements:replacements=list(replacements)+['WideTrim']
 for ob in body:ob.hide_render=ob['SOURCE_SLOT'] in omit
 for c in [refs,variants]:
  c.hide_render=False;c.hide_viewport=False
  for ob in c.objects:ob.hide_render=ob.name.split(' • ')[-1] not in replacements
def exploded(enable):
 for ob in body:
  if enable:
   dx,dt={'01_BODY':(0,0),'02_SHROUD':(-52,0),'03_CROWN':(-118,0),'04_MAG':(-88,78),'05_GRIP':(56,82),'06_STOCK':(99,0),'07_CHEEK':(99,-84),'08_SIGHTS':(0,-102)}[ob['SOURCE_SLOT']]
   ob.location=direction(0,dx/1502,-dt/1502)
  else:ob.location=(0,0,0)
def export_assets():
 out=art/'Parts';out.mkdir(exist_ok=True,parents=True)
 bind={k:T for k in groups};bind['04_MAG']=T@magpose
 records={}
 for k,group in collections.items():
  sub=bpy.data.scenes.new('OBSIDIAN • '+k)
  ccopy=bpy.data.collections.new('Kit / '+k);sub.collection.children.link(ccopy)
  n=0
  for ob in group.objects:
   item=bpy.data.objects.new('OBS • '+ob.name,ob.data.copy())
   ccopy.objects.link(item);item.data.transform(bind[k].inverted()@ob.matrix_world)
   item['Atlas']=ob['TextureSet'];item['GameBind']=ob['GAME_BIND']
   for vg in ob.vertex_groups:item.vertex_groups.new(name=vg.name)
   n+=len(item.data.polygons)
  asset=out/('OBS_'+k+'.blend')
  bpy.data.libraries.write(str(asset),{sub},path_remap='RELATIVE_ALL',fake_user=True,compress=True)
  records[k]=dict(file=asset.name,triangles=n,bind='WPN_SOCKET_Magazine' if k=='04_MAG' else 'WPN_root',atlas=groups[k])
  bpy.data.scenes.remove(sub)
 (art/'assembly.json').write_text(json.dumps(dict(source=str(base.relative_to(root)),rig=r.name,parts=records,variants=fit,root_transform=[list(row) for row in T]),ensure_ascii=False,indent=2),encoding='utf-8')

# The game transform remains on the rig. All shader cards are studio lighting only.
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
sc.view_settings.exposure=0.0
world=bpy.data.worlds.new('Gunmetal studio');sc.world=world;world.use_nodes=True
wn=world.node_tree;wn.nodes.clear()
env=wn.nodes.new('ShaderNodeBackground');env.inputs[0].default_value=(.446,.454,.468,1);env.inputs[1].default_value=.39
flat=wn.nodes.new('ShaderNodeBackground');flat.inputs[0].default_value=(.026,.027,.03,1)
lightpath=wn.nodes.new('ShaderNodeLightPath')
mixer=wn.nodes.new('ShaderNodeMixShader')
wn.links.new(lightpath.outputs['Is Camera Ray'],mixer.inputs[0]);wn.links.new(env.outputs[0],mixer.inputs[1]);wn.links.new(flat.outputs[0],mixer.inputs[2])
wn.links.new(mixer.outputs[0],wn.nodes.new('ShaderNodeOutputWorld').inputs[0])
def frame(s,t,d,ray,up):
 z=ray.normalized();x=up.cross(z).normalized();y=z.cross(x)
 return Matrix((x,y,z)).transposed().to_4x4()
def soft(key,p,energy,width,height,rgb):
 li=bpy.data.lights.new(key,'AREA');li.shape='RECTANGLE';li.energy=energy;li.size=width;li.size_y=height;li.color=rgb
 ob=bpy.data.objects.new(key,li);studio.objects.link(ob);ob.location=point(665,357,0)+direction(*p)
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
def camera(k,s,t,d,axis,up,span,h=9/16):
 data=bpy.data.cameras.new(k);data.type='ORTHO';data.ortho_scale=span/1502;data.lens=74;data.clip_start=.01;data.clip_end=60
 ob=bpy.data.objects.new(k,data);studio.objects.link(ob)
 ray=direction(*axis).normalized();ob.location=point(s,t,d)+ray*1.4
 ob.rotation_euler=frame(0,0,0,ray,direction(*up)).to_euler()
 ob['aspect']=h
 return ob
shots={
'Left': camera('01   /   L',672,378,0,(1,0,0),(0,0,1),1344),
'Right':camera('02   /   R',675,378,0,(-1,0,0),(0,0,1),1344),
'Top':camera('03   /   Deck',672,334,0,(.268,0,1),(-1,0,0),1344),
'Hero':camera('04   /   Hero',660,388,0,(1,-.42,.39),(0,0,1),1295,.49),
'Body':camera('05   /   Upper',825,356,0,(1,-.19,.28),(0,0,1),487,.585),
'Carbon':camera('06   /   Split weave',493,342,0,(1,-.37,.32),(0,0,1),438,.51),
'Stock':camera('07   /   Furniture',1136,392,0,(1,.26,.21),(0,0,1),384,.642),
'Mag':camera('08   /   Amber',793,506,0,(1,-.29,.15),(0,0,1),542,.675),
'End':camera('09   /   End trim',196,335,0,(1,-.46,.23),(0,0,1),337,.48)
}
shots.update({
 'RearFinish':camera('20   /   Resin and brushed metal',1149,347,0,(-1,0,0),(0,0,1),328,.424),
 'Inlay':camera('21   /   Satin highlight',816,344,0,(-1,0,0),(0,0,1),387,.408),
 'PolishHero':camera('22   /   Lacquer',829,355,0,(-1,.28,.233),(0,0,1),706,.444),
 'Resin':camera('23   /   Lacquer detail',1151,347,0,(-1,.137,.23),(0,0,1),342,.437),
 'StudyFront':camera('15   /   Front study',501,327.4,0,(-1,0,0),(0,0,1),374,.424),
 'StudyPalm':camera('16   /   Palm study',963,476,0,(-1,0,0),(0,0,1),213,1.12),
 'StudySmoke':camera('17   /   Smoke study',693,519,0,(-1,0,0),(0,0,1),310,1.288),
 'StudySide':camera('18   /   Side study',828,512,0,(-1,.23,.143),(0,0,1),501,.665),
 'StudyWeave':camera('19   /   Weave study',506,328,0,(-1,.25,.202),(0,0,1),391,.467),
 'FactoryMix':camera('10   /   Factory comparisons',672,380,0,(1,-.08,.13),(0,0,1),1380,.47),
 'Alternate':camera('11   /   Alternate tests',590,381,0,(1,-.12,.125),(0,0,1),1620,.44),
 'Split':camera('12   /   Modules',672,431,0,(1,-.06,.23),(0,0,1),1582,.46),
 'AltGrip':camera('13   /   Alternate grip family',694,383,0,(1,-.19,.18),(0,0,1),1532,.43),
})
sc.camera=shots['Left']
def resolution(k):
 W=(3200 if k in ['Left','Right','Top','Hero','Split','Alternate','FactoryMix','AltGrip'] else (1512 if k in ["StudyPalm","StudySmoke"] else 2200)) if final else (1840 if k in ['Left','Right','Top','Hero'] else 1312)
 sc.render.resolution_x=W;sc.render.resolution_y=round(W*shots[k]['aspect'])
resolution('Left')
bpy.context.view_layer.update()
studio.hide_viewport=True
for ob in body: ob.select_set(False)
bpy.context.view_layer.objects.active=body[0]
def align_view(sc,screen):
 for c in bpy.data.collections:
  if c.name.startswith('STUDIO'):c.hide_viewport=False
 sc.cycles.preview_samples=20
 sc.cycles.use_preview_denoising=True
 sc.cycles.preview_denoising_start_sample=4
 cam=bpy.data.objects['02   /   R']
 sc.camera=cam
 for area in screen.areas:
  if area.type!='VIEW_3D':continue
  v=area.spaces.active
  v.overlay.show_overlays=False;v.show_gizmo=False
  v.show_region_toolbar=False
  v.lens=50;v.clip_start=.001
  v.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
  v.region_3d.view_perspective='ORTHO';v.region_3d.view_distance=.64
  v.region_3d.view_location=cam.location-cam.rotation_euler.to_quaternion()@Vector((0,0,1.4))
  v.shading.type='RENDERED';v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
  v.shading.use_scene_lights=True;v.shading.use_scene_world=True
align_view(sc,bpy.context.screen)
if 'check' in args:sc.render.resolution_percentage=88
if 'mixcheck' in args:
 bpy.ops.wm.save_as_mainfile(filepath=str(wk/'MixCheck.blend'),relative_remap=False,compress=True)
if final:
 bpy.ops.file.pack_all()
 sc['ProjectSource']='QBZ191_RearGripSections_Editable / WPN_root'
 sc['Set']='OBSIDIAN · smoke, titanium and forged carbon'
 path=art/'Blend'/'QBZ191_Obsidian_V5.blend'
 path.parent.mkdir(exist_ok=True,parents=True)
 bpy.ops.wm.save_as_mainfile(filepath=str(path),relative_remap=True,compress=True)
 print('SAVED',path,flush=True)
 if 'onlyfit' not in args:export_assets()
 else:
  jj=json.loads((art/'assembly.json').read_text(encoding='utf-8'));jj['variants']=fit
  (art/'assembly.json').write_text(json.dumps(jj,ensure_ascii=False,indent=2),encoding='utf-8')
for k in args:
 if k not in shots:continue
 if final:sc.cycles.samples=10 if k in ['FactoryMix','Alternate','AltGrip','Split'] else (24 if k.startswith('Study') else 16)
 exploded(k=='Split')
 if k=='FactoryMix':choose(['QBZ_Magazine','QBZ_Stock','QBZ_Part12','QBZ_PistolGrip','SM_QBZ191_titanium_brake','prism_scope_2x','vertical'],['03_CROWN','04_MAG','05_GRIP','06_STOCK','07_CHEEK'])
 elif k=='Alternate':choose(['SM_QBZ191_drum','SM_QBZ191_suppressor','SM_QBZ191_qr_performance','SM_416_RearGrip','holographic','prism'],['03_CROWN','04_MAG','05_GRIP','06_STOCK','07_CHEEK'])
 elif k=='AltGrip':choose(['SM_QBZ191_brake','SM_416_Stock','panoramic_red_dot','canted'],['03_CROWN','06_STOCK','07_CHEEK'])
 else:choose()
 bpy.data.lights['B • lift'].energy=.058 if k=='Top' else .131
 bpy.data.lights['G • return'].energy=.08 if k=='Top' else .077
 for panel in comparison_lights: panel.hide_render=k not in {'Left','Right','Top','StudyFront','StudySmoke','StudyPalm','StudyWeave','RearFinish','Inlay','PolishHero','Resin'}
 sc.camera=shots[k];resolution(k);sc.render.filepath=str(dest/(k+'.png'))
 bpy.ops.render.render(write_still=True)
 print('RENDER',k,flush=True)
