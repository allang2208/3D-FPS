"""Settle the inner edge at the shoulder, project the previously buried chest buckles as a group."""
from packs import *
def restore(row,name):
    # Protect the original recipe while calibrating this pass.
    r=copy.deepcopy(row)
    rec=cache/'R1Harness'/(row['id']+'.json')
    if not rec.exists():save(rec,row)
    else:r=read(rec)
    item=r['item'];sex=r['sex'];ref=r['source'];g=next(g for g in sets if g['id']==r['sets'][0])
    b,ll=unpack(key(ref));a=ll[0]
    v=a['v'].astype(float);mask=red(ref);tri=a['t']
    move=proposed(r)[:len(v)].astype(float)
    ok=np.flatnonzero(mask<.84)
    ax=direction(v[ok],sex)
    near=cKDTree(v[ok])
    dist,ix=near.query(v[ok],k=52)
    weight=np.exp(-.5*(dist/.88)**2);weight/=weight.sum(1,keepdims=True)
    envs=[fields('Before',sex,g,p)['radial']for p in poses_to_fit]
    positions=[dressed(ref,sex,p,'spine')[0][ok]for p in poses_to_fit]
    if not r.get('location'):
        subset=np.isin(slots(a),[1,2])
    else:subset=np.ones(len(tri),bool)
    sel,f=np.unique(tri[subset].ravel(),return_inverse=True)
    adjustment=np.zeros_like(move)
    top=smooth((v[ok,2]+zoff(sex)-129.)/8.)
    floating=np.zeros(len(ok))
    for k in range(2):
        gaps=[clear(base+move[ok],ax,env) for base,env in zip(positions,envs)]
        body,rifle,crouch=gaps
        need=np.maximum(body+.22,np.minimum(body+.93,np.maximum(rifle,crouch)+.12))
        if k==0:
            # Tighten the inside of the arch. Recessed holes in the radial field cannot pull a web free.
            need=np.where((body<-3.98)&(rifle<-3.98),np.maximum(need,-.4),need)
            need=np.maximum(-.24-1.22*top,np.minimum(need,2.4))
        else:need=np.clip(need,-.07,1.85)
        offset=(need[ix]-.31*dist).max(1)
        for _ in range(3):
            offset=.84*(offset[ix]*weight).sum(1)+.16*offset
        adjustment[ok]=ax*offset[:,None]*(1.-smooth((mask[ok,None]-.11)/.62))
        corrected=move+adjustment
        # Preserve local rigid cross sections and sewn seams, original cargo deltas are frozen.
        result,stat=repair(v[sel],v[sel]+corrected[sel],f.reshape(-1,3),mask[sel])
        move[sel]=result-v[sel]
    if not np.isfinite(move).all() or abs(move).max()>=15.5:raise ValueError(row['id'])
    moves=[move];stats=[]
    for l in ll[1:]:
        d,q=map_weights(a,l,move)
        stats.append(q);moves.append(d)
    if item==bags[3]:
        src=rigged(basepb,sex)['outfits'][item]
        h=src['hanging_pack_by_shirt'].get(g['pieces'][1],src['hanging_pack'])
        r['hanging']=hanging(sex,h,np.array([0.,r['shift'],0.]),v,move,fields('Before',sex,g,'rest'))
    r.update(version='S2',rwt=stats)
    save_delta(r,moves);save(name,r)
    print(row['id'],flush=True)
def main():
    for name in sorted((author/'Recipes').glob('Web_*.json')):
        row=read(name)
        if row.get('version')=='S2':continue
        restore(row,name)
    from padcheck import checkall
    checkall('PackR2')
if __name__=='__main__':main()
