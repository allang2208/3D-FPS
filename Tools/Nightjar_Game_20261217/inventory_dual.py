"""Read-only Source tables and SWEP references from the user-provided pistol addon."""
from pathlib import Path
import os,re,sys,struct,json
tool=Path(__file__).resolve().parent
sys.path.insert(0,str(tool.parent/'GModMotion'))
from inventory import index,script
arc=Path(os.environ.get('FPS_GMOD_PISTOLS','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))
rx=re.compile('akimbo|dual|double.?wield|two.?hand|one.?hand|_pair|left.?hand|_left|_right|single.?hand|_lh_|_rh_',re.I)
with arc.open('rb') as f:
 meta,entries,begin=index(f)
 def read(k):
    off,size,_=entries[k];f.seek(begin+off);return f.read(size)
 result=dict(entries=len(entries),lua={},models={},paths=[k for k in entries if rx.search(k)])
 for k in entries:
    if k.endswith('.lua'):
        lines=[s.strip() for s in script(read(k)).splitlines() if rx.search(s)]
        if lines:result['lua'][k]=lines
    if not k.endswith('.mdl'):continue
    b=read(k)
    if b[:4]!=b'IDST':continue
    def I(i):return struct.unpack_from('<i',b,i)[0]
    def name(i,j):
        pos=i+I(i+j);return b[pos:b.index(b'\0',pos)].decode('utf8','replace')
    seq=[name(I(192)+212*i,4) for i in range(I(188))]
    anim=[name(I(184)+100*i,4) for i in range(I(180))]
    hits=list(dict.fromkeys(v for v in seq+anim if rx.search(v)))
    result['models'][k]=dict(sequences=seq,descriptors=anim,hits=hits)
    if len(seq)>2 or hits:print(k.split('/')[-1],len(seq),len(anim),hits[:6])
print('models',len(result['models']),'lua',len(result['lua']),'files',len(result['paths']))
(tool.parents[1]/'Work'/tool.name/'dual.json').write_text(json.dumps(result,indent=2))
