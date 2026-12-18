"""Build the closeout receipt from the actual peer results. No profile access."""
from pathlib import Path
import json,sys,hashlib,shutil,re
tool=Path(__file__).resolve().parent
root=tool.parents[1]
w=root/'Work'/tool.name
out=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'R1'
def read(path):return json.loads(path.read_text('utf-8-sig'))
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def copy(path,key):
 dst=out/key
 dst.parent.mkdir(exist_ok=True,parents=True)
 if dst.exists() and sha(dst)!=sha(path):raise RuntimeError('Existing archived version: '+str(key))
 if not dst.exists():shutil.copy2(path,dst)
known=[p.relative_to(w/'Before') for p in (w/'Before').rglob('*') if p.is_file()]
added=[Path('Source/FPSGAME/Multiplayer/ColdSteelMagazineAuthority.cpp'),Path('Source/FPSGAME/Weapons/GenericMagazineWire.cpp')]
existing=[p for p in known if p not in added]
dll=root/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
files=existing+added
stale=[str(p) for p in files if (root/p).stat().st_mtime_ns>dll.stat().st_mtime_ns]
summary=dict(source={p.as_posix():sha(root/p) for p in files},new=[p.as_posix() for p in added],stale=stale,
             backup={p.as_posix():sha(w/'Before'/p) for p in existing},
             module=sha(dll),build='FPSGAMEEditor Win64 Development',tests={})
assert not stale,stale
assert 'Result: Succeeded' in (w/'build1.log').read_text('utf8',errors='replace')
archive=[w/'build1.log']
for batch,lag,loss in [('LAN01',0,0),('Weak01',85,5)]:
 d=w/batch
 packet=read(d/'receipt.json')
 host=read(d/'host.json')
 assert packet['passed'] and packet['clientReplaced'] and host['passed'] and len(host['cases'])==11
 for role in ['host','client','rejoin']:
  t=(d/(role+'.log')).read_text('utf8',errors='replace')
  assert 'lag=%d loss=%d'%(lag,loss) in t and 'MAG_WIRE net driver=IpNetDriver' in t
  assert 'Fatal error' not in t and 'Assertion failed' not in t
  if role=='host':assert 'cached profile, stale upload merged=1' in t
  if role!='host':assert read(d/(role+'.json'))['passed']
  archive.extend([d/(role+'.log'),d/(role+'.json'),d/(role+'-launch.json')])
 a=host['cases'];assert all(row['passed'] for row in a)
 assert a[8]['contacts']==2 and a[8]['magazine']==2 and a[7]['virtual']==a[6]['virtual']==29 and a[10]['reserve']==a[9]['reserve']==70
 summary['tests'][batch]=dict(**packet,delay_ms_per_peer=lag,loss_percent_setting_per_peer=loss,rows=a)
 archive.append(d/'receipt.json')
d=w/'Range02/range.log'
r=d.read_text('utf8',errors='replace')
assert 'LoadMap: /Game/GameMaps/DayNight_Lighting' in r
cases=re.findall(r'InfiniteAmmoAudit: PASS ([^\r\n]*)',r)
assert len(cases)==9 and 'InfiniteAmmoAudit: COMPLETE' in r and 'InfiniteAmmoAudit: FAIL' not in r
archive.append(d)
summary['tests']['Range02']=dict(level='DayNight_Lighting',passed=True,cases=cases)
print('Old',len(existing),'New',len(added),'Stale',stale,'Tests',[(k,v['passed'])for k,v in summary['tests'].items()])
(w/'verified.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf8')
if '--save' in sys.argv:
 for p in existing:copy(w/'Before'/p,Path('Before')/p)
 for p in files:copy(root/p,Path('After')/p)
 for p in archive+[w/'verified.json']:copy(p,p.relative_to(w))
 copy(tool/'README.md','README.md')
