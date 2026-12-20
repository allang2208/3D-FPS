from pathlib import Path
from mathutils import Matrix
import bpy,sys,shutil
dst,work=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:2]]
prior=dst.parent/'Model_R3'
bpy.ops.wm.open_mainfile(filepath=str(prior/'RL01_Master.blend'),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
# Replace the matching high lettering meshes only. The atlas was baked on the original low UVs.
names=['Etch • RL-01','Etch • RL-01    /    RED','Etch • •  0 1 9   /   A  •','Etch • A019']
original=[scene.objects[n] for n in names]
with bpy.data.libraries.load(str(dst/'RL01_High_R5.blend'),link=False) as (a,b):
    b.objects=names
for new,old in zip(b.objects,original):
    label=old.name
    old.users_collection[0].objects.link(new)
    new.matrix_world=Matrix.Diagonal((.001,.001,.001,1))@new.matrix_world
    bpy.data.objects.remove(old,do_unlink=True)
    new.name=label
scene['Artwork']='RL-01 / R5 • shared BL-01 B stencil on both plates and clamp'
for img in bpy.data.images:
    if img.name.startswith('T_RL01_'):img.filepath='//Textures/'+img.name
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'RL01_Master.blend'),compress=True,relative_remap=False)
# The source-mount library uses the same relative Texture directory. R4 FBXs in the game retain their exact UVs.
shutil.copyfile(prior/'RL01_Fitted.blend',dst/'RL01_Fitted.blend')
