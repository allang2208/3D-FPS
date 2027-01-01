from scope06 import *
import sys,subprocess,shutil
stage=Q/sys.argv[1]
stage.mkdir(exist_ok=False)
prod=T/'Weapons/M16DirectFit_20261220'
batch=stage/prod.name/'Game_R3'
scripts=stage/'Tools/Weapons'/prod.name
station=scripts.parent/'M16TacticalReview_20261220/station.py'
texture=P('QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures')
inputs={}
def take(p,q):
 q.parent.mkdir(exist_ok=True,parents=True)
 assert not q.exists()
 shutil.copyfile(p,q)
 inputs[q.relative_to(stage).as_posix()]=[str(p),sha(q)]
for p in (R/'Input').glob('*.bin'):take(p,batch/'Input'/p.name)
for p in ('BC','ORM','N_OpenGL'):take(F/texture/f'T_Q191_Seat_{p}.png',stage/texture/f'T_Q191_Seat_{p}.png')
take(R/'jobs.json',batch/'jobs.json')
take(R/'records.json',batch/'records.json')
from scipy.spatial.transform import Rotation
import numpy as np
for k in range(3):
 with (batch/f'Input/SK{k}.bin').open('rb') as f:
  n,i=np.fromfile(f,'i',2)
  v=np.fromfile(f,'f',3*n).reshape(-1,3).astype('d')
  t=np.fromfile(f,'i',i).reshape(-1,3)
  m=np.fromfile(f,'i')
 w=np.array(read(batch/'records.json')['SK'+str(k)]['wpn'])
 u=(v-w[:3]*10)@Rotation.from_quat(w[3:7]).as_matrix()
 t=t[m<[13,8,7][k]]
 with (batch/f'Input/body{k}.bin').open('xb') as f:
  np.array([n,t.size],dtype='i').tofile(f)
  u.astype('f').tofile(f)
  t.astype('i').tofile(f)
for p in ['shape.py' ,'model.py','core.py','r3.py']:take(prod/p,scripts/p)
take(prod.parent/station.parent.name/station.name,station)
src=batch/'Source'
src.mkdir()
(stage/'Work'/prod.name).mkdir(parents=True)
s=station.read_text('utf8').split('def rings():')[0]
s=s[:s.index('work=')]+"work=root/'M16DirectFit_20261220/Game_R3/Input'\n"+s[s.index('grips='):]
if "source/'Input/Work'" in s:
 raise RuntimeError("Select the published R3 station entry first")
s=s.replace("work=root/'M16DirectFit_20261220/Game_R3/Input'", "work=root/'M16DirectFit_20261220/Game_R3/Input'\nsource=work.parent")
station.write_text(s,'utf8')
core=scripts/'core.py'
core.write_text(core.read_text('utf8').replace("Path('F:/FPSGAMEData/ArtProduction')","root"),'utf8')
(stage/'inputs.json').write_text(json.dumps(inputs,indent=1))
for cmd in [[sys.executable,'-I','-B','-c',"import sys,runpy;sys.path.insert(0,'.');runpy.run_path('shape.py',run_name='__main__')"],['E:/Program Files/Blender Foundation/Blender 5.1/blender.exe','--background','--factory-startup','--disable-autoexec','--python-exit-code','7','--python',str(scripts/'model.py')]]:
 with (stage/'build.log').open('ab') as log:subprocess.run(cmd,cwd=scripts,stdout=log,stderr=subprocess.STDOUT,check=True)
take(prod/'body_stage.py',scripts/'body_stage_input.txt')
body=(scripts/'body_stage_input.txt').read_text()
code=body[:body.index('host=batch')]+body[body.index('records=json'):body.index("for name in ['rail.src'")]
(scripts/'frames.py').write_text(code,'utf8')
subprocess.run([sys.executable,'-B','frames.py'],cwd=scripts,check=True)
(stage/'inputs.json').write_text(json.dumps(inputs,indent=1))
def normal(p):
 with p.open('rb') as f:
  if p.suffix=='.src':n,b=np.fromfile(f,'i',2)
  else:
   h=json.loads(f.readline());n,b=h['vertices'],h['triangles']
  v=np.fromfile(f,'f',n*3);t=np.fromfile(f,'i',b*3).reshape(-1,3)
  no=np.fromfile(f,'f',b*9).reshape(-1,9);uv=np.fromfile(f,'f',b*6).reshape(-1,6)
  assert not f.read()
  idx=np.lexsort(t.T)
  return [v,t[idx],no[idx],uv[idx]]
metrics={}
for p in sorted(src.iterdir()):
 if p.suffix=='.bin' or p.name=='rail.src':
  metrics[p.name]=[float(abs(x-y).max()) for x,y in zip(normal(p),normal(R/'Source'/p.name))]
(stage/'max_abs_vertex_index_normal_uv.json').write_text(json.dumps(metrics,indent=1))
comparison={p.name:[sha(p),sha(R/'Source'/p.name)] for p in src.iterdir() if p.suffix!='.blend'}
(stage/'compared.json').write_text(json.dumps(comparison,indent=1))
print(len(comparison),[k for k,(a,b) in comparison.items() if a!=b])
