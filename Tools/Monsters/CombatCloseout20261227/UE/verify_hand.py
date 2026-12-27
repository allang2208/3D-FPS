"""Summarize independently observed authority and client state in the HBWire fixture."""
import json,re,sys
from pathlib import Path
root=Path(sys.argv[1])
logs={role:(root/(file+'.log')).read_text(encoding='utf-8',errors='replace') for role,file in [('host','server'),('guest','client')]}
host=dict(dedicated='HBW_LISTEN dedicated=1' in logs['host'],weak='HBW_NET lag=65' in logs['host'],module='FPSGAMEEditor')
def samples(role,tag):
    result={}
    for l in logs[role].splitlines():
        if 'HBW_'+tag+' case=' not in l:continue
        fields=dict(re.findall(r'(\w+)=([^ ]+)',l))
        case=fields.pop('case')
        result[case]={k:float(v) for k,v in fields.items()}
    return result
tx=samples('host','TX')
# Profile sync and regeneration can change the pawn's total HP between
# samples. Only the server health receipts count as accepted hit amounts.
case=None
for line in logs['host'].splitlines():
    start=re.search(r'HBW_START case=(\w+)',line)
    if start:case=start.group(1)
    if case in tx:
        damage=re.search(r'PLAYER_DAMAGE amount=([0-9.]+)',line)
        if damage:tx[case].setdefault('accepted',[]).append(float(damage.group(1)))
    if 'HBW_TX' in line:case=None
rx={who:samples(who,'RX') for who in logs}
stages='guest host dodge inside interrupt cleanse late left right slam howl death'.split()
if host['dedicated']:stages.remove('host')
fail=[]
def expect(v,what):
    if not v:fail.append(what)
expect(host['weak'],'65 ms latency configured')
expect('HBW_END failures=0' in logs['host'],'authority checks')
expect('HBW_PROFILE guest=ready' in logs['host'],'guest profile actually attached')
expect('HBW_REENTRY resident=1' in logs['guest'],'re-entry after forced GC')
expect('HBW_LISTEN dedicated='+str(int(host['dedicated']))+' net=1' in logs['host'],'server mode')
for who,log in logs.items():
    if who=='host' and host['dedicated']:
        expect('HBW_LISTEN dedicated=1 net=1' in log,'dedicated driver ready')
    else:expect('HBW_READY' in log,who+' ready')
    if host['weak']:expect('HBW_NET lag=65 loss=3' in log,who+' simulated latency')
    expect('Fatal error:' not in log and 'Assertion failed:' not in log and 'Ensure condition failed:' not in log,who+' exceptions')
for case in stages:
    expect(tx.get(case,{}).get('ok')==1,case+' server')
    received=tx.get(case,{}).get('accepted',[])
    if case!='howl':expect(len(received)==(0 if case=='dodge' else 1),case+' accepted hit count')
    for who in (['guest'] if host['dedicated'] else ['host','guest']):
        s=rx[who].get(case)
        if not s:fail.append(who+' '+case+' no report');continue
        m=int(s['mask'])
        def has(flags):return (m&flags)==flags
        desc=who+' '+case+' '
        expect(s['endView']==0 and s['endLease']==0 and s['endLock']==0,desc+'release')
        if case in ('left','right','slam','howl'):
            expect(has({'left':512,'right':1024,'slam':2048,'howl':4096}[case]),desc+'attack pose')
            if case=='howl' and who=='guest':expect(has(8192),desc+'fear')
            continue
        expect(has(1|256),desc+'mark and crown')
        if case=='death':expect(has(16384|32768),desc+'death and local soft body')
        if case=='inside':expect(has(64),desc+'fixed sigil visible before close')
        victim=who==('host' if case=='host' else 'guest')
        if not victim:
            expect(m&(2|4|8|16|32|128)==0,desc+'observer isolation')
        elif case=='dodge':
            expect(has(2) and m&(4|8|16|32|128)==0,desc+'warning only')
        else:
            expect(has(2|4|8|16|32|128),desc+'captured, view, movement')
            if case=='late' and who=='guest':expect(s['early']>=.83,desc+'first relevant phase')
summary={'module':host['module'],'mode':root.name,'tx':tx,'rx':rx,'failures':fail}
(root/'summary.json').write_text(json.dumps(summary,indent=2))
print(root.name,'stages',len(tx),'failures',fail)
sys.exit(int(bool(fail)))
