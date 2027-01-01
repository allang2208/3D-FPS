from scope06 import *
import sys,shutil
out=Q/sys.argv[1]
out.mkdir()
for src,key in [(W/B.name/'Game_R1/catalog.json','catalog.json'),(A/'Accepted_Final/accepted_manifest.json','accepted.json'),(Q/'motion06.json','plan.json')]:shutil.copyfile(src,out/key)
for k,v in read(out/'plan.json').items():
 if v['status'] in ('GameR1','Approved'):shutil.copyfile(v['source'],out/(k+'.npz'))
shutil.copyfile(P(__file__).with_name('tracks06.py'),out/'tracks06.py')
import subprocess
subprocess.run([sys.executable,'-B','-I','tracks06.py'],cwd=out,check=True)
