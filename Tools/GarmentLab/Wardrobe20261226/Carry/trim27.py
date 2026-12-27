"""Matched relief along the two lower breastplate straps. Use the original post-import vertex order."""
from web27 import *
version='Contact27_GuardEdge'
def relieve(row):
    donor=row['source']
    offsets=np.fromfile(row['file'],'f').reshape(-1,3)
    i=0
    for level,z in enumerate(unpack(key(donor))[1]):
        m=red(donor,level)
        n=len(z['v'])
        delta=offsets[i:i+n];i+=n
        v=z['v']+delta
        x,y,h=v.T
        # Leave the front clasp, suspended relic, pad compression and painted gravity weights intact.
        centre=smooth((np.abs(x)-2.75)/4.)
        zone=smooth((h-94.)/5.)*smooth((108.-h)/4.)*smooth((y+.2)/5.)*(1.-smooth(m/.5))
        w=.65 if row['sex']=='Jason'else .90
        extra=w*zone*centre
        delta[:,:2]+=norm(v[:,:2])*extra[:,None]
    assert len(offsets)==i
    path=sources/version/(row['id']+'.corners')
    path.parent.mkdir(exist_ok=True,parents=True)
    offsets.tofile(path)
    shutil.copyfile(row['file']+'.skin',str(path)+'.skin')
    assert sha(Path(str(path)+'.skin'))==row['weights']
    return dict(row,dest=row['dest'].replace('Contact27_WebFinal',version),file=str(path),patch=sha(path),edge_cm=w)
if __name__=='__main__':
    rows=read(stage/'Contact27_WebFinal/garments.json')
    changed=[relieve(r)for r in rows if 'priestess_guard'in r['sets'] and r['item']in (bags[1],bags[2],*bags[4:])]
    assert len(changed)==10
    save(stage/version/'garments.json',changed)
    print('CARRY_GUARD_EDGE',len(changed))
