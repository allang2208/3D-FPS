"""Promote the approved four pairs without altering the owner's preview mix."""
from pathlib import Path
import json,hashlib,os,shutil,soundfile as sf
T=Path(__file__).resolve().parent
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
S=base/'SourceAssets/Weapons'/T.parent.name/T.name
D=S/'FinalMasters'
D.mkdir(parents=True,exist_ok=True)
source=json.loads((S/'provenance.json').read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Shots_R1'
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
waves=[]
for group in ('Open','Suppressed'):
    for num in range(1,5):
        src=S/'Candidates'/f'S12K_R1_{group}_{num:02d}.wav'
        h=source['files'][src.name]['sha256']
        if digest(src)!=h:raise RuntimeError('Candidate changed: '+src.name)
        stereo,hz=sf.read(src,always_2d=True)
        for spatial in (False,True):
            name=f'S_S12K_{group}_{num:02d}'+('_World' if spatial else '')
            dst=D/(name+'.wav')
            if not dst.exists():
                if spatial:sf.write(dst,stereo.mean(axis=1),hz,subtype='PCM_24')
                else:shutil.copy2(src,dst)
            if not spatial and digest(dst)!=h:raise RuntimeError('Owner take mismatch')
            waves.append(dict(asset=name,ue_path=folder+'/'+name,source=src.name,source_sha256=h,
                              master_sha256=digest(dst),world=spatial,group=group,index=num,rate=hz,
                              channels=1 if spatial else 2,frames=len(stereo)))
(S/'master.json').write_text(json.dumps(dict(folder=folder,waves=waves,selection='R1 all 8 approved',
    method='Unchanged 48k stereo PCM24 for first person. Matched mono (L+R)/2 PCM24 for spatial playback.',
    provenance='provenance.json',runtime_tested=False),indent=2),'utf8')
print('S12K masters:',len(waves))
