"""Run the established fitted cap projection on the new wool; retain glass and its underlying sea."""
from surfaces import bias,root,kit
import os,sys,shutil,runpy
hood=root/'Hood'
for key in ['rig.json','measure.json','form.npz']:
    shutil.copy2(root.parent/'R4/Hood/Author'/key,hood/'Author'/key)
for k in ['Wool','Twill']:
    for f in (root/'Maps').glob(k+'_*.png'):shutil.copy2(f,hood/'Maps'/f.name)
os.environ['DN_WORK']=str(hood)
sys.path.insert(0,str(kit/'Heads'))
# loom binds the folder at import; rebuild its bindings for the nested hood run.
sys.modules.pop('loom',None)
runpy.run_path(str(kit/'Heads/bake.py'),init_globals={'hood_finish':bias})
