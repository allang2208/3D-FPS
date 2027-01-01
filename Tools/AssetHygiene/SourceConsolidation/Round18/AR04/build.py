from scope import *
import shutil,subprocess,sys,hashlib
out=w/sys.argv[1]
out.mkdir()
bl=P('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
files={}
def cp(f,rel):
 dst=out/rel
 dst.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(f,dst)
 files[rel]=[f.as_posix(),hashlib.sha256(dst.read_bytes()).hexdigest()]
for rel in ('V10_Molten_20261215/Blend/HK416_HeavyHydraulic_V10_Editable.blend','V9_Surface_20261215/idle_build_receipt.json'):cp(hh/rel,'HH/'+rel)
cp(src/'HK416Reworked20260930/authoring.json','SourceAssets/HK416Reworked20260930/authoring.json')
for f in (tools/hh.name).glob('step1[45]*py'):
 dst='Tools/HH/'+f.name
 cp(f,dst)
 p=out/dst
 p.write_text(p.read_text(encoding='utf8').replace(hh.as_posix(),(out/'HH').as_posix()),encoding='utf8')
cp(src/'HK416Reworked20260930/Exports/SK_HK416_Manny.fbx','Base/factory.fbx')
for f in (a/'HK416SilentHunter_20261214/Exports').glob('*.fbx'):cp(f,'Base/'+f.name)
cp(hh/'V12_Steam_20261215/Exports/SK_HK416_HeavyHydraulic_Manny.fbx','Compare/reference.fbx')
cp(seal/'HK416_MagTopSeal_Master.blend','Base/Mag.blend')
cp(P(__file__).with_name('freeze.py'),'freeze.py')
cp(P(__file__).with_name('stage.py'),'stage.py')
dump(out.name+'/sources.json',files)
with (out/'build.log').open('w',encoding='utf8') as log:
 for script in [out/'freeze.py',*sorted((out/'Tools/HH').glob('*.py')),out/'stage.py']:
  subprocess.run([str(bl),'-b','--factory-startup','--disable-autoexec','--python-exit-code','9','-P',str(script)],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
