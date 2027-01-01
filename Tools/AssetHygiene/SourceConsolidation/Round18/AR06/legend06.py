from scope06 import *
import subprocess,sys,shutil,re
work=Q/sys.argv[1]
work.mkdir()
for d in [F/'M16DawnVerdict_20261214',F/'M16AstralOrrery_20261215']:
 base=work/d.name
 (base/'Source').mkdir(parents=True)
 (base/'Exports').mkdir()
 src=S/'M16Gameplay20260919/Export/SK_M16_Manny.fbx'
 master=next((d/'Source').glob('*Master.blend'))
 script=next((T/d.name).glob('step4_export*.py'))
 shutil.copyfile(src,base/src.name)
 shutil.copyfile(master,base/'Source'/master.name)
 text=script.read_text('utf-8-sig')
 text=re.sub(r'^FBX_SRC = .*$',"FBX_SRC = Path(__file__).parent/'SK_M16_Manny.fbx'",text,flags=re.M)
 text=re.sub(r'^PROD = .*$',"PROD = Path(__file__).parent",text,flags=re.M).replace('import_scene.fbx(filepath=str(FBX_SRC))','import_scene.fbx(filepath=str(FBX_SRC), use_image_search=False)')
 (base/script.name).write_text(text,'utf8')
 (base/'inputs.json').write_text(json.dumps({str(x):sha(x) for x in (script,master,src)},indent=1))
 with (base/'log.txt').open('xb') as out:
  subprocess.run(['E:/Program Files/Blender Foundation/Blender 5.1/blender.exe','-b','--factory-startup','--disable-autoexec','--python-exit-code','7','--python',str(base/script.name)],cwd=base,stdout=out,stderr=subprocess.STDOUT,check=True)
 a,b=[read(x/'blender_build_receipt.json') for x in (base,d)]
 result={k:a[k]==b.get(k) for k in a if k not in ('master_blend','rigged_blend','exported_fbx','fbx_bytes')}
 (base/'compared.json').write_text(json.dumps(result,indent=1))
 print(d.name,result)
