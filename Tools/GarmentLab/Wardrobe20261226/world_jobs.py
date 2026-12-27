"""Prioritize live world/owner shapes and derived trousers. Preserve original LOD0 and material indices."""
from inventory import *
def plan(ver='Before'):
    spec=read(batch/ver/'inventory.json')
    stats=read(review/ver/'metrics.json')
    own={q for g in spec['sets'] for q in g['pieces']}
    collars=read(source/'WorldR1/Collars/fits.json')
    jobs={}
    for k,a in spec['assets'].items():
        if k not in stats:continue
        hand=next((p for p in a['routes'] if '/ue_heavy_tactical_gloves/rig_meshes/' in p or '/ue_modern_tactical_gloves/rig_meshes/' in p),None)
        if hand:
            data=stats[k];sample=data['lods'][0]
            jobs[k]=dict(ref=a['ref']+'.'+a['ref'].split('/')[-1],sha=a['sha256'],type=data['type'],triangles=[x['render']for x in data['lods']],role=hand,policy='glove',why=['knit_cuff'],invalid_normals=sample['invalid_normals'],degenerate=sample['degenerate'])
            continue
        detail=stats[k];lv=detail['lods']
        if not lv:continue
        live=[p for p in a['routes'] if p.split('/')[0] in ('Jason','Kaitlin') and ('/FP/' not in p) and
              (p.split('/')[1] in own or p.split('/')[1] in {g['id']for g in spec['sets']})]
        if not live:continue
        if any('/rig_meshes/' in p and p.split('/')[-1] not in ('Kaitlin','Jason') for p in live) and not any(len(p.split('/'))==3 and not p.split('/')[1].startswith('ue_') for p in live):continue
        if not any('underlayer_meshes' in p or 'shoe_fit_meshes' in p or 'pants_' in p or p.split('/')[-1] in ('head','shirt','owner','pants','gloves','boots','Kaitlin','Jason') for p in live):continue
        hi=lv[0]['render'];lo=lv[-1]['render']
        why=[]
        if lv[0]['invalid_normals'] or lv[0]['degenerate']:why.append('surface')
        tiers='retain'
        if len(lv)<3 or (hi>8000 and lv[1]['render']>=.90*hi):
            why.append('repeat_lod');tiers='general'
        if hi>72000 and lo>hi*.45:
            why.append('dense_distance');tiers='general'
        if hi>180000 and lo>35000:
            why.append('heavy_distance');tiers='dense'
        if hi>420000:tiers='leather'
        if hi>95000 and detail['type']=='StaticMesh' and lo>18000:
            why.append('head_distance');tiers='dense'
        if any('underlayer_meshes' in p for p in live) and lo>34000 and hi>125000 and tiers!='leather':
            why.append('inner_distance');tiers='dense'
        if any(role.split('/')[1]=='ue_priestess_guard_legs' for role in live):
            why.append('front_waist')
            tiers='guard'
        if any(role.split('/')[1]=='ue_st6_tactical_boots' for role in live):
            why.append('ankle_edge')
            tiers='boots'
        if k in collars:why.append('collar')
        if not why:continue
        role=next((p for p in live if len(p.split('/'))==3 and not p.split('/')[1].startswith('ue_')),None)
        if not role:
            role=next((p for p in live if 'underlayer_meshes' in p),live[0])
        jobs[k]=dict(ref=a['ref']+'.'+a['ref'].split('/')[-1],sha=a['sha256'],type=detail['type'],triangles=[x['render']for x in lv],
            role=role,policy=tiers,why=why,invalid_normals=lv[0]['invalid_normals'],degenerate=lv[0]['degenerate'])
    armdata=read(review/'ArmsR1/metrics.json')
    for ref,v in read(batch/'SleeveR1/saved.json').items():
        if v.get('group') in ['ranger_field','workwear','archmage','observatory_scholar'] and (
                v['group']=='ranger_field' or (v['group']=='workwear' and v['rig']!='Body') or
                (v['group'] in ['archmage','observatory_scholar'] and v['rig'].startswith('Body'))):
            jobs[key(ref)]=dict(ref=v['path'],sha=v['sha256'],role='Shared/'+v['group']+'/FP/'+v['rig'],type='SkeletalMesh',
                triangles=[s['render']for s in armdata[key(ref)]['lods']],policy='sleeve',why=['retain_liner'],invalid_normals=0,degenerate=0)
    return jobs
if __name__=='__main__':
    jobs=plan()
    save(batch/'WorldR1/jobs.json',jobs)
    print('jobs',len(jobs),collections.Counter(t['policy']for t in jobs.values()))
    print('primary',collections.Counter(t['role'].split('/')[1]for t in jobs.values()))
