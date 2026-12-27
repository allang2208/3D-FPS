"""Tuck the continuous trouser underlayer inside the authored skirt, preserving knee and shoe hand-offs."""
from metrics import *
def smooth(t):
    u=np.clip(t,0.,1.)
    return u*u*(3.-2.*u)
if __name__=='__main__':
    folder=source/'WorldR1/Collars'
    patch=read(folder/'secondary.json')
    jobs=read(batch/'WorldR1/jobs.json')
    total=0
    for k,t in sorted(jobs.items(),key=lambda i:'c17dd520' not in i[1]['ref']):
        ref=t['ref']
        if 'RobeInner' not in ref or t['policy']=='sleeve':continue
        if t['type']!='SkeletalMesh' or 'underlayer_meshes' not in t['role']:continue
        sex=t['role'].split('/')[0];female=sex=='Kaitlin'
        b,a=unpack(k,True)
        v=a['v'].astype(float)
        hip=np.array(next(j['tf'][:3]for j in b if j['name']=='pelvis'))
        x=v[:,:2]-hip[:2]
        dist=np.sqrt((x**2).sum(1))
        limit=(1.97 if female else 1.72)*smooth((v[:,2]-37.)/24.)*smooth((105.-v[:,2])/10.)
        layer=np.minimum(.145*dist,limit)
        move=np.column_stack([-x*layer[:,None]/np.maximum(.0001,dist[:,None]),np.zeros(len(v))])
        keep=layer>.0001
        if not keep.any():continue
        sel=np.unique(np.column_stack([v[keep],move[keep]]).astype('<f4'),axis=0)
        f=folder/(k+'.fit')
        sel.tofile(f)
        patch[k]=dict(sex=sex,style='RobeInner',points=len(sel),max_mm=round(float(layer.max())*10.,2),patch=sha(f),donor=t['sha'])
        total+=1
        save(folder/'secondary.json',patch)
    print(total,'inner pant variants')
