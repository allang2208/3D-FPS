"""Reproject reduced webbing against the retained torso maps using each saved native motion field."""
from close_verify import *
from surface import poses,lbs,weights,slots
from fit_scan import sampling,fields,sample,raster,fill,STEP
from functools import lru_cache
@lru_cache(maxsize=20)
def env(sex,gid,pose):
    return fields('Contact27' if (sex=='Kaitlin'and gid=='blue_mage')else 'Before',sex,next(g for g in sets if g['id']==gid),pose)
def section(sex,a,b,mask,pose,info,field):
    v=a['v'].astype(float)
    if pose!='rest':
        delta,hip,sp=poses(sex,pose)
        inv=np.linalg.inv(sp)
        v=lbs(a['v'],weights(a),np.array([inv@delta.get(x['name'],np.eye(4))for x in b]))
    f=np.array(info['current_and_previous_wpo'])
    v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
    offset=7 if sex=='Kaitlin'else 0
    sel=(mask<.08)&(v[:,2]>100-offset)&(v[:,2]<152-offset)
    top=(v[:,2]>133.-offset)&(np.abs(v[:,1])<10.5)&(np.abs(v[:,0])>5.0)&(np.abs(v[:,0])<16.)
    rad=sample(field['radial'],v)
    gap=np.linalg.norm(v[:,:2],axis=1)-rad
    h=raster(fill(field['top']),(v[:,0]+22.)/STEP,(v[:,1]+18.)/STEP)
    crown=np.where(sel&top&(h>113.-offset),v[:,2]-h,np.nan)
    return dict(strap=sampling(gap[sel&~top&(rad>2.)]),saddle=sampling(np.where(rad>2.,np.maximum(crown,gap),crown)))
def check():
    proof=read(work/'Close27/geometry.json')
    contacts=contact_map('Contact27')
    out={}
    for sex in rigs:
        for g in sets:
            for item in bags:
                q=contacts[sex,item,g['pieces'][1]]
                k=key(q['harness'])
                if k not in jobs or proof[k]['issues']:continue
                b,levels=from_stage(k)
                mask=np.fromfile(directory/(k+'.rgba'),'u1').reshape(-1,4)[:,2].astype(float)/255.
                for pose in ['rest','Rifle.Idle','Crouch.Idle']:
                    f=env(sex,g['id'],pose);start=0
                    for j,a in enumerate(levels):
                        end=start+len(a['v'])
                        row=section(sex,a,b,mask[start:end],pose,q,f)
                        out.setdefault(pose+'_LOD'+str(j),{})['/'.join([sex,g['id'],item])]=dict(key=k,**row)
                        start=end
    notes={}
    def rate(v):return v.get('penetrating',0)/max(v['n'],1)
    for label,rows in out.items():
        previous=read(art/'Contact27/Measurements'/(label+'.json'))
        for name,row in rows.items():
            for part in ('strap','saddle'):
                a=previous[name][part];z=row[part]
                if label.endswith('LOD0')and a!=z:raise RuntimeError((label,name,a,z))
                if rate(z)>rate(a)+.025 or z.get('low',0)<a.get('low',0)-.65:
                    notes.setdefault(row['key'],[]).append(dict(case=name,label=label,part=part,prior=a,candidate=z))
    save(work/'Close27/contact.json',dict(cases=out,inspect=notes))
    print('CARRY_STAGE_CONTACT',len(out),sum(len(r)for r in out.values()),len(notes))
if __name__=='__main__':check()
