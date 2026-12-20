"""Promote the two existing S12K packages and their private RD-01 resources."""
from seed import *
import sys,os,uuid,time
game=P/'Content'
stage=Z/'Stage'
record=Z/'published.json'
archive=Z/'release.json'
before=Z/'Before'/'Content'
if game.resolve()!=Path('F:/FPSGAMEData/Content') or Z.resolve()!=Z:raise RuntimeError('Production root changed')
allowed={optic,seat}
allowed.update(base+'/Materials/M_S12K_RD01_'+k for k in ('Housing','Optics','Lens','Reticle'))
for group in ['Housing','Optics']:
    channels=['BaseColor','NormalDX','ORM']+(['Emissive'] if group=='Optics' else [])
    allowed.update(base+'/Textures/T_RD01_'+group+'_'+k+'_4K' for k in channels)
def frozen(src,dst):
    if not dst.resolve().is_relative_to(Z):raise ValueError(str(dst))
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():shutil.copy2(src,dst)
    if sha(dst)!=sha(src):raise RuntimeError('Protected archive differs '+str(dst))
def archive_stage():
    indata=read(Y/'seed.json')
    build=read(Y/'saved.json')
    if set(build['packages'])!=allowed or 'RD01 complete ' not in (Y/'build.log').read_text('utf8',errors='replace'):raise RuntimeError('Missing save record')
    for pkg in [seat,optic]:
        f=game/rel(pkg)
        if sha(f)!=indata['source'][pkg]:raise RuntimeError('Live asset changed before publication '+pkg)
        frozen(f,before/rel(pkg))
    for j in range(3):
        name='stock_picatinny_%d.npz'%j
        frozen(Y.parent/'Model_R2'/name,Z/'Source'/name)
    frozen(Y/'seat.raw',Z/'Source'/'seat.raw')
    frozen(src/'RD01_manifest.json',Z/'Source'/'RD01_manifest.json')
    for file in ['seed.json','original.json','geometry.json','saved.json','build.log']:
        frozen(Y/file,Z/'Release'/file)
    frozen(host/'S12RDOne.uproject',stage/'S12RDOne.uproject')
    for pkg in set(indata['source'])|allowed:
        frozen(host/'Content'/rel(pkg),stage/'Content'/rel(pkg))
    files={}
    for pkg in build['packages']:
        f=stage/'Content'/rel(pkg)
        files[pkg]=dict(before=indata['source'].get(pkg),after=sha(f),bytes=f.stat().st_size)
    meta=dict(task='S12K RD-01 Game R3',weapon='ue_saiga12k',variant='panoramic_red_dot',packages=files,content=str(game),
              target=str(game.resolve()),recipe=str(X),host=str(stage),source=str(src),rollback=str(before),authoring=build,
              prior=read(Y/'original.json'),gameplay_tested=False,multiplayer_tested=False)
    save(archive,meta)
    print('S12K_RD01_ARCHIVE',len(files),sum(f['bytes'] for f in files.values()),'bytes')
def transfer(restore):
    meta=read(archive)
    if set(meta['packages'])!=allowed:raise ValueError('Package scope changed')
    transfers=[]
    for k in sorted(allowed,key=lambda k:(k==optic,k==seat,'/Materials/' in k,k)):
        row=meta['packages'][k]
        if restore and row['before'] is None:continue
        dst=game/rel(k)
        if not dst.resolve().is_relative_to(game.resolve()):raise ValueError(k)
        src=stage/'Content'/rel(k)
        prev=before/rel(k)
        current=row['before'];wanted=row['after']
        if restore:src,prev,current,wanted=prev,src,wanted,current
        if sha(src)!=wanted or current and sha(prev)!=current:raise RuntimeError('Wrong archive '+k)
        live=sha(dst) if dst.exists() else None
        if live==wanted:continue
        if live!=current:raise RuntimeError('Preserved parallel update '+k)
        transfers.append((dst,src,current,wanted,prev))
    temps=[];done=[]
    try:
        for dst,src,current,wanted,prev in transfers:
            dst.parent.mkdir(exist_ok=True,parents=True)
            tmp=dst.with_suffix('.rd01-'+uuid.uuid4().hex+'.tmp')
            temps.append(tmp)
            shutil.copy2(src,tmp)
            if sha(tmp)!=wanted:raise RuntimeError('Staging error '+str(dst))
        for task,tmp in zip(transfers,temps):
            dst,src,current,wanted,prev=task
            if (sha(dst) if dst.exists() else None)!=current:raise RuntimeError('Concurrent change '+str(dst))
            if current is None:os.rename(tmp,dst)
            else:os.replace(tmp,dst)
            done.append(task)
        meta.update(applied='legacy' if restore else 'RD-01',time=time.strftime('%Y-%m-%d %H:%M:%S'),transferred=len(done))
        save(Z/'restored.json' if restore else record,meta)
        print('S12K_RD01_PUBLISHED',meta['applied'],len(done),'packages',str(Z))
    except Exception:
        # Restore only the original two live meshes. Keep new private assets for a retry.
        for dst,src,current,wanted,prev in reversed(done):
            if current and sha(dst)==wanted:
                tmp=dst.with_suffix('.rd01-recover-'+uuid.uuid4().hex+'.tmp')
                shutil.copy2(prev,tmp);os.replace(tmp,dst)
        raise
    finally:
        for tmp in temps:
            if tmp.is_file():tmp.unlink()
if sys.argv[1:]==['--archive']:archive_stage()
elif sys.argv[1:] in ([],['--restore']):transfer(bool(sys.argv[1:]))
else:raise ValueError('Unknown mode')
