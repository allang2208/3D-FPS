from corpus import *
import shutil,subprocess,csv
def build(name):
    out=V/('runtime_'+name);out.mkdir(exist_ok=True)
    h=V/(name+'.h')if name!='original'else V/'Before/FPSArmSurfaceSolve.h'
    shutil.copy2(h,out/'surface.h');shutil.copy2(Path(__file__).with_name('runtime.cpp'),out/'runtime.cpp')
    (out/'cc.cmd').write_text('@echo off\ncall "C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Auxiliary/Build/vcvars64.bat" >nul\ncl /nologo /std:c++17 /O2 /EHsc /fp:precise runtime.cpp /Fe:runtime.exe\n')
    subprocess.run([str(out/'cc.cmd')],cwd=out,check=True);return out
def replay(tag,session,compiled=None):
    out=compiled or build(tag);root=D/'Live/Official'/session
    traces=list(root.glob('*/*.rig'))
    assert traces
    cfg=V/tag/'packets.json'
    manifest={r.get('file',''):r for r in load(cfg if cfg.exists()else D/'packets.json')}
    def job(p):
        f=p.stem+'.bin';packet=P/'Content/ColdSteelData/FirstPersonArms/V10'/f
        rec=manifest[f]
        if (V/tag/'packets'/f).exists():packet=V/tag/'packets'/f
        if not cfg.exists() and sha(packet)!=rec['sha256']:packet=D/'packets'/f
        assert sha(packet)==rec['sha256']
        dest=out/(session+'_'+p.parent.name+'_'+rec['key']+'.csv')
        subprocess.run([out/'runtime.exe',packet,p,dest],check=True)
        rows=list(csv.DictReader(dest.open()))
        if not rows:return None
        return dict(file=p.as_posix(),mesh=rec['key'],role=p.parent.name,poses=len(rows),time=np.median([float(r['us'])for r in rows]),
              worst=max(float(r['mm'])for r in rows),peak=max(int(r['after'])for r in rows),regressions=sum(int(r['after'])>int(r['before'])for r in rows),**{k:sum(int(r[k])for r in rows)for k in ['before','after','wrist','immobile']})
    with ThreadPoolExecutor(5)as pool:ans=[r for r in pool.map(job,traces)if r]
    save(out/(session+'.json'),ans)
    print(tag,len(ans),[sum(r[k]for r in ans)for k in ['poses','before','after','wrist','immobile','regressions']])
    for r in sorted(ans,key=lambda r:-r['worst'])[:8]:print(r['mesh'],r['after'],r['wrist'],r['peak'],r['worst'],r['time'])
if __name__=='__main__':
    for tag in sys.argv[2:]:replay(tag,sys.argv[1])
