from common_batch import *
import re,shutil,hashlib
game=json.loads((root/'Content/ColdSteelData/gunsmith.json').read_text('utf-8-sig'))
dest=stage/'Content';dest.mkdir(parents=True,exist_ok=True)
(stage/'Config').mkdir(exist_ok=True)
save(stage/'ResonanceR2.uproject',{'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':k,'Enabled':True} for k in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]})
(stage/'Config/DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
catalog={};grips={};hands={};paths={}
def key(p):return p.split('.')[0]
for gun in game['weapons']:
    d=gun['id']
    if not any(o['id']=='angled_foregrip' for o in gun['options'].get('underbarrel',[])):continue
    for i,b in enumerate(gun['options'].get('body',[]) or [dict(id='false')]):
        n=d[3:]+'_'+str(i)
        data=row(n)
        assert cases[n][:2]==[d,b['id']]
        grip=grips.setdefault(key(data[1]),n)
        profiles=[hands.setdefault(key(q),n+'_'+s) for s,q in zip(['skin','gloves'],data[-2:])]
        catalog[n]=dict(weapon=d,body=b['id'],mesh=key(data[0]),grip=grip,bone=data[2],skin=profiles[0],gloves=profiles[1])
def flip(m):return {v:k for k,v in m.items()}
save(batch/'plan.json',dict(catalog=catalog,grips=flip(grips),hands=flip(hands)))
queue=list(grips)+list(hands)
while queue:
    q=queue.pop(0)
    if q in paths or not q.startswith('/Game/') or '..' in q:continue
    fn=Path(q[6:]+'.uasset')
    src=root/'Content'/fn
    if not src.is_file():continue
    if len(paths)>1250:raise RuntimeError('Unexpected asset graph')
    out=dest/fn;out.parent.mkdir(parents=True,exist_ok=True)
    if not out.exists():shutil.copy2(src,out)
    paths[q]=hashlib.sha256(out.read_bytes()).hexdigest()
    with out.open('rb') as h:head=h.read(1048576)
    for b in set(re.findall(rb'/Game/[a-zA-Z0-9_/-]+',head)):
        p=b.decode()
        if p not in paths and p not in queue:queue.append(p)
save(batch/'seed.json',paths)
print('weapons',len(set(z['weapon'] for z in catalog.values())),'variants',len(catalog),'grips',len(grips),'skin/glove',len(hands),'staged',len(paths))
