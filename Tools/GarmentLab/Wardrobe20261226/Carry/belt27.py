"""Optimise the height of the belt where cuisses rotate into the sides; keep the existing back clearance."""
from seat27 import *
from web27 import maps
from belts import components,circle,at
from jobs import beltdir
from scipy.ndimage import maximum_filter1d,minimum_filter1d
def scanned(v,t,env):
    r=radial(v,t,False)
    return np.where((r>3.)&(r<33)&(env>4)&(zgrid[:,None]>87.)&(zgrid[:,None]<112.),r-env,np.nan)
def risk(gap):
    return [int(np.sum(gap<-.2)),round(float(np.nanmin(gap)),3),int(np.sum(gap>3.)),int(np.isfinite(gap).sum())]
def trial_height(r,views):
    bypose=[];sweep=[]
    # Compare vertical displacement against all three envelopes at every angle, including the sides of the armour.
    for h in range(-16,17):
        per=[]
        for pos,a,field in views:
            band=radial(pos,a['t'],False)if h==-16 else None
            if h==-16:bypose.append(band)
            band=bypose[len(per)]
            valid=(band>3.)&(band<32.)&((zgrid+h*STEP)[:,None]>=87.)&((zgrid+h*STEP)[:,None]<112.)
            shifted=np.roll(field,-h,axis=0)
            delta=np.where(valid&(shifted>4.),shifted-band,-12.)
            per.append(delta.max(0))
        minimum=np.maximum.reduce(per)
        minimum=np.maximum(minimum+.17,0.)
        k=gaussian_filter1d(minimum,2.4,mode='wrap')
        score=.089*abs(h)+k*.58+minimum*.42+np.maximum(minimum-1.05,0.)*.32
        sweep.append(score)
    # Smooth transitions in the stamped front and side band. Leave the rear in its installed channel.
    score=np.array(sweep)
    dz=(np.argmin(score,axis=0)-16)*STEP
    dz=gaussian_filter1d(dz,3.4,mode='wrap')
    back=smooth((dirs[:,1]+.62)/.51)
    if r['item']==belts[-1]:
        back*=smooth((dirs[:,0]+1.0)/.14)
    return dz*back,back
def choose_rise(r,views):
    dz,w=trial_height(r,views)
    # Correct spanning ramps and raised front buckles without an extreme uniform increase in radius.
    if r['item']==belts[-1]:
        dr=smooth((dirs[:,1]-.18)/.58)
        if r['sex']=='Kaitlin'and 'modern_tactical'in r['sets']:dz=dz*(1-dr)-5.25*dr
        if r['sex']=='Kaitlin'and any(k in r['sets']for k in ['knight_plate','priestess_guard']):dz=dz*(1-dr)-3.25*dr
    # Where the tasset crosses the entire old strap use a gradual, 30-degree arch at the side.
    if 'knight_plate'in r['sets']:
        side=np.exp(-.5*((np.arctan2(dirs[:,1],dirs[:,0])-.11)/.24)**2)
        dz=np.maximum(dz,side*(3.45 if r['sex']=='Jason'else 4.25))
    dz=gaussian_filter1d(dz,2.4,mode='wrap')
    return dz,w
def groups_for(a,ref,r,l,anchors):
    v=a['v'].astype(float);idx,mid,size,flag=components(v,a['t'],None)
    center=mid[idx]
    rigid=(size[idx]<6.7)&(size[idx]>1.15)
    if r['item']==belts[1]:
        mat=np.zeros(len(v),int)
        for slot,first,n,i,count,disabled in a['sec']:mat[i:i+count]=slot
        if not l:
            for slot in [7,8]:
                unique,freq=np.unique(idx[mat==slot],return_counts=True)
                order=unique[np.argsort(-freq)[:2]]
                anchors.extend(mid[order,:2])
        dist,nearest=cKDTree(anchors).query(mid[:,:2])
        pick=(size<14.)&(dist<5.1)
        pick[np.unique(idx[np.isin(mat,[6,7,8])])]=True
        chosen=pick[idx]&np.isin(mat,[4,5,6,7,8,10])
        center[chosen,:2]=np.asarray(anchors)[nearest[idx[chosen]]]
        rigid[chosen]=True
    frame=np.where(rigid[:,None],center,v)
    weights=np.ones(len(v)) if r['item']!=belts[3]else 1.-red(ref,l)
    return norm(frame[:,:2]),circle(frame),weights
def solve(r,version):
    ref=r['dest'];sex=r['sex'];allg=[g for g in sets if g['id']in r['sets']]
    views=[]
    for pose in phase:
        v,a,b=dressed(ref,sex,pose,'waist')
        env=np.maximum.reduce([maps(sex,g['id'],pose)['waist']for g in allg])
        views.append((v,a,env))
    old=[risk(scanned(v,a['t'],e))for v,a,e in views]
    if sum(s[0]for s in old)<10 and min(s[1]for s in old)>-.89:return dict(id=r['id'],accepted=False,old=old)
    rise,focus=choose_rise(r,views)
    b,ll=unpack(key(ref))
    anchors=[];features=groups_for(ll[0],ref,r,0,anchors)
    def move(features,rad,dz):
        xy,az,w=features
        return np.c_[xy*at(rad,az)[:,None],at(dz,az)]*w[:,None]
    def rate(u):
        return sum(k[0]*.76+max(0.,-k[1]-.18)**2*12. for k in u)
    best=(rate(old),None)
    for c in (.0,.65,1.,1.22):
        dz=rise*c;rad=np.zeros_like(dz)
        for _ in range(3):
            d=move(features,rad,dz)
            residual=[scanned(v+d,a['t'],e)for v,a,e in views]
            stats=[risk(y)for y in residual]
            score=rate(stats)+np.sum(rad**2*.092+dz**2*.016)+sum(max(0.,(m[2]-o[2])*.014)for m,o in zip(stats,old))
            if score<best[0] and stats[0][0]<=old[0][0]+2 and stats[1][0]<=old[1][0]+5:
                best=(score,dict(dx=rad.copy(),dz=dz.copy(),stats=stats))
            amount=np.maximum.reduce([np.where(np.isfinite(y),.13-y,0.).max(0)for y in residual])
            need=maximum_filter1d(np.maximum(amount,0.),size=3,mode='wrap')
            rad+=gaussian_filter1d(need,2.1,mode='wrap')*.95
            rad=np.clip(rad,0.,1.85)*focus
    out=best[1]
    if not out or best[0]>.80*rate(old):return dict(id=r['id'],accepted=False,old=old)
    # Draw in the loose arcs without shrinking the holster or pressing plates through the leather.
    d=move(features,out['dx'],out['dz'])
    deficit=[scanned(v+d,a['t'],e)for v,a,e in views]
    free=np.minimum.reduce([np.where(np.isfinite(z),z,30.).min(0)for z in deficit])
    free=np.where(free>15.,0.,np.clip(free-.32,0.,1.75))
    room=gaussian_filter1d(minimum_filter1d(free,3,mode='wrap'),1.35,mode='wrap')
    room=np.minimum(room,free+.06)
    if r['item']==belts[-1]:room*=smooth((dirs[:,0]+1.)/.2)
    def loose(value):
        return rate(value)*2.+sum(q[2]for q in value[:2])*.21+value[2][2]*.065
    best_head=out
    for s in [1.,.72,.46,.24]:
        dx=out['dx']-room*s
        d=move(features,dx,out['dz'])
        rms=[risk(scanned(v+d,a['t'],e))for v,a,e in views]
        if all(k[0]<=p[0]+2 and k[1]>=min(p[1]-.12,-.22)for k,p in zip(rms,out['stats'])) and loose(rms)<loose(best_head['stats']):
            best_head=dict(dx=dx,dz=out['dz'],stats=rms)
    out=best_head
    layers=[move(features,out['dx'],out['dz'])]
    for l in range(1,len(ll)):layers.append(move(groups_for(ll[l],ref,r,l,anchors),out['dx'],out['dz']))
    path=sources/version/(r['id']+'.corners');path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('wb')as f:
        for z in layers:z.astype('f').tofile(f)
    dst=beltdir.rsplit('/',1)[0]+'/Contact27/'+version+'/SK_'+r['id']
    print('BELT',r['id'],[q[:2]for q in old],[q[:2]for q in out['stats']],np.round([out['dz'].min(),out['dz'].max(),out['dx'].max()],2),flush=True)
    return dict(id=r['id'],kind='Belt',source=ref,source_key=key(ref),sha256=meta(key(ref))['sha256'],shirts=r['shirts'],sets=r['sets'],
        item=r['item'],sex=sex,skin=True,dest=dst+'.SK_'+r['id'],patch=sha(path),file=str(path),old=old,new=out['stats'],radius=out['dx'].tolist(),height=out['dz'].tolist(),accepted=True)
def main(version):
    trials=[]
    for r in aliases():
        if r['kind']!='belt':continue
        if len(sys.argv)>2 and not any(s in r['id']for s in sys.argv[2:]):continue
        trial=sources/version/(r['id']+'.json')
        if trial.exists():rec=read(trial)
        else:rec=solve(r,version);save(trial,rec)
        trials.append(rec)
    rows=[r for r in trials if r['accepted']]
    save(stage/version/'selection.json',trials)
    save(stage/version/'garments.json',rows)
    print('BELT_BATCH',len(rows),len(trials))
if __name__=='__main__':main(sys.argv[1])
