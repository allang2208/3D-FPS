"""Separate the tiny sliver overlaps into free chart space, without translating any other face."""
import sys, json, numpy as np, cv2
from pathlib import Path
dest,tmp=map(lambda a:Path(a).resolve(),sys.argv[1:3])
issues=json.loads((tmp/'pairs.json').read_text())
changes={}
for key,stats in issues.items():
    data=dict(np.load(tmp/(key+'.npz')))
    pairs=stats['pairs']
    v=data['uv'].astype('d')*4096;area=abs(np.linalg.det(v[:,1:]-v[:,:1]))*.5
    changed=np.zeros((4096,4096),'uint8')
    if len(pairs):
        chart=np.zeros_like(changed)
        for f in np.int32(np.round(v)):cv2.fillConvexPoly(chart,f,1)
        dist=cv2.distanceTransform(1-chart,cv2.DIST_L2,5)
        place=np.argwhere(dist[17:-16:32,17:-16:32]>=21)*32+17
        # Sacrifice the lowest area member of each pair. Faces keep their tangential orientation.
        moved=sorted(set(a if area[a]<area[b] else b for a,b,value in pairs))
        for ti,(cy,cx) in zip(moved,place):
            t=v[ti]
            obname=data['names'][data['part'][ti]]
            k=np.argmax(((t-np.roll(t,-1,axis=0))**2).sum(axis=1))
            edge=t[(k+1)%3]-t[k]
            edge/=max(1.e-12,np.linalg.norm(edge))
            b=np.array([-edge[1],edge[0]])*np.sign(np.linalg.det(t[1:]-t[:1]))
            U=np.array([edge*-5-b*3,edge*5-b*3,b*5])
            new=(np.roll(U,k,axis=0)+[cx,cy])/4096.
            data['uv'][ti]=new
            changed[cy-12:cy+13,cx-12:cx+13]=1
            changes.setdefault(str(obname),[]).append([int(np.count_nonzero(data['part'][:ti]==data['part'][ti])),new.tolist()])
        print(key,len(moved),'corners assigned',flush=True)
        np.savez(tmp/(key+'.npz'),**data)
    np.save(tmp/(key+'_patch.npy'),changed)
(tmp/'patches.json').write_text(json.dumps(changes))
