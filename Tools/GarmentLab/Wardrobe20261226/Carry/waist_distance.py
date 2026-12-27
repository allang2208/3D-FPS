"""Conform lower-resolution belt patterns to the real near waist. Protect each seated magazine."""
from binding import aliases
from spans import *
import shutil
def load_maps(r):
    band=unpack(key(r['dest']))[1]
    return [radial(l['v'],l['t'],False)for l in band]
def adjust(r,level,a,orig,d,ref,l):
    near,lower=ref[0],ref[l]
    mask=(near>3)&(lower>3)&(zgrid[:,None]>86.)&(zgrid[:,None]<112.)
    delta=np.where(mask,near-lower,np.nan)
    with np.errstate(all='ignore'):
        med=np.nanmedian(delta,axis=0)
    profile=continuous(med,1.75)
    x=a+d
    direction=norm(x[:,:2]);theta=circle(x)
    protect=np.ones(len(x))
    if r['item']==belts[1]:
        # Anchor magazine families to the new local frame. Only the continuous back needs adjustment.
        protect=smooth((-x[:,1]-.1)/3.)
    if r['item']==belts[3]:protect*=1.-orig
    shift=profile.copy()
    if r['item']==belts[2]:
        # The old male LOD2 has a smaller circumference than both higher levels.
        shift=np.clip(shift,-.3,3.5)
    else:
        shift=np.clip(shift,-3.65,.55)
    grad=at(shift,theta)*protect
    q=d.copy()
    q[:,:2]+=direction*grad[:,None]
    return q,shift
def requested():
    lookup={('Jason',belts[2],g['id'])for g in sets}
    for pose in poses_to_fit:
        for index in range(1,4):
            entries=read(cache/'After'/('simultaneous_'+pose+'_LOD'+str(index)+'.json'))
            for key_,value in entries.items():
                if not value['deep']:continue
                sex,gid,item,pack=key_.split('/')
                lookup.add((sex,item,gid))
    return lookup
def solve():
    out=cache/'Far';out.mkdir(exist_ok=True,parents=True)
    wanted=requested()
    drafts=[]
    for r in aliases():
        if r['kind']!='belt'or not any((r['sex'],r['item'],g)in wanted for g in r['sets']):continue
        sections=load_maps(r)
        path=r['file']
        layers=unpack(r['source_key'])[1]
        x=proposed(r)
        fields_=[];cursor=0
        for l,a in enumerate(layers):
            v,t,m,ws=mesh(a,red(r['source'],l),l)
            d=x[cursor:cursor+len(v)].astype(float)
            if l>0:
                q,p=adjust(r,a,v,m,d,sections,l)
                # The near silhouette is unchanged. Preserve a stable inward clearance in the waist region.
                u=v+q
                inner=radial(u,t,False)
                target=np.maximum.reduce([fields('Before',r['sex'],g,'rest')['waist']for g in sets if g['id']in r['sets']])
                valid=(inner>3)&(target>4.)&(zgrid[:,None]>=87.)&(zgrid[:,None]<112.)
                add=np.clip(np.max(np.where(valid,target-inner+.14,-1.),axis=0),0.,1.8)
                if r['item']==belts[2]:
                    add=gaussian_filter1d(maximum_filter1d(add,3,mode='wrap'),1.4,mode='wrap')
                    q[:,:2]+=norm(u[:,:2])*at(add,circle(u))[:,None]
                fields_.append(p.tolist())
                if r['sex']=='Kaitlin' and 'bandit_marksman'in r['sets']:
                    # Seat the back of the strap below the raised load tab on this tunic.
                    xx,yy,z=(v+q).T
                    if r['item']==belts[1]:
                        q[:,2]-=1.32*np.exp(-.5*((xx+2.55)/3.4)**2)*smooth((-yy-7.)/4.)
                    if r['item']==belts[0]and l==2:
                        q[:,2]-=.9*np.exp(-.5*((xx+12.6)/3.4)**2)*smooth((-yy-7.)/4.)
                x[cursor:cursor+len(v)]=q
            cursor+=len(v)
        assert cursor==len(x)
        new=out/(r['id']+'.bin')
        x.tofile(new)
        shutil.copyfile(path+'.split',str(new)+'.split')
        r.update(file=str(new),patch=sha(new),prior_dest=r['dest'],far_cm=fields_,dest=r['dest'].replace('/R1/belt/','/R1/Far/'))
        drafts.append(r)
        print(r['id'],np.round(np.percentile(fields_[-1],[0,50,100]),2),flush=True)
    save(ac/'R1/far_jobs.json',drafts)
if __name__=='__main__':solve()
