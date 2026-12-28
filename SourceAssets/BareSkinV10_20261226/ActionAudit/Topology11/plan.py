from paths import *
import subprocess
from concurrent.futures import ThreadPoolExecutor
def compile_exe(folder):
    vc=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207')
    sdk=Path('C:/Program Files (x86)/Windows Kits/10')
    env=dict(os.environ)
    env['INCLUDE']=';'.join([str(vc/'include')]+[str(sdk/'Include/10.0.26100.0'/n) for n in ['ucrt','shared','um']])
    env['LIB']=';'.join([str(vc/'lib/x64')]+[str(sdk/'Lib/10.0.26100.0'/n/'x64')for n in ['um','ucrt']])
    env['TMP']=env['TEMP']=str(folder)
    env['PATH']=str(vc/'bin/Hostx64/x64')+';'+env['PATH']
    shutil.copy2(S/'reduce.cpp',folder/'reduce.cpp')
    subprocess.run([str(vc/'bin/Hostx64/x64/cl.exe'),'/nologo','/std:c++17','/O2','/EHsc','/utf-8','/MT','reduce.cpp'],cwd=folder,env=env,check=True)
def run(batch,keys,mm,px,nd):
    folder=V/batch
    assert folder.parent==V and batch.startswith('plan')
    folder.mkdir(exist_ok=True)
    if not (folder/'reduce.exe').exists():
        tool=V/'plan4'
        if (tool/'reduce.exe').exists() and sha(tool/'reduce.cpp')==sha(S/'reduce.cpp'):
            for n in ['reduce.cpp','reduce.exe']:preserve(tool/n,folder/n)
        else:
            subprocess.run([sys.executable, '-B', '-u', str(S/'plan.py'), '--compile-only', batch], check=True)
    assert sha(folder/'reduce.cpp')==sha(S/'reduce.cpp')
    def one(name):
        assert name in names
        raw=V/'src1'/(name+'.raw')
        more=V/'src2'/(name+'.more')
        out=folder/(name+'.plan')
        assert not out.exists()
        args=[folder/'reduce.exe',raw,out,name,str(float(mm)/10),str(px),str(nd)]
        if name!='pkm':
            assert more.is_file() and sha(raw)==sha(more.with_suffix('.raw'))
            args.append(more)
        # Protect a complete ring of faces where a rigid shell meets an animated region.
        # Do not remove support triangles incident on a morph or blended-weight point.
        from survey import dt, np
        data=np.fromfile(raw,dtype=dt);v=data['c']
        mixed=(v['b']<0).any(1)
        if mixed.any():
            pinned=np.zeros(v['v'].max()+1,bool);pinned[v['v'][mixed]]=True
            v['b'][pinned[v['v']]]=-1
            locked=folder/(name+'.pinned')
            data.tofile(locked)
            args[1]=locked
        print('start',name,'support',int(mixed.sum()),flush=True)
        with (folder/(name+'.log')).open('w')as f:subprocess.run(args,cwd=folder,check=True,stdout=f)
        save(folder/(name+'.json'),dict(raw=sha(raw),plan=sha(out),settings=[mm,px,nd],source=sha(folder/'reduce.cpp')))
        print(name,(folder/(name+'.log')).read_text().splitlines()[-2],flush=True)
    with ThreadPoolExecutor(max_workers=2)as pool:list(pool.map(one,keys.split(',')))
if __name__=='__main__':
    if sys.argv[1:2] == ['--compile-only']:
        import re
        if len(sys.argv) != 3 or not re.fullmatch(r'plan[a-zA-Z0-9_]*', sys.argv[2]):
            raise ValueError('Invalid local plan folder')
        sys.path.insert(0,str(P/'Tools/Build'))
        from fps_queue import run_queued
        run_queued("Native",__file__,required_mb=4096)
        folder=V/sys.argv[2]
        if not (folder/'reduce.exe').exists():
            compile_exe(folder)
        if sha(folder/'reduce.cpp') != sha(S/'reduce.cpp'):
            raise RuntimeError('Reducer changed during preparation')
    else:
        run(*sys.argv[1:])
