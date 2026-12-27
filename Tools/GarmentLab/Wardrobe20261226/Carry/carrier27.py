"""Local pads at the woman's vest magazine and buckle. Do not displace sleeve or armour."""
from web27 import *
from trace import ray,hits
def edge(row,version):
    v=Path(row['file'])
    delta=np.fromfile(v,'f').reshape(-1,3)
    orig=row['source'];cur=0
    for level,mesh in enumerate(unpack(key(orig))[1]):
        d=delta[cur:cur+len(mesh['v'])];cur+=len(mesh['v'])
        xyz=mesh['v']+d
        x,y,z=xyz.T
        hold=1.-smooth(red(orig,level)/.55)
        # Raised right-hand magazine corner falls between panel vertices in the reference interval.
        web=hold*smooth((z-98)/4.)*smooth((109.-z)/3.)*smooth((y-10.)/5.)*smooth((x-4.2)/3.8)*smooth((15.-x)/4.)
        # Shoulder adjuster, including the retainer. Taper outside the fastener.
        buckle=hold*smooth((z-114.)/5.)*smooth((134.-z)/6.)*smooth((y-4.)/6.)*smooth((x-6.)/3.7)
        crown=hold*smooth((z-130.)/6.)*smooth((12.-abs(y))/8.)*smooth((x-6.)/5.)
        d[:,0]+=.27*buckle+.22*web
        d[:,1]+=.72*buckle+.88*web
        d[:,2]+=crown*(1.04 if row['item']in bags[4:]else .54)
    assert cur==len(delta)
    folder=sources/version
    folder.mkdir(exist_ok=True,parents=True)
    target=folder/v.name
    delta.tofile(target)
    shutil.copyfile(str(v)+'.skin',str(target)+'.skin')
    assert sha(Path(str(target)+'.skin'))==row['weights']
    changed={k:value for k,value in row.items()if k not in ('saved','changed')}
    return dict(changed,dest=row['dest'].replace('Contact27_WebFinal',version),file=str(target),patch=sha(target))
def design(ver):
    rows=read(stage/'saved_assets.json')
    result=[edge(r,ver)for r in rows.values() if r['kind']=='Harness'and 'heavy_tactical'in r['sets']and r['sex']=='Kaitlin']
    assert len(result)==6
    save(stage/ver/'garments.json',result)
    print('CARRY_MAGAZINE_FIX',len(result))
if __name__=='__main__':design(sys.argv[1])
