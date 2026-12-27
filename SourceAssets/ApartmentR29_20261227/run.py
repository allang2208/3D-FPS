"""One isolated working map only. Keep historical hashes and matched shots, never clone the map per pass."""
from pathlib import Path
import sys,importlib,os,gc,time,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kit import *
from shoot import record
guard(u)
def unload():
    u.EditorLoadingAndSavingUtils.load_map('/Engine/Maps/Entry')
    gc.collect()
    u.SystemLibrary.collect_garbage()
def main():
    n=int(os.environ['AP29_PASS'][4:])
    while n<10:
        name='pass%02d'%n
        print('AP29 READY',name,flush=True)
        folder=base/name
        folder.mkdir(exist_ok=True)
        request=r/(name+'.json')
        end=time.monotonic()+1350
        while not request.exists():
            if time.monotonic()>end:return
            time.sleep(2)
        cfg=read(request)
        if cfg.get('stop'):return
        while True:
            try:
                if (folder/'done.json').exists():raise RuntimeError('Existing job')
                prev=read(base/('pass%02d'%(n-1))/'saved.json')['sha']if n else read(base/'baseline.json')['sha256']
                if not (folder/'saved.json').exists() and prev!=sha(host/scene):raise RuntimeError('Concurrent modification')
                for key in ['street','glazing','surfaces','measure','readback','audit',name]:
                    sys.modules.pop(key,None)
                importlib.invalidate_caches()
                mod=importlib.import_module(name)
                if n==0:
                    import ctypes,struct
                    status=ctypes.create_string_buffer(64)
                    struct.pack_into('<I',status,0,64)
                    while ctypes.windll.kernel32.GlobalMemoryStatusEx(status) and struct.unpack_from('<Q',status,32)[0]<28*1024**3:
                        print('AP29 waiting for space for the city scene',flush=True)
                        if time.monotonic()>end:raise RuntimeError('Deferred load')
                        time.sleep(12)
                w=get_world()
                if not (folder/'saved.json').exists():
                    data=mod.apply(w,{a.get_actor_label():a for a in actors(w)})
                    if n:save_level(w)
                    write(folder/'saved.json',dict(sha=sha(host/scene),original=prev,edit=data))
                    print('AP29 SAVED',name,flush=True)
                    if n:
                        del w
                        unload()
                        w=get_world()
                if read(folder/'saved.json')['sha']!=sha(host/scene):raise RuntimeError('Host mismatch')
                if hasattr(mod,'after_load'):mod.after_load(w)
                record(w,reviews/name,cfg['shots'])
                write(folder/'done.json',dict(sha=sha(host/scene),shots=read(reviews/name/'shots.json')))
                print('AP29 CAPTURED',name,len(cfg['shots']),flush=True)
                del w
                break
            except Exception:
                msg=traceback.format_exc()
                write(folder/'issue.json',dict(trace=msg))
                print('AP29 PAUSED',name,msg[-520:],flush=True)
                token=folder/'retry.txt'
                stamp=token.stat().st_mtime_ns if token.is_file() else 0
                for _ in range(420):
                    if token.is_file() and token.stat().st_mtime_ns!=stamp:break
                    time.sleep(2)
                else:raise
                unload()
        if cfg.get('close'):return
        unload()
        n+=1
main()
