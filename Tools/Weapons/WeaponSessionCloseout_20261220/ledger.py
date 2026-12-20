from pathlib import Path
import os,json,hashlib,datetime,csv
from collections import Counter
T=Path(__file__).resolve().parent
P=T.parents[2]
W=P/'Work'/T.name
Z=Path('F:/FPSGAMEData/ArtProduction')/T.name
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(f,d):f.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
def info(p):
    return dict(bytes=p.stat().st_size,modified=datetime.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(),sha256=sha(p))
dll=Z/'Net/FPSGAME/Binaries/Win64/UnrealEditor-FPSGAME.dll'
main=P/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
link=P/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/UnrealEditor-FPSGAME.dll.rsp'
rsp=link.read_text('utf-8-sig',errors='ignore')
changes=read(W/'changes.json')
logs=[]
for entry in changes:
    file=P/entry['name']
    obj=link.parent/(file.name+'.obj')
    logs.append(dict(path=entry['name'],same_input=sha(file)==entry['after'],recorded_after=entry['after'],mtime=file.stat().st_mtime,compiled=obj.stat().st_mtime if obj.is_file() else None,link_input=obj.name in rsp,stale=file.stat().st_mtime>main.stat().st_mtime,private_stale=file.stat().st_mtime>dll.stat().st_mtime))
if (W/'private_link.json').exists() and sha(dll)==read(W/'private_link.json')['sha']:
    scoped=W/'M870PresentationWireAudit.cpp.obj'
    for item in logs:
        if item['path'].endswith('M870PresentationWireAudit.cpp'):
            item['test_obj_compiled']=scoped.stat().st_mtime
            item['test_obj_linked_in_rsp']=scoped.as_posix() in (W/'private_link.rsp').read_text('utf-8-sig')
log=Path((W/'lastbuild.txt').read_text('utf-8-sig').strip())
build=dict(module=info(main),audit_module=info(dll),files=logs,build_log=str(log),build_succeeded='Result: Succeeded' in log.read_text('utf8',errors='ignore'))
build['formal_stale']=[item['path'] for item in logs if item['stale']]
build['private_stale']=[item['path'] for item in logs if item['private_stale']]
build['main_matches_test_module']=build['module']['sha256']==build['audit_module']['sha256']
save(W/'build.json',build)
pub=read(Z/'published.json')
before=after=0
for k,v in pub['packages'].items():
    rel=k[6:]+'.uasset';dst=P/'Content'/rel
    assert sha(dst)==v['after'],k
    after+=dst.stat().st_size
    if v['before']:
        f=Z/'Before/Content'/rel
        assert sha(f)==v['before'],k
        before+=f.stat().st_size
save(W/'publication_bytes.json',dict(package_count=len(pub['packages']),before_bytes=before,after_bytes=after,live_delta_bytes=after-before,original_bytes_retained=before,deleted_bytes=0))
print('Bytes',before,after,'stale',[i['path']for i in logs if i['stale']],'dll',build['module']['sha256']==build['audit_module']['sha256'])
def summarize(folder):
    d={}
    for key in ('client','host','rejoin','net_after'):
        f=folder/(key+'.json')
        if f.exists():
            a=read(f)
            if key=='net_after':
                d[key]=dict(total=a['checks'],failures=a['failures'],failed=[c['case']for c in a['results']if not c['passed']])
                continue
            cases=a['cases']
            d[key]=dict(passed=a['passed'],count=len(cases),pitch=[round(r['aim_pitch'],4) for r in cases],
                max_grip_cm=max(c.get('grip_error_cm',0.)for c in cases),lag_simulation='lag_ms=60 loss_percent=5' in (folder/(key+'.log')).read_text('utf8',errors='ignore'))
            if key=='host':
                d[key]['endpoint_max_cm']={k:max((row[k]for row in cases if row.get('phase')!=4 and k in row),default=None)for k in ('host_endpoint_error_cm','owner_endpoint_error_cm')}
                d[key]['failures']=[dict(slot=i,phase=row['phase'],failed=[k for k in ('client_observer','server_identity','server_aim','server_support_or_expiry','owner_laser_or_expiry','host_laser_endpoint')if not row.get(k)])for i,row in enumerate(cases) if not all(row.get(k)for k in ('client_observer','server_identity','server_aim','server_support_or_expiry','owner_laser_or_expiry','host_laser_endpoint'))]
            if key!='host':
                d[key]['observed_seconds']=[q.get('observation_seconds')for q in cases]
                d[key]['remote_aim']=[c['remote_aim'] for c in cases]
                d[key]['laser']=[c['remote_laser'] for c in cases]
                d[key]['ages']=[[round(c.get('laser_clock_age',-100.),4),round(c.get('laser_local_age',-100.),4)] for c in cases]
                d[key]['remote_rig']=[c['remote_rig']for c in cases]
                d[key]['max_pitch_delta']=round(max(abs(r['aim_pitch']-[25,-30,40,-15,-15,-15][r['phase']]) for r in cases),4)
    return d
report={q.name:summarize(q) for q in sorted(W.glob('Net_*')) if q.is_dir()}
for q in sorted(W.glob('Additional_*')):
    if not (q/'PistolAmmo.json').exists():continue
    a=read(q/'PistolAmmo.json')
    report[q.name]=dict(ammo=len(a['checks']),ammo_fails=a['failures'],not_applicable=a['not_applicable'])
    if (q/'rifle_reload_3p_audit.json').exists():
        b=read(q/'rifle_reload_3p_audit.json')
        report[q.name].update(reloads=b['total_cases'],maxima={k:max(s[k]for s in b['cases'])for k in b['cases'][0]if k.startswith('peak_')and type(b['cases'][0][k])in (float,int)})
save(W/'network_summary.json',report)
print([(k,v.get('host',{}).get('passed'),v.get('client',{}).get('max_pitch_delta'))for k,v in report.items()])
