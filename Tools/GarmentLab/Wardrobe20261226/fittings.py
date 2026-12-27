"""Enumerate 13×13×13 combinations for both rigs in the game's exact shirt and cuff priority order."""
from inventory import *
def bundle(root):
    m=read(root/'modular_outfits.json')
    b=read(root/'player_body.json')
    spec=read(root/'inventory.json')
    report={}
    for sex in ('Jason','Kaitlin'):
        it=rigged(m,sex)['items']
        body=rigged(b,sex)
        combinations=[]
        belts=[];bags=[]
        for g in spec['sets']:
            s=g['pieces'][1]
            shirt=it[s]
            for bag in spec['bags']:
                q=body['outfits'][bag]
                mesh=q.get('world_mesh_by_shirt',{}).get(s,q.get('world_mesh'))
                bags.append(dict(top=s,item=bag,ref=mesh,mode='shirt' if s in q.get('world_mesh_by_shirt',{}) else 'base'))
            for belt in spec['belts']:
                q=it[belt]
                beltfit=q.get('shirt_fit_meshes',{}).get(s,q)
                belts.append(dict(top=s,item=belt,ref=beltfit['rig_meshes'][sex],owner=beltfit['owner_body_meshes'][sex],mode='shirt' if beltfit!=q else q.get('fit_reference','bare')))
            for bottom in spec['sets']:
                p=bottom['pieces'][2]
                for footwear in spec['sets']:
                    f=footwear['pieces'][4]
                    chosen=it[p].get('shoe_fit_meshes',{}).get(f,{}).get(sex)
                    leg=chosen or it[p]['rig_meshes'][sex]
                    fit=None
                    for name,entry in [('mesh',shirt.get('pants_mesh_fit_meshes',{}).get(leg)),('item',shirt.get('pants_fit_meshes',{}).get(p)),('tucked',shirt.get('pants_fit_default')),('base',shirt)]:
                        if entry and entry.get('rig_meshes',{}).get(sex):
                            fit=entry
                            break
                    inner=shirt.get('underlayer_meshes',{})
                    shoes=it[f]['rig_meshes'][sex]
                    default=shirt.get('pants_underlayer_default',{})
                    trousers=inner.get(leg,default.get('shoe_fit_meshes',{}).get(f,{}).get(sex) or default.get('rig_meshes',{}).get(sex) or leg)
                    combinations.append(dict(top=s,bottom=p,footwear=f,world=fit['rig_meshes'][sex],
                      owner=fit.get('owner_body_meshes',{}).get(sex) or shirt.get('owner_body_meshes',{}).get(sex),
                      trousers=trousers,shoe=inner.get(shoes,shoes),mode=name,cuff='fitted' if chosen else 'standard'))
        report[sex]=dict(matches=combinations,belts=belts,bags=bags)
    return report
def main(ver):
    root=batch/ver
    data=bundle(root)
    inv=read(root/'inventory.json')['assets']
    issues=[]
    for sex,groups in data.items():
        for role,rows in groups.items():
            print(sex,role,len(rows),collections.Counter(x['mode'] for x in rows))
            for r in rows:
                for k,v in r.items():
                    if v and v.startswith('/Game/') and key(v) not in inv:issues.append([sex,role,k,v])
    save(review/ver/'fittings.json',dict(routes=data,unrecorded=issues))
    if issues:raise ValueError(issues[:2])
if __name__=='__main__':main(sys.argv[1])
