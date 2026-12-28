"""Local-only, isolated profiles. Run under Tools/Build/Invoke-QueuedTask.ps1 in Review mode."""
from pathlib import Path
import subprocess,sys,os,json,time,uuid,socket,hashlib
here=Path(__file__).resolve().parent
project=here.parents[3]
out=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
if not os.getenv("FPSGAME_QUEUE_BATCH"):raise RuntimeError('Use the project queue')
run=out/sys.argv[1]
run.mkdir(exist_ok=False,parents=True)
work=project/'Work'/here.parent.name/here.name/run.name
exe=Path(os.getenv('UE58_ROOT','E:/Program Files (x86)/UE_5.8'))/'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
dll=project/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
# Never run the stock pistol fixture and count it as Ferro coverage if a queued build failed.
binary=dll.read_bytes()
if not all(word.encode('utf-16-le') in binary for word in ('FerroWire','Ferro/fit','DE50_native_contact_source','scatter_and_single_rpc')):
    raise RuntimeError('Ferro fixtures have not been linked in this editor module')
del binary
sig={'module':digest(dll),'mode':sys.argv[2],'queue':os.environ['FPSGAME_QUEUE_BATCH']}
(run/'scope.json').write_text(json.dumps(sig,indent=1),'utf8')
sys.path.insert(0,str(here.parents[1]/'WeaponSessionCloseout_20261220'))
from hotload import cache
def launch(key,args):
    user=work/key
    cache(user,project)
    opts=[str(exe),str(project/'FPSGAME.uproject')]+args+[
      '-unattended','-nop4','-nosplash','-NoLiveCoding','-NullRHI','-NoSound','-NoSteam','-NoLoadingScreen',
      '-NoShaderCompile','-NoAutoSave','-NoSaveConfig','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK',
      '-NoCrashDialog','-Multiprocess','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
      '-ColdSteelProfile=Audit_Ferro_'+uuid.uuid4().hex,'-UserDir='+str(user),'-abslog='+str(run/(key+'.log'))]
    with (run/(key+'.out')).open('wb') as output:
        return subprocess.Popen(opts,stdout=output,stderr=output,creationflags=subprocess.CREATE_NO_WINDOW)
def finish(proc,timeout):
    try:return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.terminate();proc.wait(timeout=20);return 'timeout'
def wait(host,token,limit):
    deadline=time.monotonic()+limit
    log=run/'host.log'
    while time.monotonic()<deadline and host.poll() is None:
        if log.exists() and token in log.read_text('utf8',errors='ignore'):return True
        time.sleep(.75)
    return False
def check(key,code):
    f=run/(key+'.json')
    info=json.loads(f.read_text('utf-8-sig')) if f.exists() else {}
    passed=code==0 and info.get('passed') and len(info.get('cases',info.get('checks',[])))>0
    print(key,code,'pass',bool(passed),flush=True)
    return bool(passed)
def loopback():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    def start(key):
        url='/Engine/Maps/Entry?game=/Script/FPSGAME.ShotgunWireAuditGameMode?listen' if key=='host' else '127.0.0.1:'+str(port)
        return launch(key,[url,'-game','-ShotgunWireAudit','-PistolPresentationWire','-FerroWire','-MULTIHOME=127.0.0.1',
             '-port='+str(port if key=='host' else 0),'-ExecCmds=t.MaxFPS 60','-ShotgunWireOutput='+str(run/(key+'.json'))])
    host=start('host')
    try:
        if not wait(host,'SHOTGUN_WIRE_HOST_READY',180):raise RuntimeError('No listen host')
        passed=check('client',finish(start('client'),220))
        if not wait(host,'PISTOL_WIRE_REJOIN_READY',40):raise RuntimeError('No rejoin window')
        passed=check('rejoin',finish(start('rejoin'),180)) and passed
        return check('host',finish(host,55)) and passed
    finally:
        if host.poll() is None:host.terminate();host.wait(timeout=20)
passed=True
if sys.argv[2] in ('authority','all'):
    code=finish(launch('ammo',['-run=ShotgunAttachmentAudit','-PistolAmmo','-Ferro','-Output='+str(run/'ammo.json')]),230)
    passed=check('ammo',code)
if sys.argv[2] in ('wire','all'):passed=loopback() and passed
sys.exit(0 if passed else 1)
