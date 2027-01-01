"""Recreate geometry in a fresh work folder. No editor, old snapshots or archived source."""
import sys,subprocess,hashlib,shutil,re
from scope05 import *
blender=P('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(label):
 assert re.fullmatch('[A-Za-z0-9_-]+',label)
 d=work/label
 assert d.resolve()==d
 d.mkdir()
 source=d/'input'
 target=d/'output'
 heat=b/h.name
 inputs=[g/'QBZ191_RearGripSections_Editable.blend',s/'QBZ191Hero20260913/export_mesh.py',s/'QBZ191Attachments20260913/geometry_inputs.json',arg/'Blend/QBZ191_Argent_R3_1.blend',obs/'V5_1/Blend/QBZ191_Obsidian_V5_1.blend',v/'ModelInputs/qbz191_obsidian.fbx',u/arg.name/'Game_20261217/export.py',u/obs.name/'UE_20261216/export_v5.py',next(h.glob('step0*.py')),next(h.glob('step1*.py'))]
 receipt={}
 rigs=s/'M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs'
 for p in inputs+[rigs/'AssaultRifle/RIG_AssaultRifle.blend',rigs/'Manny/RIG_UE5_Manny.blend']:
  q=source/(p.relative_to(root) if p.is_relative_to(root) else p.relative_to(a))
  q.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(p,q)
  assert digest(q)==digest(p)
  receipt[q.relative_to(source).as_posix()]=dict(path=p.as_posix(),sha256=digest(q))
 save(label+'/inputs.json',receipt)
 scripts={}
 scripts['Factory']="""import bpy
from pathlib import Path
src=Path(__file__).parent/'input/SourceAssets'
out=Path(__file__).parent/'output/Factory'
out.mkdir(parents=True)
bpy.ops.wm.open_mainfile(filepath=str(src/'PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'))
rig=bpy.data.objects['SK_M4_Infima']
rig.data.pose_position='REST'
bpy.context.view_layer.update()
objects=[ob for ob in bpy.data.collections['QBZ_LOW'].objects if ob.type=='MESH' and not ob.get('is_static_head')]
ns={'__name__':'export_mesh'}
exec((src/'QBZ191Hero20260913/export_mesh.py').read_text('utf8'),ns)
ns['export_joined'](rig,bpy.data.objects['SK_Manny_Arms_Export'],objects,out)
"""
 for k,p in zip(['Argent','Obsidian','Muzzle','Thermal'],inputs[6:]):
  code=(source/p.relative_to(root)).read_text('utf-8-sig')
  if k in ('Argent','Obsidian'):
   code=code[:code.index('t=Path(')]+f"root=Path(__file__).parent/'input'\nv=root/'{arg.name if k=='Argent' else obs.name+'/V5_1'}'\n"+code[code.index("src=root/"):]
   code=re.sub('(?m)^out=author.*$',f"out=Path(__file__).parent/'output/{k}'",code)
   if k=='Obsidian':
    code=code[:code.index('magpose=Matrix(')].replace('QBZ191_Obsidian_V5.blend','QBZ191_Obsidian_V5_1.blend')+"(out/'slots.json').write_text(json.dumps(dict(meshes=slots,cap_shift=round(100*(back-join_y),6)),indent=2),encoding='utf-8')"
  elif k=='Muzzle':
   code=code[:code.index('LIVE_UASSET =')]+"""PROD_DIR=Path(__file__).parent/'output/Thermal'
SRC_FBX=Path(__file__).parent/'input/SourceAssets/ProductionMasters_20261228/Shared/QBZ191Revision_20261230/ModelInputs/qbz191_obsidian.fbx'
FBX_OUT=PROD_DIR/'FBX/SK_QBZ191_Obsidian_Manny_MuzzleFixed.fbx'
FBX_OUT.parent.mkdir(parents=True)
RECEIPT_OUT=PROD_DIR/'offline_muzzle.json'
bak_uasset=bak_sha=None
"""+code[code.index('# 2. Load exact'):]
  else:
   code=code[:code.index('PROD_DIR =')]+"""PROD_DIR=Path(__file__).parent/'output/Thermal'
SHD_DIR=PROD_DIR/'Shaders'
FBX_DIR=PROD_DIR/'FBX'
TEX_DIR=PROD_DIR/'Textures'
for d in [SHD_DIR,FBX_DIR,TEX_DIR]:d.mkdir(parents=True,exist_ok=True)
"""+code[code.index('def periodic_value_noise'):]
  scripts[k]=code
 results={}
 for name,code in scripts.items():
  p=d/(name+'.py')
  assert not any(x in code for x in ['F:/','Y:/','RetiredSources','BeforeSource','F:\\'])
  p.write_text(code,'utf8')
  with (d/(name+'.log')).open('wb') as log:
   results[name]=subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',p],cwd=d,stdout=log,stderr=subprocess.STDOUT).returncode
  save(label+'/status.json',results)
 print(results)
if __name__=='__main__':run(sys.argv[1])
