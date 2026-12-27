"""Evaluate between vertices, reusing the same UV station coordinates for all three detail levels."""
from hand_fit import *
import csv
from collections import Counter
from scipy.spatial import cKDTree
def sample_set(a,mask,pointset):
    t=a['t']
    result=np.vstack([pointset,pointset[t].mean(1)])
    m=np.r_[mask,mask[t].mean(1)]
    return result,m
def inspection(k,folder):
    data=prepare(k);r,b,a,m,q,grids,base=data
    if folder:
        B,layers=mm.unpack(k,folder=folder)
        paint=np.fromfile(folder/(k+'.rgba'),'u1').reshape(-1,4)[:,2]/255.
        offset=len(a['v'])
        high=layers[0]
        delta,permutation=cKDTree(np.c_[high['v'],high['tex'],high['normal']]).query(np.c_[a['v'],a['tex'],a['normal']])
        assert not delta.max() and len(np.unique(permutation))==len(high['v'])==offset and B==b
        assert np.array_equal(m,paint[permutation])
        base=[(pos[permutation],g[permutation],h[permutation]) for pos,g,h in pose_fields(r,B,high,paint[:offset],q)]
    records=[]
    for lv in [0,1,2]:
        if lv:
            lo,ma,_,_,ids=reduce(k,lv,data)
            if folder:
                actual=layers[lv]
                cap=offset+len(actual['v'])
                cm=paint[offset:cap];offset=cap
                err,index=cKDTree(np.c_[lo['v'],lo['tex'],lo['normal'],ma]).query(np.c_[actual['v'],actual['tex'],actual['normal'],cm])
                assert err.max()<.002 and len(np.unique(index))==len(index)
                ids=ids[index];lo=actual;ma=cm
            P=projector(len(a['v']),lo,ids,grids)
            samples=pose_fields(r,b,lo,ma,q)
        row={}
        for i,(v,_,_)in enumerate(base):
            pose=phase[i]
            a1,ms=sample_set(a,m,v)
            a2,ms2=sample_set(a,m if lv==0 else P@ma,v if lv==0 else P@samples[i][0])
            f=env(r['sex'],r['group'],pose)
            inner,lift=pressure(f,a2,r['sex'],ms2)
            gap=np.minimum(inner,lift);finite=np.isfinite(gap)
            drift=norms(a2-a1)
            row[pose]=dict(fixed=int(finite.sum()),inside=int((gap<-.2).sum()),outside=int((gap[finite]>3.).sum()),worst_cm=round(float(gap.min()),4),p95_mm=round(float(np.percentile(drift,95)*10),3),max_mm=round(float(drift.max()*10),3))
        records.append(row)
    return records
def run(folder):
    report={};deltas=[];notes=[];worst=[]
    for k,r in specs.items():
        if r['kind']!='web':continue
        target=root/read(hand/'selected.json')[k]/'Geometry'if folder=='selected'else folder
        q=inspection(k,target);report[k]=q
        def summary(level):
            return sum(z['inside']for z in level.values()),sum(z['fixed']for z in level.values()),sum(z['outside']for z in level.values()),max(z['max_mm']for z in level.values())
        stats=[summary(t)for t in q]
        deltas.append(stats)
        for l in (1,2):
            for p in phase:
                old=q[0][p];new=q[l][p]
                inc=(new['inside']/new['fixed']-old['inside']/old['fixed'])*100
                if inc>.25 or new['worst_cm']<old['worst_cm']-.25:notes.append((r['name'],l,p,round(inc,3),new['worst_cm'],old['worst_cm']))
        worst.append((r['name'],stats[2][0]-stats[0][0],stats[2][2]-stats[0][2]))
    print('HAND_TRIANGLES',np.array(deltas).sum(0)[:,:3].astype(int).tolist(),'warnings',notes)
    print('near to far',worst)
    save(hand/('faces.json'if folder else 'projections.json'),dict(records=report,flags=notes))
if __name__=='__main__':run(None if len(sys.argv)==1 else ('selected'if sys.argv[1]=='selected'else root/sys.argv[1]/'Geometry'))
