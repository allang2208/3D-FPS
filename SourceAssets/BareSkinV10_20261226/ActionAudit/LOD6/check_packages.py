"""Gate a staged batch on the original high-detail render buffers; do not silently replace a changed source."""
from measure import *
from snapshot import R
import shutil
live=load(V/'live.json')
routes=load(V/'routes.json')
glove='b637484e22b6'
blue='f60705e531cd'
def catalog():
    backups={}
    for group in ['bakeTest','bakeNative','bakeMain','bakeSingle','bakePrecision','bakeGlove']:
        for k,meta in load(V/(group+'-before.json')).items():
            if k in backups:assert meta==backups[k]
            backups[k]=meta
    picks={}
    for group,name in [('bakeTest','trials'),('bakeMain','auto'),('bakeNative','more'),('bakePrecision','precision'),('bakeSingles','singles')]:
        for line in (V/(group+'.txt')).read_text().splitlines():
            k,n=line.split(' ')
            assert backups[k]['path']==n
            picks[k]=dict(**backups[k],batch=name)
    for txt,part in [('bakeJoints','fixes'),('bakeRescue','rescue'),('bakeRedo','redo'),('local','policies')]:
        if not (V/(txt+'.txt')).exists():continue
        for line in (V/(txt+'.txt')).read_text().splitlines():
            k,n=line.split(' ')
            assert picks[k]['path']==n
            picks[k]['batch']=part
    assert len(picks)==192
    if (V/'renewed.json').exists():
        for k,r in load(V/'renewed.json').items():
            assert picks[k]['path']==r['path']
            picks[k]=dict(r,batch='pitFinal')
    if (V/'blue-confirmed.json').is_file():
        picks[blue]=dict(load(V/'bakeBlue-before.json')[blue],batch='blueBake')
    return picks
def pairs(k,run):
    return (V/('outfits' if k in (glove,blue) else 'pitLater' if run=='pitFinal' else 'pitPre' if run=='pitBake' else 'survey')/'data'/(k+'.bin'),V/run/'data'/(k+'.bin'))
def audit(k,run,pre=None):
    fn,post=pairs(k,run)
    if pre:fn=V/pre/'data'/(k+'.bin')
    a,b=read(fn),read(post)
    r=metrics(b);r['before_hash']=sha(fn);r['after_hash']=sha(post)
    r['preserved']=compare(a,b)
    bad=problems(r,k==glove)
    if len(b.lod)!=max(len(a.lod),3):bad.append('lod-count')
    if len(b.lod)>len(a.lod)and len(a.lod)!=1:bad.append('extra-level')
    for what,ok in r['preserved'].items():
        if what not in ('tier_count','skin') and not ok:bad.append('lod0-'+what)
    if not r['preserved']['skin']:
        x=a.lod[0].v;y=b.lod[0].v
        if len(x)!=len(y):bad.append('vertex-count')
        else:
            for field in ('n','p','id','j','w'):
                if not np.array_equal(x[field],y[field]):bad.append('lod0-'+field)
            if len(x):
                diff=np.abs(x['uv']-y['uv'])
                r['max_uv_delta']=float(diff.max())
                if not np.array_equal(x['uv'],y['uv'].astype('f2').astype('f4')) and diff.max()>.00050:bad.append('uv-remap')
    if k!=glove:
        for x in b.lod[1:]:
            t=active(b.lod[0])-active(x)
            missing=[n for n in sorted(t)if ('Wrist'in n or 'Elbow'in n) and len(b.lod[0].m[n])>10]
            if missing:bad.append(f'{x.l}-joint-'+','.join(missing))
        for i,(old,new)in enumerate(zip(a.lod,b.lod)):
            if old.screen!=new.screen:bad.append('screen')
            if abs(old.ratio-new.ratio)>1e-5:
                restored=active(new)-active(old)
                if not (i>0 and new.ratio>old.ratio and new.ratio<b.lod[i-1].ratio and
                        (any(n.startswith(('JC_Elbow','JC_Wrist')) for n in restored) or (any(s.flat for s in old.parts if s.skin)and not any(s.flat for s in new.parts if s.skin)))):bad.append('ratio')
            if len(new.t)and len(old.t)and not (.85<=r['levels'][i]['area']/r['levels'][0]['area']<=1.15):bad.append(f'{i}-area')
            if r['levels'][i]['degenerate'] and not any(q.tiny for q in old.parts):bad.append(f'{i}-new-degenerate')
    r['faults']=bad
    return r
def stage(names):
    out={};missing=[]
    for k,meta in catalog().items():
        name=meta['batch']
        if names and name not in names:continue
        f=V/name/'assets'/(k+'.uasset')
        if not f.is_file()or not(V/name/'data'/f'{k}.bin').exists():missing.append(k);continue
        row=audit(k,name)
        row['sha']=sha(f);row['batch']=name
        out[k]=row
    print('checked',len(out),'pending',len(missing),'faults',sum(bool(x['faults'])for x in out.values()),'UV rounding',sum(x.get('max_uv_delta',0)>0 for x in out.values()))
    for k,r in out.items():
        if r['faults']:print(k,r['path'].split('.')[-1],r['faults'])
    save(V/('stage-'+('-'.join(names)if names else 'all')+'.json'),out)
if __name__=='__main__':stage(sys.argv[1:])
