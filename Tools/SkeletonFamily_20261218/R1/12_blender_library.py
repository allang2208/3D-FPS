"""A native-pose gallery. Each profile remains in the UE host's exported mesh space."""
from pathlib import Path
import bpy,sys,json
from mathutils import Matrix,Vector
t=Path(__file__).resolve().parent;root=t.parents[2];w=root/'Work'/t.parent.name/t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
bpy.ops.wm.open_mainfile(filepath=str(prod/'SK_Frame_R3.blend'),load_ui=False)
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
rows=json.loads((prod/'profiles.json').read_text())
frames=json.loads((w/'frames.json').read_text())
keep=set(bpy.data.images)
orig_mats=set(bpy.data.materials)
group=bpy.data.collections.new("Fitted • native coordinates")
sc.collection.children.link(group)
group.hide_render=True;group.hide_viewport=True
for name,row in rows.items():
 sub=bpy.data.collections.new(name+' • '+row['frame'])
 group.children.link(sub)
 sub.hide_render=True;sub.hide_viewport=True
 before=set(bpy.data.objects)
 bpy.ops.import_scene.fbx(filepath=str(prod/row['file']),use_anim=False,use_custom_normals=True)
 for o in set(bpy.data.objects)-before:
  if o.type!='MESH':continue
  o.name=name+' • '+o.name
  for i,m in enumerate(o.data.materials):
   n=m.name.split('.')[0]
   if n=='M_SKF_NeckSteel':n='M_SKF_Steel'
   if n=='M_SKF_NeckPolymer':n='M_SKF_Polymer'
   if n in bpy.data.materials:o.data.materials[i]=bpy.data.materials[n]
  for parent in list(o.users_collection):parent.objects.unlink(o)
  sub.objects.link(o);o['native profile']=name;o['package']=row['mesh']
  o['display host']=row['frame']
  if o.data.uv_layers:o.data.uv_layers[0].name='UV0_Surface'
  # Native trim has its own plain WS1 finish, not a panel texture.
  if 'Neck_' in o.name or 'ContinuousCollar' in o.name:
   mid='Studio • native neck' if 'Super90' in o.name and 'Neck_3' in o.name else 'Studio • collar'
   plain=bpy.data.materials.get(mid)
   if not plain:
    plain=bpy.data.materials.new(mid);plain.use_nodes=True
    p=plain.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(.028,.033,.038,1)
    p.inputs['Roughness'].default_value=.57 if 'native' in mid else .38
    p.inputs['Metallic'].default_value=0. if 'native' in mid else 1.
   o.data.materials.clear();o.data.materials.append(plain)
bpy.ops.object.select_all(action='DESELECT')
for mat in list(bpy.data.materials):
 if mat not in orig_mats and mat.users==0:bpy.data.materials.remove(mat)
for img in list(bpy.data.images):
 if img not in keep and img.users==0:bpy.data.images.remove(img)
for img in bpy.data.images:
 if img not in keep and img.users and img.name.startswith('T_SKF_'):
  target=next((e for e in keep if e.name==img.name.split('.png')[0]+'.png'),None)
  if target:
   img.user_remap(target)
   bpy.data.images.remove(img)
print('Texture slots',[(i.name,i.users) for i in bpy.data.images if i.users])

bpy.ops.wm.save_as_mainfile(filepath=str(prod/'SK_Frame_R3_Variants.blend'),compress=True)
print('Saved',len(rows),'native collections')
