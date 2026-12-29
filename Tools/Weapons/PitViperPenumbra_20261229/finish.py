"""Place packed art materials into the editable single-hand source after writing the rig-only FBX files."""
from pathlib import Path
import sys,json,hashlib,datetime
import bpy
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import root,source,prev,slots,here,revision
rig=root/'Rigs/DEB01_Single.blend'
game=root/'GameMesh/PitViper2011_DEB01_Game.blend'
bpy.ops.wm.open_mainfile(filepath=str(rig),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
ob=next(obj for obj in bpy.context.scene.objects if obj.type=='MESH' and len(obj.data.materials)>=7)
with bpy.data.libraries.load(str(game),link=False) as (lib,dst):
    dst.materials=list(slots)
for k,(label,mat) in enumerate(zip(slots,dst.materials)):
    old=ob.data.materials[k+3]
    old.name='Bind only '+label
    ob.data.materials[k+3]=mat;mat.name=label
    for node in mat.node_tree.nodes:
        if node.type=='VERTEX_COLOR':node.layer_name=ob.data.color_attributes[0].name
for im in bpy.data.images:
    if im.name.startswith('T_DEB01_') and not im.packed_file:im.pack()
bpy.context.scene['DEB01']='Weapon source in Viper reference pose. Arm materials are external to the weapon art pipeline.'
bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(rig),compress=True,relative_remap=False)
def entry(p):
    with p.open('rb') as f:return {'bytes':p.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
output=[p for folder in ('Master','GameMesh','Rigs','Textures') for p in sorted((root/folder).iterdir())
        if p.suffix in ('.blend','.tga','.json','.fbx','.glb','.npz')]
recipes=[here/(f+'.py') for f in ['surface','model','game_mesh','paint','atlas','game_scene','rigs','portable','finish']]
recipes.append(here.parent/'PitViperVenomBite_20261228/retopo_r1.py')
inputs=[source,prev.parent/'Model_R5/Model/PitViper2011_VenomBite_R5.blend',
        prev.parents[1]/'PitViperV2_20261218/layout.json',prev/'Hosts/rigs.json',*sorted((prev/'Hosts').glob('*.fbx'))]
if revision in ('R2','R3','R4'):
    inputs.append(prev.parents[1]/'PitViperV2_20261218/parts.json')
    recipes.append(here/'polish_r2.py')
if revision in ('R3','R4'):recipes.append(here/'rear_tab_r3.py')
if revision=='R4':recipes.append(here/'rear_tab_r4.py')
receipt=dict(release=f'Model_{revision}',date=datetime.datetime.now().astimezone().isoformat(),application=bpy.app.version_string,
             stage='offline modelling',ue_published=False,files={p.relative_to(root).as_posix():entry(p) for p in output},
             recipes={p.relative_to(here.parent).as_posix():entry(p) for p in recipes},
             inputs={p.relative_to(root.parents[1]).as_posix():entry(p) for p in inputs})
(root/f'Model_{revision}_delivery.json').write_text(json.dumps(receipt,indent=2))
print('DEB01 delivery',len(output),'files',flush=True)
