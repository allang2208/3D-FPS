"""Headless UE listen host, loopback client and a new client process for rejoin."""
import os,time,subprocess,socket,uuid,json,sys
from pathlib import Path
t=Path(__file__).resolve().parent
w=t.parents[2]/'Work'/t.name
z=Path('F:/FPSGAMEData/ArtProduction')/t.name
project=z/'Net/FPSGAME/FPSGAME.uproject'
ue='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
args=[ue,str(project)]
flags=['-unattended','-NoLiveCoding','-nop4','-NoSplash','-NoSound','-nullrhi','-NoShaderCompile','-NoAutoSave','-NoSaveConfig','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-Multiprocess','-NoSteam','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT']
folder=w/(('Additional_' if '--more' in sys.argv else 'Net_')+time.strftime('%H%M%S'))
folder.mkdir()
(w/('latest_extra.txt' if '--more' in sys.argv else 'latest_net.txt')).write_text(str(folder),'utf8')
def launch(name,parm):
    from hotload import cache
    cache(folder/(name+'User'),t.parents[2])
    args1=args+parm+flags+['-abslog='+str(folder/(name+'.log')),'-ColdSteelProfile=Audit_'+uuid.uuid4().hex,'-UserDir='+str(folder/(name+'User'))]
    with (folder/(name+'.out')).open('wb') as fh:
        return subprocess.Popen(args1,stdout=fh,stderr=fh,creationflags=subprocess.CREATE_NO_WINDOW)
def finish(p,secs):
    try:return p.wait(timeout=secs)
    except subprocess.TimeoutExpired:
        p.terminate();p.wait(timeout=15);return 'timeout'
def log(name):
    a=folder/(name+'.log')
    return a.read_text('utf8',errors='replace') if a.is_file() else ''
def waitfor(p,tag,secs):
    until=time.monotonic()+secs
    while time.monotonic()<until and p.poll() is None:
        if tag in log('host'):return True
        time.sleep(1.5)
    return tag in log('host')
def commandlet():
    p=launch('net_after',['-run=ShotgunAttachmentAudit','-Saiga12KNetwork','-Output='+str(folder/'net_after.json')])
    print('network fixture',finish(p,340),flush=True)
def network():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM)as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    def run(key):
        endpoint='/Engine/Maps/Entry?game=/Script/FPSGAME.ShotgunWireAuditGameMode?listen' if key=='host' else '127.0.0.1:'+str(port)
        return launch(key,[endpoint,'-game','-ShotgunWireAudit','-M870PresentationWire','-Saiga12K','-MULTIHOME=127.0.0.1','-port='+str(port if key=='host' else 0),'-NoLoadingScreen','-ExecCmds=t.MaxFPS 60','-ShotgunWireOutput='+str(folder/(key+'.json'))])
    server=run('host')
    try:
        if not waitfor(server,'SHOTGUN_WIRE_HOST_READY',180):raise RuntimeError('Host did not start')
        print('Loopback ready',port,flush=True)
        for key in ('client','rejoin'):
            p=run(key)
            rc=finish(p,200)
            print(key,rc,flush=True)
            if key=='client' and not waitfor(server,'M870_PRESENTATION_REJOIN_READY',25):raise RuntimeError('Rejoin not ready')
        print('listen',finish(server,35),flush=True)
    finally:
        if server.poll() is None:server.terminate();server.wait(timeout=15)
def supplement():
    for tag,args in [('PistolAmmo',[]),('RifleReload3P',['-CaseFilter=ue_saiga12k','-Body=jason','-NoRender','-IncludeEmpty','-OutDir='+str(folder)])]:
        p=launch(tag,['-run=ShotgunAttachmentAudit','-'+tag,'-Output='+str(folder/(tag+'.json'))]+args)
        print(tag,finish(p,330),flush=True)
if __name__=='__main__':
    print(folder,flush=True)
    if '--more' in sys.argv:supplement()
    else:
        if '--udp' not in sys.argv:commandlet()
        if '--codec' not in sys.argv:network()
