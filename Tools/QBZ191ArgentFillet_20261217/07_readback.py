"""Read-back check for the new Blender kit, including the linked 4K images in the separate files."""
import bpy,json,sys,hashlib
from pathlib import Path
folder=Path(__file__).resolve().parent
root=folder.parents[1]
w=root/'Work'/folder.name
prod=Path('F:/FPSGAMEData/ArtProduction')/folder.name
samples=[prod/'Blend/QBZ191_Argent_R3_1.blend']+sorted((prod/'Parts').glob('AG_*.blend'))
record=[]
for p in samples:
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
 scene=bpy.context.scene
 master=p.parent.name=='Blend'
 geo=[ob for ob in scene.objects if ob.type=='MESH' and (not master or ob.get('SOURCE_SLOT'))]
 assert geo and all(ob.data.uv_layers.get('UV0_Atlas') for ob in geo)
 assert not any(('magazine' in o.name.lower() or 'drum' in o.name.lower()) for o in scene.objects if o.type=='MESH')
 bind=[]
 if master:
  rig=next(o for o in scene.objects if o.type=='ARMATURE')
  assert all(o.get('GAME_BIND') in rig.data.bones for o in geo)
  bind=sorted({o.get('GAME_BIND') for o in geo})
  assert len(geo)==40
 bounds=[(min(x for x,y,z in o.bound_box),max(x for x,y,z in o.bound_box)) for o in geo]
 textures={node.image for ob in geo for m in ob.data.materials for node in m.node_tree.nodes if node.type=='TEX_IMAGE'}
 missing=[str(i.filepath) for i in textures if not i.packed_file and not Path(bpy.path.abspath(i.filepath)).is_file()]
 assert len(textures)==(15 if master else 5*len(set(ob["TextureSet"] for ob in geo)))
 assert not missing,missing
 if master:assert all(i.packed_file for i in textures)
 else:assert all(i.filepath.replace(chr(92),"/").startswith("//../PBR/") for i in textures),[i.filepath for i in textures]
 item=dict(asset=p.name,mesh_count=len(geo),triangles=sum(len(o.data.polygons) for o in geo),slots=sorted({o.get('SOURCE_SLOT','') for o in geo}),bound=bind,packed=sum(bool(i.packed_file) for i in textures),linked_4k=len(textures),external_libraries=[l.filepath for l in bpy.data.libraries if l.users>0],missing=missing)
 print('READBACK',item['asset'],item['mesh_count'],item['triangles'],item['packed'],item['external_libraries'],flush=True)
 record.append(item)
assert len(record)==24
assert sum(row['triangles'] for row in record[1:])==record[0]['triangles']
(w/'readback.json').write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding='utf-8')
