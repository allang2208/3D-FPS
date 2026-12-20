"""Encode the 299 exact local keys against DW715_inspect for the four private profiles."""
from motion import *
import hashlib,shutil
def digest(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def build():
    data=json.loads((D/'inputs.json').read_text())
    base=data['inspect'];times=[x['time'] for x in base['samples']]
    frm=np.diag([1.,-1.,1.,1.])
    revision={'clip':base['asset'],'samples':len(times),'duration':times[-1],'families':{},'runtime_tested':False}
    bundle=art/'Tracks';bundle.mkdir(parents=True,exist_ok=True)
    batch.mkdir(parents=True,exist_ok=True)
    for f in families:
        p,t=create(f)
        previous=F/'Profiles'/(f+'.json')
        saved=P/'Content/Weapons/RSH12/Foregrips20261004/Profiles'/('DA_RSH12_'+f+'.uasset')
        entry=next(e for e in json.loads(previous.read_text())['clips'] if e['kind']=='inspect')
        tracks={};transforms=frm@local(p)@frm
        for j in chain:
            n=ns[j]
            src=np.array([smp['local'][n] for smp in base['samples']])
            mat=transforms[:,j]
            q=(Q.from_matrix(rot(mat))*Q.from_quat(src[:,3:7]).inv()).as_quat()
            if q[0,3]<0:q[0]*=-1
            q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0,-1.,1.))[:,None]
            v=np.concatenate([pos(mat)-src[:,:3],q,np.zeros_like(src[:,:3])],axis=1)
            tracks[n]=dict(bone=n,times=times,values=v.ravel().tolist())
        file=bundle/(f+'.json')
        file.write_text(json.dumps(dict(base=entry['base'],duration=entry['duration'],tracks=list(tracks.values())),separators=(',',':')),encoding='utf8')
        np.savez(D/('take_'+f+'.npz'),p=p,t=t)
        # A local editable copy of the sparse curves for future regenerations.
        shutil.copy2(D/(f+'_offsets.npz'),bundle/(f+'_clearance.npz'))
        revision['families'][f]=dict(input_path=previous.relative_to(P).as_posix(),source_sha=digest(previous),package_sha=digest(saved),track_sha=digest(file),keys=len(tracks))
        print('TRACKS',f,len(tracks),len(t),entry['base'])
    (art/'authoring.json').write_text(json.dumps(revision,indent=2))
if __name__=='__main__':build()
