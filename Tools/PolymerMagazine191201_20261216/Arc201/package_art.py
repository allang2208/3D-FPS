"""Package four virtual display variants in their authored animation frames and make the shared UI art."""
from pathlib import Path
import sys,bpy,numpy as np,json,math
from mathutils import Vector
t=Path(__file__).resolve().parents[1];root=t.parents[1];w=root/'Work'/t.name/'Arc201_20261217'
dst=Path('F:/FPSGAMEData/ArtProduction')/t.name/'Arc201_20261217'
src=dst.parents[1]/'QBZ191Obsidian_20261215/V5_1/Parts/OBS_04_MAG.blend'
for d in ('Exports','Blend'):(dst/d).mkdir(parents=True,exist_ok=True)
(w/'Raw').mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
outputs={}
for spec in sorted(w.glob('SM_Polymer_*.npz')):
 name=spec.stem
 bpy.ops.wm.read_factory_settings(use_empty=True)
 sc=bpy.context.scene
 with bpy.data.libraries.load(str(src),link=False) as (a,b):
  b.materials=[n for n in a.materials if n.startswith('M_OBS_C')]
 mats=sorted([m for m in b.materials if m],key=lambda m:int('smoked window' in m.name))
 shell,glass=mats[:2]
 gold=shell.copy()
 shell.name='M_PolymerShell';glass.name='M_PolymerWindow';gold.name='M_PolymerCounter'
 data=np.load(spec);count=int(data['capacity'])
 mesh=bpy.data.meshes.new(name)
 mesh.from_pydata(data['p'].tolist(),[],data['f'].tolist())
 mesh.update()
 for m in (shell,glass,gold):mesh.materials.append(m)
 mesh.polygons.foreach_set('material_index',data['m'])
 mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
 mesh.set_sharp_from_angle(angle=math.radians(32))
 uv=mesh.uv_layers.new(name='UV0_Atlas',do_init=False)
 uv.data.foreach_set('uv',np.ascontiguousarray(data['uv'],'f').reshape(-1))
 levels=mesh.uv_layers.new(name='UV1_Count',do_init=False)
 values=np.repeat(data['level'],3)
 marker=np.column_stack([np.maximum(0,values-.5/64),np.zeros_like(values)])
 levels.data.foreach_set('uv',np.ascontiguousarray(marker,'f').reshape(-1))
 mesh.uv_layers.active_index=0; mesh.uv_layers[0].active_render=True
 # Derive the shading basis from the final geometry and the continuous UV0 only.
 mesh.update()
 mesh.calc_tangents(uvmap='UV0_Atlas')
 tangent=np.empty(3*len(mesh.loops),dtype='f');normal=np.empty_like(tangent)
 mesh.loops.foreach_get('tangent',tangent);mesh.loops.foreach_get('normal',normal)
 basis=tangent.reshape(-1,3);perp=normal.reshape(-1,3)
 ortho=np.abs((basis*perp).sum(axis=1))
 tstats={'max_dot_abs':float(ortho.max()),'short_tangents':int((np.linalg.norm(basis,axis=1)<.99).sum()),'short_normals':int((np.linalg.norm(perp,axis=1)<.99).sum())}
 print('BASIS',name,tstats,flush=True)
 if not np.isfinite(basis).all() or not np.isfinite(perp).all():raise RuntimeError('Invalid shading basis')
 mesh.free_tangents()
 graph=gold.node_tree
 a=graph.nodes.new('ShaderNodeUVMap');a.uv_map='UV1_Count';a.location=(-810,-1050)
 r=graph.nodes.new('ShaderNodeSeparateXYZ');r.location=(-560,-1060);graph.links.new(a.outputs[0],r.inputs[0])
 multiplier=graph.nodes.new('ShaderNodeMath');multiplier.operation='MULTIPLY';multiplier.location=(-320,-1050)
 multiplier.inputs[1].default_value=64;graph.links.new(r.outputs[0],multiplier.inputs[0])
 gate=graph.nodes.new('ShaderNodeMath');gate.operation='LESS_THAN';gate.label='Remaining (0–'+str(count)+')';gate.name='Remaining';gate.location=(0,-950)
 gate.inputs[1].default_value=float(count);graph.links.new(multiplier.outputs[0],gate.inputs[0])
 graph.links.new(gate.outputs[0],graph.nodes.get('Principled BSDF').inputs['Alpha'])
 obj=bpy.data.objects.new(name,mesh);sc.collection.objects.link(obj)
 obj['visible_rows']=len(data['thresholds']);obj['capacity']=count;obj['art_source']='Obsidian V5.1 / A40';obj['slot']='magazine'
 obj['binding']='WPN_SOCKET_Magazine'
 obj.select_set(True);bpy.context.view_layer.objects.active=obj
 bpy.context.view_layer.update()
 bpy.ops.export_scene.fbx(filepath=str(dst/'Exports'/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
 bpy.ops.file.pack_all()
 bpy.ops.wm.save_as_mainfile(filepath=str(dst/'Blend'/(name+'.blend')),relative_remap=True,compress=True)
 outputs[name]=dict(blender_basis=tstats,capacity=count,thresholds=data['thresholds'].tolist(),triangles=len(mesh.polygons),surfaces=[m.name for m in mesh.materials],slot=obj['binding'])
 print('SAVED',name,count,len(mesh.polygons),flush=True)
 if '191' not in name or '--icons' not in sys.argv:continue
 sys.path.insert(0,str(Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'))
 from apply_modification_icon_grayscale import apply_grayscale,neutral_output
 apply_grayscale([obj]);neutral_output(sc)
 view=Vector((1.,-.133,.07)).normalized()
 pts=[Vector(pt) for pt in obj.bound_box];focus=sum(pts,Vector())/8
 cam=bpy.data.objects.new('Card',bpy.data.cameras.new('Card'))
 sc.collection.objects.link(cam);sc.camera=cam
 cam.location=focus+view;cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO'
 cam.data.ortho_scale=max(obj.dimensions)*1.22
 def panel(key,p,widen,energy):
  l=bpy.data.lights.new(key,'AREA');l.shape='DISK';l.size=widen;l.energy=energy
  light=bpy.data.objects.new(key,l);sc.collection.objects.link(light)
  light.location=focus+Vector(p);light.rotation_euler=(focus-light.location).to_track_quat('-Z','Y').to_euler()
 panel('Soft',(.28,-.22,.24),.26,3.2);panel('Edge',(-.16,.09,.20),.16,2.4);panel('Fill',(.12,.25,-.13),.21,1.17)
 sc.world=bpy.data.worlds.new('Icon studio');sc.world.color=(.19,.19,.19)
 sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
 for d in pref.devices:d.use=d.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
 sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.file_format='PNG'
 sc.render.resolution_x=1254;sc.render.resolution_y=1254;sc.render.resolution_percentage=100
 key='magazine_'+('polymer_extended_magazine' if name.endswith('Long') else 'qbz191_obsidian_magazine')
 sc.render.filepath=str(w/'Raw'/(key+'.png'));bpy.ops.render.render(write_still=True)
(dst/'authoring.json').write_text(json.dumps(outputs,indent=2,ensure_ascii=False),encoding='utf-8')
