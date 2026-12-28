"""Discrete sample rings on the source cut. All three scales retain the complete paper hull."""
from leather import root
import json
import numpy as np
g=root/'Game'
src=json.loads((g/'Hood.json').read_bytes())
sections=src['sections']
def rows(q,step):
    return np.unique(np.r_[np.arange(0,q,step),q-1])
def grid(ids,r,c,ri,ci):
    a=ids.reshape(r,c)[np.ix_(ri,ci)]
    return np.vstack([np.stack(t,2).reshape(-1,3) for t in [
        (a[:-1,:-1],a[:-1,1:],a[1:,1:]),(a[:-1,:-1],a[1:,1:],a[1:,:-1])]])
def disk(ids,r,c,rs,cs):
    a=ids[1:].reshape(r,c)[::rs,::cs]
    if (r-1)%rs:a=np.vstack([a,ids[1:].reshape(r,c)[-1,::cs]])
    tip=np.stack([np.full(len(a[0]),ids[0]),a[0],np.roll(a[0],-1)],1)
    a=np.c_[a,a[:,0]]
    # The outer band runs clockwise around the radial fan.
    return np.vstack([tip,grid(a,a.shape[0],a.shape[1],np.arange(len(a)),np.arange(a.shape[1]))[:,::-1]])
for level in (1,2):
    # All adjoining loops share their sample columns, including closed cap seams.
    far=level==2
    crown=rows(105,2 if far else 1)
    neck=rows(73,3 if far else 2)
    groups=[];tri=[];mats=[];cursor=0
    for k,m in sections:
        f=np.asarray(src['triangles'][cursor:cursor+m]);slot=src['slots'][cursor]
        cursor+=m
        ids=np.unique(f)
        if k in ('Brim_fleece','Indigo_nap','Waxed_linen_stitches'):continue
        if k=='Folded_paper_boat':
            faces=f
        elif k=='Blind_cap':
            edge=ids[crown[:-1]]
            faces=np.stack([edge,np.roll(edge,-1),np.full_like(edge,ids[-1])],1)
        elif k=='Weather_sea':
            faces=disk(ids,27,120,3 if far else 2,3 if far else 2)
        elif k in ('Weather_return','Polished_glass'):
            faces=disk(ids,34,144,3 if far else 2,3 if far else 2)
        elif k=='Spun_brass_bezel':
            meridian=[0,2,4,8,11,13,16,19,21,23,24] if far else [0,1,2,4,5,7,8,9,11,12,13,15,16,17,19,20,21,22,23,24]
            faces=grid(ids,25,145,meridian,rows(145,3 if far else 2))
        else:
            c=105 if k in ('Crown','Turned_indigo_facing','Crown_dart','Turned_wool_piping') else 73
            r=len(ids)//c
            if k=='Crown':
                ri=np.unique(np.r_[[0,1,3],rows(r,3 if far else 2),[47,49,51]])
            elif k in ('Neck_return_0','Neck_return_-1','Crown_dart','Turned_indigo_facing'):
                ri=rows(r,1)
            else:
                ri=rows(r,3 if far else 2)
            faces=grid(ids,r,c,ri,crown if c==105 else neck)
        # Keep the winding from the native section, not from its imported split normals.
        if k in ('Turned_indigo_facing','Gorget','Neck_return_-1','Spun_brass_bezel','Turned_wool_piping','Weather_sea','Polished_glass'):
            faces=faces[:,::-1]
        groups.append([k,len(faces)]);tri.append(faces);mats.extend([slot]*len(faces))
    keys,reverse=np.unique(np.vstack(tri),return_inverse=True)
    d={k:[src[k][idx]for idx in keys]for k in ('positions','normals','uv','weights')}
    d.update(triangles=reverse.reshape(-1,3).tolist(),slots=mats,sections=groups,bones=src['bones'])
    (g/('Hood_LOD%d.json'%level)).write_text(json.dumps(d,separators=(',',':')))
    print(level,len(keys),len(d['slots']),groups)
