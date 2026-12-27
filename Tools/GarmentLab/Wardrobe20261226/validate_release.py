"""Check persisted sections, skin weights, skeletons and fitted route parity for an explicit revision."""
from metrics import *
from fittings import bundle
import csv
def profiles(ver):
    mo=read(batch/ver/'modular_outfits.json')
    base=read(batch/'Routed/modular_outfits.json')
    groups=read(batch/ver/'inventory.json')['sets']
    result={}
    for sex in ('Jason','Kaitlin'):
        active=rigged(mo,sex)
        old=rigged(base,sex)
        routes={}
        for driver,p in active['profiles'].items():
            rig=p['rig_profile']
            if rig==sex:continue
            if not disk(driver).is_file():raise ValueError(driver)
            assert old['profiles'][driver]==p
            straps=[]
            for g in groups:
                s,h=(active['items'][g['pieces'][i]]for i in (1,3))
                top=s['rig_meshes'][rig]
                hand=h['rig_meshes'][rig]
                skin=h.get('skin_meshes',{}).get(rig) or p.get('native_bare_skin') or p['base']
                for r in (skin,top,hand):
                    if not disk(r).exists():raise ValueError(r)
                hide=sorted(set(p.get('base_hide_materials',[])+s.get('covers',p.get('shirt_covers',[]))+h.get('covers',p.get('glove_covers',[]))))
                straps.append(dict(set=g['id'],base=key(skin),hidden=hide,shirt=key(top),glove=key(hand),glove_in_base=h.get('glove_in_base',False)and not p.get('separate_gloves',False)))
            routes[driver]=dict(rig=rig,sourceSections=p.get('hide_source_materials',[]),sets=straps)
        result[sex]=routes
        assert len(routes)==118 and len({x['rig']for x in routes.values()})==24
    if set(result['Jason'])!=set(result['Kaitlin']):raise ValueError('Body variant source mismatch')
    save(review/ver/'profiles.json',result)
def main(ver):
    output=review/ver
    old=read(review/'Before/metrics.json')
    new=read(output/'metrics.json')
    checks=[]
    bad=[]
    caution=[]
    archive=read(batch/ver/'inventory.json')
    def test(value,ref,label):
        if not value:bad.append([ref,label])
    for k,rec in archive['assets'].items():
        ref=rec['ref']
        test(k in new,ref,'missing readback')
        if k not in new:continue
        a=new[k]
        test(a['sha256']==rec['sha256'] and a['sha256']==sha(disk(ref)),ref,'package digest')
        test(a['lods']!=[],ref,'no mesh')
        for j,r in enumerate(a['lods']):
            test(r['finite'] and not r['invalid_bones'] and not r['unbound'],ref,'weights or coordinates LOD'+str(j))
            test(not r['null_slots'],ref,'missing section material LOD'+str(j))
            test(r['render']>0,ref,'empty level '+str(j))
    # R1 is the parent of the R2 sleeves with regenerated authored distance LODs.
    mids=read(review/'ArmsR1/metrics.json')
    retired={key(s['source'])for s in read(batch/'WorldR1/saved.json').values() if 'retain_liner' in s.get('reason',[])}
    fresh={}
    parts=['SleeveR1','WorldR1','DrapeR2','FacingR1']
    if ver!='ReviewR1':
        parts.append('WorldR2')
        mids.update(read(review/'ReviewR1/metrics.json'))
        retired.update(key(s['source']) for s in read(batch/'WorldR2/saved.json').values())
    if ver in ('ReviewR3','ReviewR4','ReviewR5','ReviewR6','ReviewR7','Release'):
        parts.append('NormalsR3')
        retired.update(key(s['source'])for s in read(batch/'NormalsR3/saved.json').values())
    if ver in ('ReviewR4','ReviewR5','ReviewR6','ReviewR7','Release'):
        parts.append('InsetR4')
        retired.update(key(s['source'])for s in read(batch/'InsetR4/saved.json').values()if key(s['source'])not in old)
    if ver in ('ReviewR5','ReviewR6','ReviewR7','Release'):
        parts.extend(['LevelsR5','FinishR5'])
        retired.update(key(s['source'])for s in read(batch/'FinishR5/saved.json').values())
        mids.update(read(review/'ReviewR4/metrics.json'))
        retired.update(key(s['source'])for s in read(batch/'LevelsR5/saved.json').values())
    if ver in ('ReviewR6','ReviewR7','Release'):parts.append('PiecesR6')
    if ver in ('Release','ReviewR7') and (batch/'PropsR7/saved.json').is_file():
        parts.append('PropsR7')
        mids.update(read(review/'ReviewR6/metrics.json'))
        retired.update(key(s['source'])for s in read(batch/'PropsR7/saved.json').values())
    for part in parts:
        for handle,s in read(batch/part/'saved.json').items():
            test(sha(disk(handle))==s['sha256'],handle,'file changed')
            if 'rig' not in s and s.get('change')not in ('world','display'):continue
            original=s.get('original',s['source']);h=key(handle)
            if h in retired:
                test(h in mids,handle,'intermediate not read')
                continue
            if h not in new:
                test(False,handle,'unreferenced')
                continue
            a=new[h];b=(old if key(original)in old else mids)[key(original)]
            if 'rig'in s or 'retain_liner' in s.get('reason',[]):
                _,levels=unpack(h)
                for j,l in enumerate(levels):
                    test((slots(l)==len(a['materials'])-1).any(),handle,'liner absent '+str(j))
            test(a['skeleton']==b['skeleton'] and a['bones']==b['bones'],handle,'bone identity')
            test(len(a['lods'])>=3,handle,'level count')
            srcslots=b['materials']
            for field in ('slot','asset'):
                test([m[field]for m in a['materials'][:len(srcslots)]]==[m[field]for m in srcslots],handle,'slot order '+field)
            if 'rig'in s:
                test(a['materials'][-1]['slot']=='Sewn_'+s['style'],handle,'liner slot')
                test(a['lods'][0]['render']>=b['lods'][0]['render']+s['added']-6,handle,'incomplete liner')
            if 'cloth'in s:
                test(s['cloth']['assets']==a['cloth_assets'] and s['cloth']['bound']==a['cloth_sections'],handle,'Cloth binding reload')
            if 'knit_cuff'in s.get('reason',[]):
                bones,levels=unpack(h)
                for i,l in enumerate(levels):
                    test(int((slots(l)==0).sum())>100,handle,'knit missing LOD'+str(i))
                test(a['lods'][0]['render']==b['lods'][0]['render'],handle,'grip changed')
            if 'normal_frame' in s.get('reason',[]):
                prev=mids[key(s.get('previous_frame') or s['source'])]
                i=s['level']
                test(a['lods'][i]['invalid_normals']==0,handle,'invalid tangent frame')
                oldarea=prev['lods'][i]['area_cm2']
                test(abs(a['lods'][i]['area_cm2']-oldarea)<max(.5,oldarea*.002),handle,'surface area changed')
                test(a['materials']==prev['materials'],handle,'material change')
                test(abs(a['lods'][i]['render']-prev['lods'][i]['render'])<=max(5,prev['lods'][i]['render']*.002),handle,'extra geometry')
            if 'structural_lod' in s.get('reason',[]):
                _,lv=unpack(h)
                panel=0 if 'FT_' in a['materials'][0]['slot'] else 1
                test(sum(int(ss[2])for ss in lv[2]['sec'] if ss[0]==panel)>4000,handle,'main panels dropped')
                test(abs(a['lods'][0]['render']-b['lods'][0]['render'])<30,handle,'unexpected base change')
            if s.get('change')=='world':fresh[original]=s['path']
            if a['lods'][-1]['render']>=a['lods'][0]['render']*.99:caution.append([handle,'distance reduction'])
            if any(q['invalid_normals']>o['invalid_normals']+5 for q,o in zip(a['lods'],b['lods'])):caution.append([handle,'normals'])
            if a['lods'][0]['degenerate']>b['lods'][0]['degenerate']+2:caution.append([handle,'degenerate triangles'])
            checks.append([original,s['path'],*([x['render']for x in b['lods']]),*([x['render']for x in a['lods']]),b['lods'][0]['invalid_normals'],a['lods'][0]['invalid_normals'],b['lods'][0]['degenerate'],a['lods'][0]['degenerate']])
    base=bundle(batch/'Routed');current=bundle(batch/ver)
    for sex,group in base.items():
        for category,x in group.items():
            now=current[sex][category]
            test(len(x)==len(now),category,'length')
            for a,z in zip(x,now):
                for field,v in a.items():
                    test(fresh.get(v,v)==z[field],str(v),category+' '+sex+' '+field)
    with (output/'mesh_changes.csv').open('w',newline='',encoding='utf-8-sig')as f:
        w=csv.writer(f);w.writerow(['原件','修订件','原近景','原中景','原远景','新近景','新中景','新远景','原无效法线','新无效法线','原退化面','新退化面']);w.writerows(checks)
    results=dict(packages=len(new),changed=len(checks),lods=sum(len(x['lods']) for x in new.values()),totals=np.sum(np.array([v[2:]for v in checks],dtype=np.int64),axis=0).tolist(),failures=bad,cautions=caution)
    save(output/'validation.json',results)
    print(results['packages'],results['changed'],results['totals'],'issues',len(bad),bad[:3],len(caution),caution[:3])
    profiles(ver)
    if bad:raise RuntimeError('Inspect validation.json')
if __name__=='__main__':main(sys.argv[1])
