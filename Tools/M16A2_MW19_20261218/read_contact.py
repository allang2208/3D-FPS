"""Read the exported V9 left hand against the matching grip and fore-end on the curve samples."""
from pathlib import Path
from mathutils.bvhtree import BVHTree
import numpy as np,json,sys
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name;M=P/'Work/M4A1_MW19_GMod_20261217'
skin=np.load(M/'skin.npz')
p=skin['verts'];wt=skin['weights'];rest=skin['rest']
faces=skin['faces'];ids,tri=np.unique(faces[(wt[:,5:25].sum(1)>.45)[faces].all(1)],return_inverse=True)
tri=tri.reshape(-1,3)
mat=(wt[ids,:27,None]*np.column_stack((p[ids],np.ones(len(ids))))[:,None,:]).reshape(len(ids),-1)
invbind=np.linalg.inv(rest[:27])
def bvh(a,b):return BVHTree.FromPolygons(a.tolist(),b.tolist(),all_triangles=True,epsilon=0.)
pieces=json.loads((W/'pieces.json').read_text('utf8'));mesh=np.load(W/'surfaces.npz')
summary={};counts={}
for v in ['OT','DV','AO']:
 for f in ['base','vertical','angled','tactical_vertical','canted','prism']:
    hw=np.vstack([mesh[str(i)][:,:3] for i,(g,n,b,ma) in enumerate(pieces) if (g==v and b in ['WPN_root','WPN_M16Handguard']) or g==f]).reshape(-1,3,3)
    hw=hw[(hw[:,:,1].max(1)>20.5)&(hw[:,:,1].min(1)<50.)]
    obj=bvh(hw.reshape(-1,3),np.arange(hw.size//3).reshape(-1,3))
    summary[v+'_'+f]=hits={}
    counts[v+'_'+f]=count={}
    for k in ['idle','fire','walk_loop','sprint_loop','burst_ads','reload','reload_empty','reload_ext','reload_empty_ext','reload_drum','reload_empty_drum','inspect','super_sprint_in','super_sprint_out','draw_first','melee_miss_01','melee_hit_01','draw','holster']:
        z=np.load(W/'Clips'/v/f/(k+'.npz'))
        a=z['actors'][:,0];b=z['bones'][:,:27]
        rig=np.linalg.inv(a)[:,None]@b
        take=[0,len(a)//2,len(a)-1] if k in ['idle','fire','walk_loop','sprint_loop','burst_ads','draw_first'] else np.flatnonzero((rig[:,5,1,3]>1.)&(rig[:,5,0,3]>-24.)&(rig[:,5,2,3]>-19.))
        if not len(take):continue
        if len(take)>6:
            _,idx=np.unique(rig[take,5:25,:3,3].round(2).reshape(len(take),-1),axis=0,return_index=True)
            take=np.array(take)[sorted(idx)]
        count[k]=0
        for i in take:
            xyz=mat@((rig[i]@invbind)[:,:3].transpose(0,2,1).reshape(-1,3))
            if xyz[:,1].max()<19. or xyz[:,0].max()<-7.:continue
            count[k]+=1
            pairs=bvh(xyz,tri).overlap(obj)
            if pairs:
                x=np.unique([j[0] for j in pairs])
                hits.setdefault(k,[]).append([int(i),len(x),xyz[tri[x]].mean((0,1)).round(1).tolist()])
    print(v,f,' '.join(k+'='+str(len(a))+'/'+str(max(x[1] for x in a)) for k,a in hits.items()),flush=True)
    (W/'contacts.json').write_text(json.dumps(summary),'utf8')


(W/'contact_samples.json').write_text(json.dumps(counts,indent=1),'utf8')
