"""Opt-in loopback benchmark, isolated on-disk runtime and per-process user folders."""
import argparse, csv, ctypes, hashlib, json, os, re, shutil, socket, subprocess as sp, time, uuid
from pathlib import Path

root=Path(__file__).resolve().parents[3]
batch=Path('F:/FPSGAMEData/ArtProduction/BallisticTracerCapsule/TurretFlightStress-20261228')
outroot=Path('F:/FPSGAMEData/ArtReviews/BallisticTracerCapsule/TurretFlightStress-20261228')
ap=argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('mode',choices=['wire','listenwire','dedicated','listen','both','solo'])
ap.add_argument('--levels',default='0,1,8,24,48,96')
ap.add_argument('--seconds',type=float,default=6)
ap.add_argument('--linger',type=float,default=0,help='Optional process-only tracer lifetime override for pool saturation')
ap.add_argument('--moving',action='store_true')
ap.add_argument('--far',action='store_true',help='Move the viewer 72 m to the side to check distance sampling')
ap.add_argument('--capture',action='store_true')
ap.add_argument('--no-path',action='store_true')
ap.add_argument('--probes',default='',help='Per-stage: 0 normal, 1 no path, 2 no flash/smoke, 3 neither, 4 no turret shadow, 5 hide gun (4 and 5 are listen-only)')
ap.add_argument('--width',type=int,default=1920)
ap.add_argument('--height',type=int,default=1080)
ap.add_argument('--weapon',default='ue_m249')
ap.add_argument('--listen-rate',type=int,default=0,help='Temporary diagnostic override for GameNetworkManager in the test process')
ap.add_argument('--wait-gpu',type=int,default=0)
ap.add_argument('--engine',default='E:/Program Files (x86)/UE_5.8')
opt=ap.parse_args()
# Stage the DLL and launch the server and clients in the same window.
import sys
sys.path.insert(0, str(root / 'Tools' / 'Build'))
from fps_queue import run_queued
assert re.fullmatch(r'[A-Za-z0-9_-]+',opt.name) and re.fullmatch(r'[0-9,]+',opt.levels)
assert not opt.probes or (re.fullmatch(r'[0-5](,[0-5])*',opt.probes) and len(opt.probes.split(','))==len(opt.levels.split(',')))
if any(p in ('4','5') for p in opt.probes.split(',')):
    assert opt.mode=='listen' and all(p not in ('4','5') for p in opt.probes.split(',')[:-1]), 'Scene exclusion requires the final listen stage'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hidden(*args,**kw):
    return sp.Popen(*args,creationflags=sp.CREATE_NO_WINDOW,**kw)
def gpu():
    try:
        return hidden(['nvidia-smi','--query-gpu=name,driver_version,memory.used,utilization.gpu,power.draw,temperature.gpu','--format=csv,noheader,nounits'],stdout=sp.PIPE,stderr=sp.DEVNULL,text=True).communicate(timeout=10)[0].strip()
    except Exception:return ''
def ue_pids():
    # Sample process IDs only. Other UE workloads can change the GPU cost by an order of magnitude.
    try:
        raw=hidden(['tasklist','/FI','IMAGENAME eq UnrealEditor*','/FO','CSV','/NH'],stdout=sp.PIPE,stderr=sp.DEVNULL).communicate(timeout=8)[0]
        return {int(x) for x in re.findall(rb'"UnrealEditor[^"]*","(\d+)"',raw,re.I)}
    except Exception:return set()
if opt.wait_gpu:
    until=time.time()+opt.wait_gpu
    while True:
        g=gpu().split(',')
        if (len(g)<4 or (float(g[2])<5100 and float(g[3])<45)) and not ue_pids():break
        if os.environ.get('FPSGAME_QUEUE_BATCH') or time.time()>until:raise RuntimeError('GPU busy before measurement')
        time.sleep(6)
# Only the external GPU wait happens before admission. Recheck on entry.
run_queued('Review', __file__)
run=outroot/(opt.name+'-'+time.strftime('%H%M%S'))
run.mkdir(parents=True)
print('RUN',run,flush=True)
sha0=sha(root/'Binaries/Win64/UnrealEditor-FPSGAME.dll')
config_key=hashlib.sha256(b''.join(p.read_bytes() for p in sorted((root/'Config').glob('*.ini')))).hexdigest()
host=batch/(sha0[:12]+'-'+config_key[:8])/'FPSGAME'
def stage():
    if (host/'ready').exists():return
    (host/'Binaries/Win64').mkdir(parents=True,exist_ok=True)
    shutil.copy2(root/'FPSGAME.uproject',host/'FPSGAME.uproject')
    shutil.copytree(root/'Config',host/'Config',dirs_exist_ok=True)
    for f in (root/'Binaries/Win64').iterdir():
        if f.suffix in ['.dll','.modules','.target']:shutil.copy2(f,host/'Binaries/Win64'/f.name)
    for part in ['Content','Source','Shaders','Plugins']:
        src=root/part
        if not src.exists() or (host/part).exists():continue
        # Directory junctions are read-only inputs for these game processes.
        import _winapi
        _winapi.CreateJunction(str(src.resolve()),str(host/part))
    assert sha(host/'Binaries/Win64/UnrealEditor-FPSGAME.dll')==sha0
    (host/'ready').write_text(sha0)
stage()
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
    s.bind(('127.0.0.1',0));port=s.getsockname()[1]
ue=Path(opt.engine)/'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
def launch(who):
    user=host.parent/('profile_'+who)
    if not (user/'Intermediate').exists():
        (user/'Intermediate').mkdir(parents=True)
        src=root/'Intermediate'
        if (src/'CachedAssetRegistry').exists():
            shutil.copytree(src/'CachedAssetRegistry',user/'Intermediate/CachedAssetRegistry')
        if (src/'CachedAssetRegistryDiscovery.bin').exists():
            shutil.copy2(src/'CachedAssetRegistryDiscovery.bin',user/'Intermediate')
    client=who=='client'
    server=not client and opt.mode in ['wire','dedicated']
    render=(client and opt.mode in ['dedicated','both']) or (not client and opt.mode in ['listen','solo','both'])
    endpoint='127.0.0.1:'+str(port) if client else '/Engine/Maps/Entry?game=/Script/FPSGAME.TurretFlightBenchMode'
    if not client and opt.mode in ['listen','listenwire','both']: endpoint+='?listen'
    args=[str(ue),str(host/'FPSGAME.uproject'),endpoint,'-server' if server else '-game',
        '-MULTIHOME=127.0.0.1','-port='+str(0 if client else port),'-TurretFlightBench','-PulseBenchDir='+str(run),
        '-PulseLevels='+opt.levels,'-PulseSeconds='+str(opt.seconds),'-PulseWeapon='+opt.weapon,
        '-NoLoadingScreen','-SkipStartupMenu','-unattended','-NoLiveCoding','-NoSplash','-nosound','-NoSteam','-nop4',
        '-NoSaveConfig','-NoAutoSave','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-NoCrashDialog',
        '-Multiprocess','-NoVSync','-CoreLimit='+('8' if render else '4'),
        '-abslog='+str(run/(who+'.log')),'-ColdSteelProfile=SkillNetworkAudit_Turret_'+uuid.uuid4().hex,
        '-UserDir='+str(user),'-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
        '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT']
    if render:
        args+=['-d3d12','-RenderOffscreen','-windowed','-ForceRes','-ResX='+str(opt.width),'-ResY='+str(opt.height),
               '-ExecCmds=t.MaxFPS 0,r.VSync 0,r.ScreenPercentage 100,r.DynamicRes.OperationMode 0,t.IdleWhenNotForeground 0']
    else:args+=['-nullrhi','-NoShaderCompile','-ExecCmds=t.MaxFPS 60,t.IdleWhenNotForeground 0']
    if 0<opt.linger<=2:args[-1]+=',fps.Tracer.LingerSeconds '+str(opt.linger)
    if opt.moving:args+=['-PulseMoving']
    if opt.far:args+=['-PulseFar']
    if opt.no_path:args+=['-PulseNoPath']
    if opt.listen_rate and not client and not server:
        args+=['-ini:Game:[/Script/Engine.GameNetworkManager]:TotalNetBandwidth='+str(4*opt.listen_rate)+
               ',[/Script/Engine.GameNetworkManager]:MaxDynamicBandwidth='+str(opt.listen_rate)]
    if opt.probes:args+=['-PulseProbes='+opt.probes]
    if opt.capture and render:args+=['-PulseCapture']
    (run/(who+'-argv.json')).write_text(json.dumps(args,ensure_ascii=False,indent=2),encoding='utf8')
    with (run/(who+'.out')).open('wb') as stream:
        return hidden(args,stdout=stream,stderr=stream)
def log(who):
    p=run/(who+'.log')
    return p.read_text(encoding='utf8',errors='replace') if p.exists() else ''
def latest(s):
    return [l for l in s.splitlines() if 'PULSE_BENCH' in l or ': Error:' in l or 'NetworkFailure' in l][-6:]
metadata={'options':vars(opt),'port':port,'dll':sha0,'config':config_key,'host_path':str(host),'gpu_before':gpu()}
(run/'run.json').write_text(json.dumps(metadata,indent=2))
def cpu_ms(p):
    times=(ctypes.c_ulonglong*4)()
    if not ctypes.windll.kernel32.GetProcessTimes(ctypes.c_void_p(int(p._handle)),*[ctypes.byref(times,i*8) for i in range(4)]):
        return 0
    return (times[2]+times[3])/10000
ps={}
try:
    ps['host']=launch('host')
    start=time.monotonic(); laststage=-1; old=''
    with (run/'load.csv').open('w',newline='') as f,(run/'cpu.csv').open('w',newline='') as cpu:
        cpu.write('t,host,client\n')
        while time.monotonic()-start<370:
            state=log('host')
            if 'PULSE_BENCH_HOST_READY' in state and 'client' not in ps and opt.mode!='solo':
                print('UDP server ready',port,flush=True)
                ps['client']=launch('client')
            stage=re.findall(r'PULSE_BENCH_STAGE (\d+) towers=(\d+)',state)
            if stage and laststage!=int(stage[-1][0]):
                laststage=int(stage[-1][0]);print('Stage',stage[-1],flush=True)
                if opt.capture and laststage==min(3,len(opt.levels.split(','))-1):
                    for who in ps:(run/(who+'.capture')).touch()
            if any(p.poll()!=None and not (run/(who+'.done')).exists() for who,p in ps.items()):break
            if ps['host'].poll()!=None and 'client' in ps and not (run/'client.done').exists():break
            if all(p.poll()!=None for p in ps.values()):break
            if 'PULSE_BENCH_STATS_INVALID' in state or 'PULSE_BENCH_SPAWN_FAILED' in state:break
            others=ue_pids()-{p.pid for p in ps.values()}
            f.write(f'{time.perf_counter()},{laststage},'+gpu()+','+' '.join(map(str,sorted(others)))+'\n');f.flush()
            for _ in range(6):
                cpu.write(f"{time.perf_counter()+16777216},{cpu_ms(ps['host'])},{cpu_ms(ps['client']) if 'client' in ps else 0}\n")
                time.sleep(.2)
            cpu.flush()
finally:
    for who,p in ps.items():
        try:p.wait(timeout=24)
        except sp.TimeoutExpired:
            p.terminate();p.wait(timeout=30)
        print(who,p.returncode,*latest(log(who)),sep='\n',flush=True)
    (run/'exit.json').write_text(json.dumps({k:p.returncode for k,p in ps.items()}))
if not (run/'stages.csv').exists() or not all((run/(who+'.done')).exists() for who in ps):raise SystemExit(2)
