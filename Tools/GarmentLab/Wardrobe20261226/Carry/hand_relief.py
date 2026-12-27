"""Near-camera shell corrections, transferred unchanged to both simplified levels."""
import numpy as np
# Control stations on the existing web. Fixed-source shoulder shifts are in XYZ cm.
# Y points toward the front shell. The flexible waist section follows its local normal.
bends={
 'Pathfinder_Jason_steel_chainmail':{'waist':[(26,.30),(35,.48),(43,.55),(52,.48),(63,.60),(72,.48),(83,.45),(97,.47),(102,.33)],'R':[(43,5,.13,.21,.02),(57,6,.24,.31,0.)]},
 'Special_Jason_steel_chainmail':{'waist':[(23,.24),(29,.36),(40,.22),(64,.27),(88,.18),(102,.22)],'R':[(40,5,.17,.32,.02),(51,6,.14,.20,0.)]},
 'Pathfinder_Kaitlin_bandit_marksman':{'waist':[(22,.25),(30,.66),(35,1.23),(41,1.59),(46,1.61),(53,1.12),(60,.66),(65,.51),(70,.7),(78,1.12),(84,1.31),(92,.82),(98,.48),(106,.18)]},
 'Special_Kaitlin_bandit_marksman':{'waist':[(22,.28),(29,.69),(35,1.17),(40,1.55),(46,1.53),(51,1.22),(58,.89),(65,.85),(71,.87),(79,1.17),(85,1.25),(92,.89),(98,.49),(106,.18)]},
 'Pathfinder_Kaitlin_workwear':{'R':[(23,3,.06,.08,.14),(33,3.5,.16,.58,.06)]},
 'Pathfinder_Kaitlin_priestess_guard':{'R':[(34,3.4,.25,.57,.08)],'L':[(36,3.5,-.15,.42,.07)]},
 'Special_Kaitlin_priestess_guard':{'R':[(35,3.3,.24,.61,.09)],'L':[(37,3.8,-.16,.47,.06)]},
 'Pathfinder_Kaitlin_archmage':{'waist':[(65,.08),(75,.23),(83,.41),(94,.17)],'L':[(37,3,-.07,.23,.00)]},
 'Pathfinder_Kaitlin_observatory_scholar':{'waist':[(65,.08),(74,.26),(81,.35),(95,.18)]},
 'Special_Kaitlin_observatory_scholar':{'waist':[(65,.06),(74,.21),(81,.34),(95,.16)]},
 'Simple_Jason_bandit_marksman':{'sling':[(33,6,-.10,.23,.05),(41,4,-.17,.37,.02)]}
}
# Second fitting at the actual rifle and crouch camera angles.
# The contact often changes sides when the shoulder girdle rotates.
import os
if os.environ.get('HAND_CUT','R7') not in ('R2','R3','R4'):
    bends['Pathfinder_Jason_knight_plate']={'waist':[(27,.04),(43,.25),(52,.54),(61,.85),(69,.73),(75,.33),(82,.36),(89,.20),(105,.03)]}
    bends['Pathfinder_Jason_steel_chainmail']['R'].append((60,3.1,.15,.36,.05))
    for typ in ('Pathfinder','Special'):
        bends[typ+'_Kaitlin_priestess_guard']['R'].extend([(22,3.0,.08,.06,.17),(26,2.8,.12,.16,.25)])
    bends['Special_Jason_steel_chainmail']['L']=[(31,3.6,-.20,.29,.26)]
    for typ in ('Pathfinder','Special'):
        bends[typ+'_Kaitlin_bandit_marksman']['chest']=[(10,4,.04,.76,.035),(16,3,0.,1.12,.02),(22,4,-.04,.74,.03)]
    bends['Pathfinder_Kaitlin_modern_tactical']={'R':[(21,4,.16,.10,.27),(34,3,.12,.18,.08),(50,3,.16,.32,.10)],'L':[(26,3.4,-.27,.24,.38),(48,3.5,-.42,.52,.10)]}
def bend(k,d):
    from scipy.interpolate import PchipInterpolator
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    r,b,a,m,q,grids,pose=d
    v=a['v'];name=r['name'][7:]
    controls=bends.get(name,{})
    shift=np.zeros_like(v,dtype='d');metal=[]
    if not controls:return shift
    for label,grid in grids.items():
        if label not in controls:continue
        edit=controls[label];u=np.arange(len(grid))
        center=v[grid[:,:-1]].mean(1)
        normal=center.copy();normal[:,2]=0;normal/=np.linalg.norm(normal,axis=1)[:,None]
        if label=='waist':
            params=np.array([(0,0),(12,0),*edit,(116,0),(128,0)])
            offset=normal*PchipInterpolator(params[:,0],params[:,1])(u)[:,None]
            # Keep the buckle sitting squarely on the centre web.
            w=np.clip((10.-abs(u-64))/6.,0,1)[:,None];w=w*w*(3.-2.*w)
            offset=offset*(1.-w)+offset[64]*w
        else:
            offset=np.zeros_like(center,dtype='d')
            for i,s,x,y,z in edit:
                offset+=np.exp(-.5*((u-i)/s)**2)[:,None]*[x,y,z]
        offset*=np.clip(1.-m[grid[:,0]]/.5,0,1)[:,None]
        offset[[0,-1]]=0
        shift[grid]=offset[:,None,:]
    # Keep all UV duplicates coincident and carry the clasps as rigid islands.
    keep=np.unique(np.concatenate([v_.ravel()for v_ in grids.values()]))
    tree=cKDTree(v[keep])
    extras=np.setdiff1d(np.arange(len(v)),keep)
    sep,index=tree.query(v[extras]);chosen=sep<.0001
    shift[extras[chosen]]=shift[keep[index[chosen]]]
    t=a['t'][:int(a['sec'][0,2])]
    verts=np.unique(t);ids=np.searchsorted(verts,t)
    u,j=np.unique(v[verts],axis=0,return_inverse=True)
    faces=j.ravel()[ids]
    edges=coo_matrix((np.ones(faces.size),(faces.ravel(),np.roll(faces,1,1).ravel())),shape=(len(u),len(u)))
    n,c=connected_components(edges,directed=False)
    for i in range(n):
        subset=verts[c[j.ravel()]==i];center=v[subset].mean(0)
        _,idx=tree.query(center,k=12)
        shift[subset]=shift[keep[idx]].mean(0)
    return shift
