"""Register only corrections from the approved post-release branches, outside the original author programs."""
from support16 import *
import numpy as np
def revised(g):
    return R.parent/'ReleaseSeal20261229'if g=='C-06'else W/MW/'SprintRelease_20261223'
def review_current(g):
    src=WORK/('SealCapture'if g=='C-06'else 'Capture');st=plan(g);dest=revised(g);folder=st/rel(dest)
    require(not dest.exists()and not folder.exists(),dest)
    m=baseline(g);manifest={};arts=record(g)
    def reg(p):
        name=rel(dest/p.name);manifest[name]=sha(p)
    def add(p):
        savecopy(p,folder/p.name,sha(p));reg(folder/p.name)
    def hash_at(route):
        p=UE/(route.removeprefix('/Game/')+'.uasset')
        require(p.is_file()and m[rel(p)]['sha256']==sha(p),p)
        return m[rel(p)]['sha256']
    if g=='C-06':
        meta=load(src/'seals.json')
        current=SEALS/'LowerSealAudit_20261229'
        sockets=load(current/'firelance_sockets_receipt.json')
        registered=load(current/'ue5_import_receipt.json')['static']
        for key,suffix in [('Exterior','ext'),('OpticClear','optic')]:
            row=meta[key];ref=registered['akm_firelance_'+suffix]
            require(row['hash']==hash_at(row['path']) and row['path']==ref['ue_path'],key)
            require(set(row['sockets'])==set(sockets[row['path']]['after'])and len(row['sockets'])==4,key)
            require(row['slots']==ref['slots']and len(row['tris'])==4 and row['tris']==ref['lod_tris'],(row,ref))
            require('Backup_PreTacticalRail'not in str(row['refs']),row)
        for p in [src/'Exterior.fbx',src/'OpticClear.fbx',src/'seals.json']:add(p)
        script=U/SEAL/'step4_seal_all_weapons_blender.py'
        manifest[rel(script)]=m[rel(script)]['sha256']
        result=meta
    else:
        captured=load(src/'mw19.json');doc=load(src/'profiles.json');table0=load(TRACKS/'catalog.json')
        frozen=load(HIST/'published.json');updates={};sources={};diff={}
        count=0
        for group,b in table0.items():
            for row in b['clips']:
                if 'sprint_'not in row['key']:continue
                key=group+'/'+row['key'];latest=captured[key]
                require(latest['path']==row['path'] and latest['hash']==hash_at(row['path']),key)
                require(sha(TRACKS/row['file'])==row['sha256'],key)
                changed=latest['hash']!=frozen[row['path']]['hash']
                require(changed==group.endswith('_prism') and latest['fps']==60 and row['keys']==latest['frames'],(key,latest,row))
                count+=1
                if changed:
                    # PRX-7H was authored from the corresponding vertical clip. Store only
                    # differing bone channels against that current, registered donor.
                    vertical=group.replace('_prism','_vertical')
                    base=next(x for x in table0[vertical]['clips'] if x['key']==row['key'])
                    require(table0[vertical]['bones']==b['bones']and base['keys']==latest['frames'],key)
                    with np.load(TRACKS/base['file'],allow_pickle=False)as t:
                        reference=np.concatenate([t[n]for n in ('pos','rot','scl')],axis=2).astype('<f4')
                    data=np.fromfile(src/latest['keys_file'],dtype='<f4').reshape(reference.shape)
                    require(np.isfinite(data).all()and np.abs(np.linalg.norm(data[:,:,3:7],axis=-1)-1.).max()<1e-4,key)
                    ids=np.where(np.any(reference!=data,axis=(0,2)))[0]
                    updates[key.replace('/','__')+'_bones']=ids.astype('<i4')
                    updates[key.replace('/','__')+'_curves']=data[:,ids,:]
                    latest['donor']=vertical;latest['pose_digest']=digest(data.tobytes());latest['changed_bones']=len(ids)
                    del latest['keys_file']
        require(len(updates)==36 and count==len(captured)==108,count)
        require(len(doc)==15,'15 protected profile entries')
        official=load(SP/'import-receipt.json')
        for k0,obj in doc.items():
            family,role=k0.split('/')
            require(obj['asset_hash']==hash_at(obj['profile'])==official['profiles'][family]['sha256'],k0)
            clip=obj['current'];fresh=obj['replayed']
            require(clip['base']==fresh['base'] and clip['duration']==fresh['duration'],k0)
            expected=next(z for z in official['profiles'][family]['refreshed']if z['role']==role)
            require(clip['base']==expected['base'] and obj['authored']==expected['authored']and clip['tracks'],k0)
            diff[k0]=dict(identical=clip==fresh,tracks=len(clip['tracks']),fresh=len(fresh['tracks']))
            sources[k0]=clip
        folder.mkdir(parents=True)
        np.savez_compressed(folder/'prism_channels.npz',**updates);reg(folder/'prism_channels.npz')
        for n,data in [('reference.json',captured),('profile_channels.json',sources)]:
            dump(folder/n,data);reg(folder/n)
        result=dict(count=count,current_prism=len(updates)//2,profiles=diff,unchanged_count=sum(v['identical']for v in diff.values()))
    info=dict(batch=BATCH,id=g,assets=manifest,current=rel(dest))
    dump(folder/'release.json',info);dump(arts/'active-sources.json',result)
    print(now(),g,len(manifest),str(result)[:510])
if __name__=='__main__':review_current(sys.argv[1])
