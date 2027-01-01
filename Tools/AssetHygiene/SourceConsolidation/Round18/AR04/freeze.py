import bpy,json,hashlib,shutil
from pathlib import Path as P
root=P(__file__).parent
deps={}
def ingest(f):
 assert f.exists() and not set(x.lower() for x in f.parts)&{'trash','retiredsources','work'} and f.drive.upper() in ['D:','F:'],f
 dest=root/'Lib'/f.drive[0]/f.relative_to(f.anchor)
 dest.parent.mkdir(parents=True,exist_ok=True)
 if not dest.exists():shutil.copyfile(f,dest)
 deps[f.as_posix()]=hashlib.sha256(dest.read_bytes()).hexdigest()
 return dest
def openfile(f):bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
def local(f):
 openfile(f)
 for image in bpy.data.images:
  if image.source=='FILE' and image.filepath and not image.packed_file and not image.library:
   path=P(bpy.path.abspath(image.filepath))
   if path.name.startswith('T_HK416_HeavyHydraulic_'):
    path=P('F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/Textures')/path.name
   elif path.name.startswith(('T_Manny','T_AssaultRifle')):
    path=P('D:/FPS3D/FPSGAME/SourceAssets/M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Textures')/('Manny' if 'Manny' in path.name else 'AssaultRifle')/path.name
   if path.exists():image.filepath=str(ingest(path))
   else:deps[str(path)]='missing'
 for lib in bpy.data.libraries:lib.filepath=str(ingest(P(bpy.path.abspath(lib.filepath))))
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(f),compress=True)
f=next((root/'HH').rglob('*V10*.blend'))
openfile(f)
libs=[ingest(P(bpy.path.abspath(lib.filepath))) for lib in bpy.data.libraries]
for lib in libs:local(lib)
local(f)
(root/'deps.json').write_text(json.dumps(deps,indent=1),encoding='utf8')
