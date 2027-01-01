"""Restore the support chain from current Tracks, with the old track values removed before application."""
import json,os,runpy,sys,shutil,hashlib
from pathlib import Path
project,weapons,out=[Path(x).resolve() for x in sys.argv[1:]]
out.mkdir(parents=True,exist_ok=False)
n='RSH12InspectRelease_20261219'
os.environ['FPS_ART_PRODUCTION']=str(out)
tool=out/'Tools'/n/'install_tracks.py'
tool.parent.mkdir(parents=True)
shutil.copyfile(project/'Tools'/n/tool.name,tool)
apply=runpy.run_path(str(tool))['apply']
receipt={}
def load(p):return json.loads(p.read_text(encoding='utf8'))
for family in ['angled','vertical','prism','canted']:
    name=family+'.json'
    src=project/'SourceAssets/RSH12Foregrips20261004/Profiles'/name
    track=out/'SourceAssets/Weapons'/n/'Tracks'/name
    track.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(weapons/n/'Tracks'/name,track)
    change=load(track)
    target=load(src)
    entry=next(c for c in target['clips'] if c['base']==change['base'])
    bones={t['bone'] for t in change['tracks']}
    for i,t in enumerate(entry['tracks']):
        if t['bone'] in bones:entry['tracks'][i]={'bone':t['bone']}
    rebuilt=apply(target)
    ref=load(weapons/n/'Profiles'/name)
    dst=out/name
    dst.write_text(json.dumps(rebuilt,separators=(',',':')),encoding='utf8')
    receipt[family]=dict(restored=len(bones),equals_current=rebuilt==load(src),equals_reference=rebuilt==ref,base=change['base'],sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
(out/'evidence.json').write_text(json.dumps(receipt,indent=2))
