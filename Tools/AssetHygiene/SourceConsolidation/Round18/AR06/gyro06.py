from scope06 import *
import subprocess,sys,shutil
stage=Q/sys.argv[1]
stage.mkdir()
d=F/'M16AstralOrrery_20261215'
src=T/d.name/'step3c_render_gyro_frames_blender.py'
master=d/'Source/M16_AstralOrrery_V4_Master.blend'
shutil.copyfile(master,stage/master.name)
module=src.read_text('utf-8-sig')
code="""import bpy,json,hashlib,sys
from pathlib import Path
from io_scene_fbx import parse_fbx
base=Path(__file__).parent
EXPORT_RINGS_DIR=base
bpy.ops.wm.open_mainfile(filepath=str(base/'M16_AstralOrrery_V4_Master.blend'),load_ui=False)
"""+module[module.index('MODULAR_EXPORT_MAP ='):module.index('core_light =')]+"""
def sign(p):
 root,_=parse_fbx.parse(str(p))
 obs=next(o for o in root.elems if o.id==b'Objects')
 meshes=[]
 for m in obs.elems:
  if m.id==b'Geometry':
   meshes.append({e.id.decode():hashlib.sha256(e.props[0].tobytes()).hexdigest() for e in m.elems if e.id in (b'Vertices',b'PolygonVertexIndex')})
 assert meshes
 return meshes
(base/'geometry.json').write_text(json.dumps({p.name:sign(p) for p in base.glob('*.fbx')},indent=1))
"""
(stage/'gyros.py').write_text(code,'utf8')
(stage/'inputs.json').write_text(json.dumps({str(x):sha(x) for x in (src,master)},indent=1))
for folder in (stage,stage/'Reference'):
 if folder!=stage:
  folder.mkdir()
  for p in (d/'Exports/AnimRings').glob('*.fbx'):shutil.copyfile(p,folder/p.name)
  (folder/'gyros.py').write_text(code[:code.index('bpy.ops.wm.open_mainfile')]+code[code.index('def sign('):])
 with (folder/'log.txt').open('xb') as log:subprocess.run(['E:/Program Files/Blender Foundation/Blender 5.1/blender.exe','-b','--factory-startup','--disable-autoexec','--python-exit-code','7','--python',str(folder/'gyros.py')],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
a=read(stage/'geometry.json');b=read(stage/'Reference/geometry.json')
print({k:a.get(k)==v for k,v in b.items()})
