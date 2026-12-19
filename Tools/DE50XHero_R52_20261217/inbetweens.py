from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from fitcheck import *
data=np.load(out/'motion.npz');q=data['p'];mx=data['m']
def touch(v,refs):
    l=mk(v,left)
    return sum(len(l.overlap(t)) for t in refs)
def repair(i):
    x=q[i];mat=mx[i]
    obj=tree('Shell',mat[4]);prop=tree('Display',mat[0]);r=mk(x,right)
    shapes=[prop,obj,r]
    for k in range(7):
        l=mk(x,left)
        h=[(l.overlap(t),t) for t in shapes]
        if not any(g for g,v in h):break
        pairs,env=max(h,key=lambda group:len(group[0]))
        hit=np.unique(left[[j for j,b in pairs]])
        pts=x[hit];middle=pts.mean(0)
        target=env.find_nearest(Vector(middle))
        region=weights[hit].sum(0).argmax()
        proj=weights[:,max(0,region-1):region+2].sum(1)
        weight=np.exp(-((x-middle)**2).sum(1)/(1.48**2))*np.clip(2*proj,0,1)*(side==0)
        directions=np.vstack((target[1],-target[1],mat[0,:3,:3].T,-mat[0,:3,:3].T))
        minhits=touch(x,shapes);opt=None
        for length in [.056,.12,.22,.44,.58]:
            for direction in directions:
                candidate=x+(weight*length)[:,None]*direction
                n=touch(candidate,shapes)
                if n<minhits:opt=candidate;minhits=n
                if not n:break
            if minhits==0:break
        if opt is None:break
        print('adjust',i,skin['names'][region],len(hit),minhits,flush=True)
        x[:]=opt
for i in range(196,227):
    if i%3:repair(i)
np.savez(out/'finished.npz',p=q,m=mx)
result=audit(q,mx,range(len(q)))
print('hits',[(z['frame'],z['hits']) for z in result if any(z['hits'])][:16])
(out/'finished_hits.json').write_text(json.dumps(result))
