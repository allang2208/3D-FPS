import json,os,re,sys
from pathlib import Path
h=Path(os.environ['SW_HOST'])
def analyze(k):
 n=h/'Net'/k
 state=json.loads((n/'status.json').read_text())
 read=lambda stem:(n/stem).read_text(encoding='utf8',errors='ignore')
 logs={p:read(p+'.tsv') for p in ['host','shot','ally']}
 H=read('host.log')
 rpc=re.findall(r'LORDS_E_RPC who=(\S+) before=(\d) after=(\d) utc=([\d.]+)',H)
 times=lambda v,pattern:[float(t) for t in re.findall(r'^(-?[0-9.]+)\t'+pattern,v,re.M)]
 staged={p:re.findall('CHEST (\\d)',s) for p,s in logs.items()}
 simultaneous={p:'CONCURRENT 3' in s for p,s in logs.items()}
 shots=[s for v in logs.values() for s in v.splitlines() if 'SHOT_SEND' in s]
 pings=list(map(float,re.findall(r'ping=([\d.]+)',logs['host'])))
 shots_left=sorted(map(int,re.findall(r'remaining=(\d+)',logs['host'])))
 surface=[s.split('LORDS_SURFACE ')[-1] for s in H.splitlines() if 'LORDS_SURFACE' in s]
 test='late' in k
 expected='4' if test else '3'
 phases={p:{x:re.findall('BOSS x='+x+r' serial=1 state=2 kind=\w+ phase=(\d)',v) for x in ('825','1170','355')} for p,v in logs.items()}
 correct={p:(expected in vals['825'] and ('3' if test else '4') not in vals['825'] and '4' in vals['1170'] and '3' not in vals['1170'] and '0' in vals['355']) for p,vals in phases.items()}
 end={p:all(('BOSS x='+x+' serial=1 state=5') in v for x in ('825','1170','355')) for p,v in logs.items()}
 sent=[t for p in ('ally','shot') for t in times(logs[p],'OPEN_SEND focus=1 closed=1')]
 gap=round(1000*abs(sent[0]-sent[1]),2) if len(sent)==2 else None
 delay=round(1000*abs(float(rpc[0][-1])-float(rpc[1][-1])),2) if len(rpc)==2 else None
 checks=dict(connected=all(v==0 for v in state['status'].values()) and all('IpNetDriver' in v for v in logs.values()) and len(pings)==2,
  double_open=gap!=None and gap<80 and len(set(a[0] for a in rpc))==2 and sorted([r[1:3] for r in rpc])==[('0','0'),('1','0')] and all(x==['1','2','3'] for x in staged.values()),
  concurrent=all(simultaneous.values()) and logs['host'].count('accepted=1')==3, recovery=all(end.values()), phases=all(correct.values()),
  fired=shots_left==[24,25] and len(shots)==1,cut_or_late=bool(surface and ('phase=4' in surface[0] if test else 'kind=2' in surface[0] and 'block=0' in surface[0])) if k!='high01' else False)
 errors={p:[s[:160] for s in read(p+'.log').splitlines() if any(x in s.lower() for x in ('assertion failed','ensure condition failed','fatal error','reliable buffer overflow','unresolved rpc','lognet: error:','lognetpackagemap: error:'))] for p in logs}
 checks['errors']=not any(errors.values())
 row=dict(name=k,run=state,ping_ms=pings,open_issued_gap_ms=gap,open_arrival_gap_ms=delay,open_rpc=rpc,stage=staged,peaks=simultaneous,spells=phases,shots=shots,server=surface,remaining=shots_left,errors=errors,checks=checks)
 print(k,pings,gap,delay,','.join(a for a,v in checks.items() if not v) or 'pass')
 return row
results=[analyze(k) for k in sys.argv[1:]]
(h/'Receipts/network.json').write_text(json.dumps(results,indent=2))
