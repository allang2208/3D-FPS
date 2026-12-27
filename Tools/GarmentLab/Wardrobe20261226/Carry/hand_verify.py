"""Validate saved CPU render data / imported skin, not requested reduction percentages."""
from hand_fit import *
import sys
from collections import Counter
def cloud_stats(a):
    v,t=a['v'],a['t']
    p=v[t]
    n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);area=np.linalg.norm(n,axis=1)
    return dict(tris=int(a['tris']),verts=len(v),screen=round(float(a['size']),4),degenerate=int((area<1e-7).sum()),
      bad_normals=int(((a['normal']**2).sum(1)<.8).sum()),area=round(float(area.astype(float).sum()*.5),3),uv=a['uv'],sections=len(a['sec']),
      active=[int(s) for s in np.unique(mm.slots(a))],
      bounds=[v.min(0).astype(float).round(5).tolist(),v.max(0).astype(float).round(5).tolist()])
def oriented(t,slot):
    # Cyclic permutations preserve winding, reversed triangles do not.
    rows=np.take_along_axis(t,(t.argmin(1)[:,None]+np.arange(3))%3,axis=1)
    rows=np.c_[slot,rows]
    return rows[np.lexsort(rows.T)]
def check(k,r,obj,geometry):
    if sha(Path(r['backup']))!=r['source']:raise ValueError(k)
    B,A=mm.unpack(k)
    b,levels=mm.unpack(k,folder=geometry)
    skin=r['kind']=='web';ref=r['original']
    notes=[]
    if b!=B or obj['slots']!=ref['slots']or obj['nanite']!=ref['nanite']:notes.append('binding')
    data=[cloud_stats(a)for a in levels]
    if len(levels)<3 or len(levels)!=obj['count'] or not all(hi['tris']>lo['tris']>0 and hi['screen']>lo['screen']for hi,lo in zip(data,data[1:])):notes.append('reduction')
    old=cloud_stats(A[0])
    for i,v in enumerate(data):
        if v['degenerate']or v['bad_normals']or v['uv']!=old['uv']:notes.append('geometry '+str(i))
        if v['active']!=old['active']:notes.append('section '+str(i))
        if not all(np.isfinite(levels[i][x]).all()for x in ['v','tex','normal']):notes.append('nonfinite')
    if not skin:
        if (obj['simple'],obj['convex'])!=(ref['simple'],ref['convex']):notes.append('collision')
        if data[0]['tris']>=.95*old['tris']:notes.append('high level retained')
        ext=np.ptp(A[0]['v'],axis=0)
        movement=np.abs(np.array(data[0]['bounds'])-np.array(old['bounds']))
        data[0]['boundary_cm']=round(float(movement.max()),5)
        data[0]['delta_area']=round(data[0]['area']/old['area']-1,5)
        if (movement>np.maximum(.18,.012*ext)).any()or abs(data[0]['delta_area'])>.05:notes.append('outline')
    else:
        if len(levels)!=3 or obj['skeleton']!=ref['skeleton']or obj['physics']!=ref['physics']:notes.append('rig')
        base=prepare(k)
        if levels[0]['tris']!=base[2]['tris']:notes.append('base tris')
        before=np.fromfile(cache/'Masks'/(k+'.rgba'),'u1').reshape(-1,4)
        after=np.fromfile(geometry/(k+'.rgba'),'u1').reshape(-1,4)
        assert len(after)==sum(len(d['v'])for d in levels)
        assert len(before)==len(base[2]['v'])
        offset=0
        for l,a in enumerate(levels):
            c=after[offset:offset+len(a['v'])];offset+=len(c)
            w=a['w']
            if not np.all(abs(np.bincount(w['v'],weights=w['w'],minlength=len(a['v']))[np.unique(a['t'])]-1.)<.001) or (w['b']>=len(b)).any()or (w['b']<0).any():notes.append('weights')
            data[l].update(quality(a['v'].astype(float),a['t']))
            if data[l]['open']or data[l]['nonmanifold']:notes.append('seam')
            row={}
            m=c[:,2].astype(float)/255
            for p in phase:
                row[p]=section(r['sex'],a,b,m,p,base[4],env(r['sex'],r['group'],p))
            data[l]['contact']=row
            if l:
                low,mask,_,_,ids=reduce(k,l,base)
            else:
                low=base[2];ids=np.arange(len(low['v']))
            if len(low['t'])!=len(a['t']):notes.append('expected tris')
            # Verify all preserved UV splits and gravity colours even if UE reordered edges or sections.
            old_features=np.c_[low['v'],low['tex'],low['normal'],before[ids].astype(float)*.02]
            new_features=np.c_[a['v'],a['tex'],a['normal'],c.astype(float)*.02]
            tree=cKDTree(old_features)
            dist,index=tree.query(new_features)
            back=cKDTree(new_features).query(old_features)[0]
            data[l]['corner_error']=float(max(dist.max(),back.max()))
            if data[l]['corner_error']>.0015:notes.append('mask or corner '+str(l));continue
            def weights_matrix(q):
                w=q['w']
                return csr_matrix((w['w'].astype(float),(w['v'],w['b'])),shape=(len(q['v']),len(b)))
            target_w=weights_matrix(low);actual=weights_matrix(a)
            diff=abs(target_w[index]-actual).max(axis=1).toarray().ravel()
            for v in np.where(diff>.0001)[0]:
                options=tree.query_ball_point(new_features[v],.0015)
                if options:
                    errors=abs(target_w[options].toarray()-actual[v].toarray()).max(1)
                    sel=errors.argmin()
                    diff[v]=errors[sel];index[v]=options[sel]
            if diff.max()>.0001:notes.append('weights mismatch')
            data[l]['weight_error']=float(diff.max())
            if len(np.unique(index))!=len(index) or len(index)!=len(ids):notes.append('ambiguity');continue
            expected=np.repeat([x[0]for x in low['segments']],[x[-1]for x in low['segments']])if l else mm.slots(low)
            if not np.array_equal(oriented(low['t'],expected),oriented(index[a['t']],mm.slots(a))):notes.append('connectivity')
            if not l:
                if not np.array_equal(before[index],c):notes.append('base mask')
                if not all(np.array_equal(low[attribute][index],a[attribute])for attribute in ['v','normal','tex']):notes.append('base attributes')
                continue
            match=ids[index]
            out,flags=comparable(k,l,base,(a,m,match))
            data[l].update(matched=out,issues=flags)
            if flags:notes.append('fixed-interval fit')
            if data[l]['area']/old['area']<.92 or data[l]['area']/old['area']>1.08:notes.append('surface area')
            for p in phase:
                for part in ('strap','saddle'):
                    initial=data[0]['contact'][p][part];z=row[p][part]
                    rate=lambda rec:rec.get('penetrating',0)/max(1,rec['n'])
                    if rate(z)>rate(initial)+.01 or z.get('low',0)<initial.get('low',0)-.15:notes.append('native fit '+p)
    return dict(issues=sorted(set(notes)),name=r['name'],original=old,levels=data,digest=obj['digest'])
def run(ver):
    trial=root/ver
    records=read(trial/'jobs.json')
    loaded=read(trial/'verified.json')
    records={k:r for k,r in records.items()if r['kind']!='web'or 'dest'in r}
    assert set(loaded)==set(records)<=set(read(trial/'saved.json'))
    results={}
    for k,r in records.items():
        if r['kind']=='web'and 'dest'not in r:continue # unmounted trial
        obj=loaded[k]
        assert sha(Path(read(trial/'saved.json')[k]['file']))==obj['digest']
        x=check(k,r,obj,trial/'Geometry')
        results[k]=x
        print(x['name'],x['original']['tris'],[q['tris']for q in x['levels']],x['issues'],x['levels'][0].get('delta_area',''),flush=True)
        save(hand/(ver+'_check.json'),results)
    print('CHECKED',len(results),sum(bool(z['issues'])for z in results.values()))
if __name__=='__main__':run(sys.argv[1])
