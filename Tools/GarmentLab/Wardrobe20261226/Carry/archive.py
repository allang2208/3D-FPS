"""Store the actual deformations and pattern sources, independent of temporary UE build files."""
from binding import *
import shutil,zipfile
assets=author/'Cloth'
def source_pack():
    spec=aliases()
    raw={}
    for r in spec:
        if not r['file']:continue
        f=Path(r['file'])
        for p,s in [(f,r['patch'])]+([(Path(str(f)+'.split'),r['split'])] if r.get('split') else []):
            if not p.resolve().is_relative_to(cache.resolve())or sha(p)!=s:raise ValueError(p)
            raw[p.relative_to(cache).as_posix()]=s
    name='CarryDeltas_'+hashlib.sha256(json.dumps(raw,sort_keys=True).encode()).hexdigest()[:12]+'.zip'
    final=assets/name
    if not final.exists():
        tmp=final.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3)as z:
            for item in raw:z.write(cache/item,item)
            z.writestr('manifest.json',json.dumps(raw,indent=2))
        with zipfile.ZipFile(tmp)as z:
            for item in raw:
                if hashlib.sha256(z.read(item)).hexdigest()!=raw[item]:raise RuntimeError(item)
        tmp.replace(final)
    inputs={}
    for item in [cache/'Cloth',cache/'Poses',cache/'TorsoR2/Before',cache/'R2Harness']:
        for f in item.rglob('*'):
            if not f.is_file():continue
            dst=assets/'Sources'/f.relative_to(cache)
            if dst.exists()and sha(f)!=sha(dst):
                if item!=cache/'Poses':raise RuntimeError('Source revision changed '+str(dst))
                # Retain both pose reads. Different animation decompression can reverse quaternion signs.
                from scipy.spatial.transform import Rotation
                import numpy as np
                a,b=read(f),read(dst)
                if set(a)!=set(b):raise RuntimeError('pose joint set')
                pt=[];angle=[]
                for k,x in a.items():
                    pt.append(float(np.linalg.norm(np.asarray(x[:3])-b[k][:3])))
                    angle.append(float(np.rad2deg((Rotation.from_quat(x[3:7])*Rotation.from_quat(b[k][3:7]).inv()).magnitude())))
                if max(pt)>.015 or max(angle)>.12:raise RuntimeError(('material pose change',max(pt),max(angle)))
                inputs[dst.relative_to(assets).as_posix()]=sha(dst)
                dst=assets/'Sources/Measured'/f.name
                save(dst.with_suffix('.diff.json'),dict(position_cm=max(pt),degrees=max(angle),joints=len(pt)))
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.exists():shutil.copyfile(f,dst)
            inputs[dst.relative_to(assets).as_posix()]=sha(dst)
    save(assets/'source.json',dict(file=name,sha256=sha(final),files=len(raw),bytes=final.stat().st_size,sources=inputs))
    print(len(raw),'patches',len(inputs),'sources',final.stat().st_size,'bytes')
def restore():
    receipt=read(assets/'source.json')
    archive=assets/receipt['file']
    if sha(archive)!=receipt['sha256']:raise ValueError('archive changed')
    with zipfile.ZipFile(archive) as z:
        for name,digest in json.loads(z.read('manifest.json')).items():
            dest=cache/name
            if not dest.resolve().is_relative_to(cache.resolve()):raise ValueError(dest)
            if dest.exists():
                if sha(dest)!=digest:raise RuntimeError('preserve different edit '+name)
                continue
            value=z.read(name)
            if hashlib.sha256(value).hexdigest()!=digest:raise ValueError(name)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb')as out:out.write(value)
if __name__=='__main__':
    if 'restore' in sys.argv:restore()
    else:source_pack()
