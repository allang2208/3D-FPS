"""Validate RSH-12 local attachment frames against the signed production channels, including DW715 donors."""
from inventory import *
from foregrips import supported_rules
import numpy as np
def main():
    data=load(TEMP/'matrix.json')
    code=(SRC/'Weapons/RSH12ForegripAssets.cpp').read_text('utf-8-sig')
    setup=(SRC/'Weapons/M4HandstopVisual.cpp').read_text('utf-8-sig').split('if(IsRSH12Weapon())',1)[1].split('return;',1)[0]
    def xyz(var):
        return np.array([float(x.strip().rstrip('f')) for x in code.split('const FVector '+var+'(',1)[1].split(')',1)[0].split(',')])
    front=xyz('Forward');top=xyz('Up');origin=xyz('Origin')
    check('Origin+Forward*.094f+Up*.0194712f'in code and 'FVector(.01f)'in code and 'TEXT("WPN_root")'in code,'attachment changed')
    canonical=np.stack([front,np.cross(top,front),top],axis=1)
    check(abs(np.linalg.det(canonical)-1)<1.e-5 and abs(np.dot(front,top))<1e-6,'bad basis')
    contact=origin+front*.094+top*.0194712
    src={}
    for g in ['HG05','HG06']:
        rel=load(MASTER/(GUNS[int(g[-1])-1]+'.json'))['release']
        for a in rel['animations'].values():src[a['asset']]=(rel,a)
    refs=supported_rules(data)
    poses={};summary={}
    for key,ent in refs.items():
        variant=key.split('/')[-1]
        mesh=data['options'][key]['resources'][0]
        family=variant.replace('_foregrip','').replace('_handstop','')
        check(variant in setup and mesh=='/Game/Weapons/RSH12/Foregrips20261004/Meshes/SM_RSH12_'+family,key)
        ent['mesh']=mesh
    for label,c in data['handContracts'].items():
        if c['host']!='HG06':continue
        host=data['bodies']['HG06'][c['primaryMesh']]
        check('wpn_root'in [k.lower() for k in host['bones']],label)
        frames=0
        for p,g in c['relatedClips'].items():
            rel,a=src[p]
            check(host['skeleton']==a['skeleton'],p)
            bones=rel['rigs'][a['body']]['bones']
            i=next(n for n,k in enumerate(bones)if k.lower()=='wpn_root')
            f=DATA.parents[1]/a['file'].removeprefix('FData/')
            check(filehash(f)==rel['sources'][a['file']],f)
            with np.load(f,allow_pickle=False)as z:
                indices=list(z['varying'])
                root=z['keyed'][:,indices.index(i)] if i in indices else np.repeat(z['reference'][i:i+1],a['keys'],axis=0)
            q=root[:,3:7].astype(float)
            check(root.shape==(a['keys'],10)and np.isfinite(root).all(),p)
            check(np.max(abs(np.linalg.norm(q,axis=1)-1))<1.e-3,p)
            vector=root[:,7:10]*contact
            xyz=q[:,:3];w=q[:,3:4]
            v=2*np.cross(xyz,vector)
            qrot=vector+w*v+np.cross(xyz,v)
            attached=root[:,0:3]+qrot
            check(np.isfinite(attached).all(),p)
            error=np.max(abs(np.linalg.norm(attached-root[:,0:3],axis=1)-np.linalg.norm(vector,axis=1)))
            check(error<1.e-5,p)
            poses[p]=dict(owner=g,keys=a['keys'],minAbsScale=float(np.min(abs(root[:,7:10]))),maxLocalDistanceError=float(error))
            frames+=a['keys']
        summary[label]=dict(mesh=c['primaryMesh'],channels=len(c['relatedClips']),keys=frames)
    print(summary,len(poses),sum(x['keys'] for x in poses.values()),sum(x['minAbsScale']<.0001 for x in poses.values()))
    save(OUT/'RSH12-frames.json',dict(scope='Local WPN_root relative mount in signed clip channels. No world contact or controller test.',frames=poses,hosts=summary,seat=contact.tolist(),axes=canonical.tolist(),options=refs))
if __name__=='__main__':main()
