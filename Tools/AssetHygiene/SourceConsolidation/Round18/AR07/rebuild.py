from ar07 import *
import sys,subprocess,shutil
BL=P('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
ex=W/'ASH12EclipseX_20261215/Signal';rl=W/'ASH12RoseLine_20261215/Slim_20261217';oden=W/'ASH12_Oden_20261218'
def run(job):
 r=Q/job;r.mkdir()
 inputs={}
 def stage(p,dest):
  dst=r/dest;dst.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,dst)
  inputs[str(p)]={'dest':dest,'sha256':sha(dst)};assert sha(p)==sha(dst)
 def script(p):
  inputs[str(p)]={'sha256':sha(p)}
  return p.read_text('utf-8-sig')
 log=[]
 for name,src,master,filename,idx in [('EX',D/'ASH12RedEclipse_20261215/EclipseX_Signal/assemble.py',ex,'EclipseSignal.blend','export.json'),('RL',T/'ASH12RoseLine_20261215/Slim/packet.py',rl,'ASH12_RoseLine_Slim_Studio.blend','r3_export.json'),('Support',T/'ASH12_Oden_Game_20261218/SupportR2/surfaces.py',oden/'Support_R2/Input',None,None)]:
  q=r/name;q.mkdir()
  code=script(src)
  if filename:
   stage(master/filename,name+'/'+filename)
   code=code[:code.index('root=')]+"root=source=out=Path(__file__).resolve().parent\n"+code[code.index('bpy.ops.wm.open_mainfile'):].replace('EclipseFit.blend','EclipseSignal.blend')
   if name=='EX':code=code[:code.index('# Work on a private copy')]+'bpy.context.view_layer.update()\ndeps=bpy.context.evaluated_depsgraph_get()\n'+code[code.index('rec=[]'):]
  else:
   code=code[:code.index('tool=')]+"out=src=lib=Path(__file__).resolve().parent\n"+code[code.index('C=np.array'):]
   for p in [ex/'EclipseSignal.blend',rl/'ASH12_RoseLine_Slim.blend']:stage(p,name+'/'+p.relative_to(W).as_posix())
   for key in ('vertical','angled','prism','canted','tactical_vertical'):
    p=D/('TacticalVerticalForegrip20260919/Integration/ASH12/Export/SM_TacticalVerticalForegrip.fbx' if key=='tactical_vertical' else f'ASH12UniversalAttachments20260919/Meshes/SM_ASH12_{key}.fbx')
    stage(p,name+'/'+p.relative_to(D).as_posix())
  code=code.replace('load_ui=False)','load_ui=False,use_scripts=False)\n'+('    ' if not filename else '')+'assert not bpy.data.libraries')
  assert not re.search('[DEFY]:[/\\\\]',code,re.I)
  f=q/'export.py';f.write_text(code,'utf8')
  write(job+'/inputs.json',inputs)
  with (q/'run.log').open('w') as fd:
   status=subprocess.run([str(BL),'-b','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','1','-P',str(f)],cwd=q,stdout=fd,stderr=subprocess.STDOUT,env={**os.environ,'TEMP':str(q),'TMP':str(q),'PYTHONDONTWRITEBYTECODE':'1'}).returncode
  outputs=[dict(file=p.name,sha256=sha(p),accepted=sha(master/p.name),same=sha(p)==sha(master/p.name)) for p in q.iterdir() if p.suffix in ('.json','.bin','.npy') and (master/p.name).exists()]
  log.append(dict(branch=name,status=status,script=sha(f),outputs=outputs));print(name,status,len(outputs),sum(x['same'] for x in outputs))
  write(job+'/products.json',log)
if __name__=='__main__':run(sys.argv[1])
