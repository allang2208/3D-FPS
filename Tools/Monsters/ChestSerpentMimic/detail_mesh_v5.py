import sys,math
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
out=e.SRC_ROOT/'V5_20261219'
e.EXP_CHAR_DIR=out/'Exports/Character'
e.EXP_CHAR_DIR.mkdir(exist_ok=True,parents=True)
master=out/'BlenderMaster'/e.MASTER_BLEND.name
master.parent.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(e.MASTER_BLEND))
for im in bpy.data.images:
    path=out/'Textures'/Path(im.filepath).name
    if path.is_file():
        if im.packed_file:
            im.unpack(method='REMOVE')
        im.filepath=str(path)
        im.reload()
obj=bpy.data.objects['SK_ChestSerpentMimic']
mesh=obj.data
uv=mesh.uv_layers.active.data
coords={}
for face in mesh.polygons:
    if 'Scale' in mesh.materials[face.material_index].name and len(face.vertices)==4:
        for i in face.loop_indices:
            coords[mesh.loops[i].vertex_index]=tuple(uv[i].uv)
length=max(v for u,v in coords.values())
normals={i:mesh.vertices[i].normal.copy() for i in coords}
for i,(u,v) in coords.items():
    x=min(u,1-u)
    fade=min(1,v/.42,(length-v)/.63)
    ridge=math.exp(-(x/.048)**2)
    flank=math.exp(-((x-.118)/.036)**2)
    wave=(.5+.5*math.cos(math.tau*(v*7-2*x)))**2
    delta=fade*(ridge*(.004+.009*wave)+flank*.005*(1-wave))
    mesh.vertices[i].co+=normals[i]*delta
mesh.update()
bpy.ops.wm.save_as_mainfile(filepath=str(master),relative_remap=True)
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
e.convert_scene_to_ue_cm(arm,obj)
e.export_lods(arm,obj)
