"""Keep the source profiles in sync with the four saved inspect rows and register recovery files."""
from motion import *
from install_tracks import apply
import hashlib,shutil
def digest(p):
    with p.open('rb') as r:return hashlib.file_digest(r,'sha256').hexdigest()
def cp(p,d):
    d.parent.mkdir(exist_ok=True,parents=True)
    if not d.exists():shutil.copy2(p,d)
def encode(p,content):
    if p.is_file() and p.read_bytes()==content:return
    tmp=p.with_name(p.name+'.inspect-release-r1')
    with tmp.open('xb') as f:f.write(content)
    os.replace(tmp,p)
def main():
    saved=json.loads((batch/'published.json').read_text(encoding='utf8'))
    if not saved.get('complete'):raise RuntimeError('UE has not completed the four profile saves')
    info=json.loads((art/'authoring.json').read_text(encoding='utf8'))
    for fam,stats in info['families'].items():
        src=P/stats['input_path']
        target=art/'Profiles'/src.name
        if target.exists() and digest(src)==digest(target):continue
        if digest(src)!=stats['source_sha']:raise RuntimeError('Newer author input '+str(src))
        cp(src,art/'Before'/src.relative_to(P))
        payload=json.dumps(apply(json.loads(src.read_text(encoding='utf8'))),separators=(',',':')).encode('utf8')
        target.parent.mkdir(exist_ok=True,parents=True)
        encode(target,payload);encode(src,payload)
    f=F/'author.py'
    raw=f.read_bytes();code=raw.decode('utf-8');n='\r\n' if '\r\n' in code else '\n'
    old="    if family=='angled':rewrite_inspect(rig,D,result)"
    if old in code:
        cp(f,art/'Before'/f.relative_to(P))
        lines=["    # Keep the single inspection release when regenerating the fitted families.",

               "    runpy.run_path(str(S.parent/'Tools/RSH12InspectRelease_20261219/install_tracks.py'))['apply'](result)"]
        if f.read_bytes()!=raw:raise RuntimeError('Author script changed')
        code=code.replace("sys.path.insert(0,str(S/'RSH12InspectArmRepair20261005'))"+n+"from inspect_support import rewrite_inspect"+n,'')
        encode(f,code.replace(old,n.join(lines)).encode('utf8'))
    cp(f,art/'After'/f.relative_to(P))
    report={}
    ix=np.where(np.isin(R['w'].argmax(1),chain))[0]
    w=R['w'][ix];j=np.flatnonzero(w.max(0));ww=w[:,j].astype('d')
    for fam in families:
        p,t=create(fam)
        angles={}
        for bone in [cl,u,l,h]+[i for i in chain if 'twist' in ns[i]]:
            rs=Q.from_matrix(rot(p[:,bone]))
            angles[ns[bone]]=float(np.max(np.rad2deg((rs[1:]*rs[:-1].inv()).magnitude())))
        plane=unit(np.array([0.,-np.tan(np.deg2rad(37.5)),1.]))
        planes=np.einsum('j,tnjk->tnk',plane,(p[:,j]@inv(rest[j]))[:,:,:3])
        zd=np.einsum('tij,ij->ti',np.matmul(planes.transpose(0,2,1),ww.T).transpose(0,2,1),np.c_[R['co'][ix],np.ones(len(ix))])-plane@np.array([.032,.01,.07])
        off=t[zd.max(axis=1)<0]
        overlaps={k:len(json.loads((D/(k+'_contacts.json')).read_text())) for k in ([fam,'tactical_vertical'] if fam=='vertical' else [fam])}
        report[fam]=dict(arm_peak_deg_step=angles,screen_exit=float(off[0]),last_out_of_view=float(off[-1]),frames_with_attachment_or_receiver_overlap=overlaps)
    (batch/'fit.json').write_text(json.dumps(report,indent=2))
    for f in T.iterdir():
        if f.suffix in ('.md','.ps1','.py'):cp(f,art/'Tools'/T.name/f.name)
    for f in ['published.json','fit.json']:cp(batch/f,art/f)
    for f in ['save.log','live.txt','fit_contacts.log','master.log','source.log']:
        if (D/f).exists():cp(D/f,batch/f)
    rec=dict(version='R1',base=info['clip'],families=report,review='60 Hz source skin and mounted foregrips, factory hip projection, no PIE',nas='pending',
        files={f.relative_to(art).as_posix():digest(f) for f in sorted(art.rglob('*'))if f.is_file() and f.name!='R1.json'})
    for d in [art,batch]:(d/'R1.json').write_text(json.dumps(rec,indent=2),encoding='utf8')
    print('RSH_RELEASE_SOURCES',len(saved['saved']),art)
if __name__=='__main__':main()
