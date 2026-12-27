"""Join live digests and receipts to the actual LOD, material, component and crafting reads."""
from close_stage import *
import csv,collections,re
def summary():
    close=review_dir
    info=read(close/'final.json');q=info['meshes']
    manifest=read(work/'Close27/manifest.json');active=manifest['assets'];edits=read(root/'applied.json')
    active.update(read(work/'Close27/linked.json'))
    assert not info['errors']and set(active)==set(q)
    current=[table(n)for n in ('player_body','modular_outfits','items')];pb,mo,items=current
    roster_before=work/'Close27'/manifest['run']
    assert roster()==sets and mo==read(roster_before/'modular_outfits.json')
    assert references(*current)==references(*read3('Contact27'))
    definitions=[it for g in sets for it in g['pieces']]+belts+bags+refset['tack']
    sources=read(roster_before/'items.json')
    for it in definitions:assert list(expand(sources[it]))==list(expand(items[it])),it
    for sex in rigs:
        rig=rigged(pb,sex);old=rigged(read(roster_before/'player_body.json'),sex)
        for field in ('outfits','head_equipment','body_mesh','default_head'):
            assert rig[field]==old[field],field
    fingers=read(prod/'Characters/BareSkinV10_20261226/ActionAudit/LOD6/published.json')
    hand={key(r['path']):r['after']for r in fingers.values()}
    assert all(hand[key(x)]==active[key(x)]['sha256'] for x in manifest['changed'])
    oldmap=read(ac/'Contact27/original151.json')
    assert len(oldmap)==151 and {key(a['original'])for a in oldmap}==ids
    for old in oldmap:
        for entry in old['targets']:
            k=key(entry['current'])
            assert entry['hash']==active[k]['sha256']
            entry['active_sha256']=q[k]['sha256']
    save(close/'chain151.json',oldmap)
    stable=0
    for k,r in q.items():
        p=disk(r['ref'])
        if sha(p)!=r['sha256']:raise RuntimeError('Newer version '+r['ref'])
        if k in edits:assert edits[k]['final']==r['sha256']
        else:assert active[k]['sha256']==r['sha256']
        assert r['slots']and all(r['slots'])
        assert all(z['tris']>0 and z['render_vertices']>0 for z in r['lods'])
        if r['kind']=='SM':assert all(z['actual']==z['tris']for z in r['lods'])
        assert all(lo['tris']<=hi['tris']for hi,lo in zip(r['lods'],r['lods'][1:]))
        if r['nanite']:assert all(info['materials'][m]['nanite']for m in r['slots'])
        stable+=p.stat().st_size
    counts=Counter((r['kind'],len(r['lods']),r['nanite'])for r in q.values())
    levels=sum(len(r['lods']) for r in q.values())
    removed={x[name].split('.')[0] for sex in rigs for x in rigged(pb,sex)['outfits'].values()for name in ('world_static_mesh','inventory_static_mesh')if name in x}
    known=read(review/'Folio/catalog.json')
    assert len(known['spreads'])==len(set(known['spreads'])) and all(disk(x).is_file()for x in known['spreads'])
    recipes={r['output']:r for r in table('tailoring-recipes')['recipes']}
    groups=[];first=[]
    for g in sets:
        plan=items['craft_plan_tailor_set_'+g['id']]
        assert plan['craft_outputs']==g['pieces']
        for it in g['pieces']:
            rec=recipes[it]
            assert rec['id']=='tailor_'+it and len(rec['outline'])>3 and (DATA/items[it]['ue_icon']).exists()
            assert any(a.endswith('/T_Workshop_'+it)for a in known['spreads']),it
        assert any(a.endswith('/T_Workshop_set_'+g['id'])for a in known['spreads'])
        for sex in rigs:
            apparel=rigged(mo,sex)
            for rig in manifest['rigs']:
                refs=[apparel['items'][g['pieces'][i]]['rig_meshes'][rig]for i in [1,3]]
                gear=[q[key(x)]for x in refs]
                first.append(dict(set=g['id'],rig=rig,sex=sex,shirt=refs[0],glove=refs[1],levels=[len(x['lods'])for x in gear]))
            entities=manifest['wear'][sex][g['id']]
            parts=[q[key(r)] for role,r in entities.items()if role!='owner']
            groups.append(dict(group=g['id'],rig=sex,tiers=[sum(p['lods'][min(i,len(p['lods'])-1)]['tris']for p in parts)for i in range(3)]))
    assert len(first)==624
    save(close/'rigs.json',dict(first_person=first,sets=groups))
    orders=(close/'tailor.txt').read_text(encoding='utf-8-sig').splitlines()
    assert 'failed=0 'in orders[-1]and all(row.startswith('PASS ')for row in orders[:-1])
    capacity=(close/'capacity_checks.txt').read_text(encoding='utf-8-sig').splitlines()
    assert 'failed=0'in capacity[-1]
    contact=read(close/'native_contacts.json');life=read(close/'native_lifecycle.json')
    before=contact_map('Contact27');now=contact_map('Close27')
    assert contact['passed'] and contact['gravity_movement_check']and life['passed'] and set(before)==set(now)and len(now)==210
    assert set(now)=={(r['rig'].capitalize(),r['item'],r['shirt']) for r in life['cases']}and len(life['cases'])==210
    assert all(all(row[x]for x in ('passed','smoothed_correction','visible_teleport_reset','unequip_clear','shirt_rebind')) for row in life['cases'])
    for k,r in now.items():
        assert all(r[n] for n in ('gravity_applied','stop_settled','separation_within_limit'))
        assert r['selected_resource_count']==1+int(bool(r['rigid_mesh'])),(k,r['selected_resource_count'])
        assert (r['harness'],r['rigid_mesh'])==(before[k]['harness'],before[k]['rigid_mesh'])
    cases=[sum(x['selected_resource_count']for x in t.values())for t in (before,now)]
    def csvfile(name,header,rows):
        with (close/name).open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.writer(f);w.writerow(header);w.writerows(rows)
    def classify(r):
        ref=r['ref']
        if r['nanite']:return '沿用 Nanite，已核对母材质'
        if len(r['lods'])<3:
            if 'Arrow'in ref:return '箭杆小件，保留近景'
            if r['kind']=='SM':return '仅展示或备用，保留原始轮廓'
            if 'BackpackFit'in ref:return '保留原背带，候选未通过保真约束'
            return '共用角色、备用手部或马匹，独立制作链'
        return '蒙皮与动态形变使用 LOD'if r['kind']=='SK'else '移动挂件、拾取或展示使用 LOD'
    csvfile('meshes.csv',['类型','游戏路径','Nanite','回退比例','层级','三角面（Nanite 为回退面）','渲染顶点','屏占比','分段','简单碰撞','凸包','碰撞模式或骨骼物理资产','布料数','材质槽','RT支持','处理','本次改动','正式SHA256'],[
        [r['kind'],r['ref'],int(r['nanite']),r['fallback']if r['nanite']else '',len(r['lods']),*[' / '.join(str(s[f])for s in r['lods'])for f in ('tris','render_vertices','screen','sections')],r.get('simple',''),r.get('convex',''),r.get('collision',r.get('physics','')),r.get('cloth',''),len(r['slots']),r['rt'],classify(r),edits.get(k,{}).get('kind',''),r['sha256']]for k,r in q.items()])
    T=info['textures']
    csvfile('textures.csv',['路径','宽','高','上限','压缩','禁止流送','虚拟纹理','Mip','偏移','组'],[[k,*[r[f]for f in ['w','h','max','compression','never','virtual','mips','bias','group']]]for k,r in T.items()])
    csvfile('materials.csv',['材质','母材质','Nanite支持','骨骼支持','混合','双面'],[[k,r['base'],r['nanite'],r['skinned'],r['blend'],r['two_sided']]for k,r in info['materials'].items()])
    geom=read(work/'Close27/geometry.json')
    updated=[k for k,r in edits.items()if r['kind']=='web']
    sums=[sum(geom[k]['old'][min(i,len(geom[k]['old'])-1)]for k in updated)for i in range(3)]
    new=[sum(q[k]['lods'][i]['tris']for k in updated)for i in range(3)]
    output=dict(model_count=len(q),tiers=levels,size_bytes=stable,LOD={str(k):v for k,v in counts.items()},matched_hand_revisions=len(manifest['changed']),overlap151=len(oldmap),originals_mapped=sum(len(x['targets'])for x in oldmap),
        edited=Counter(r['kind']for r in edits.values()),edited_web_tris_before=sums,edited_web_tris_after=new,
        load_counts=cases,unneeded_static_bytes=sum(disk(r).stat().st_size for r in removed),components=len(now),lifecycle=len(life['cases']),
        materials=len(info['materials']),textures=len(T),large_textures=sum(max(v['w'],v['h'])>=4096 for v in T.values()),large_unstreamed=[k for k,r in T.items()if max(r['w'],r['h'])>=2048 and r['never']],arm_bindings=len(first),arm_levels=Counter(str(q['levels'])for q in first),
        tailoring=orders[-1],capacity=capacity[-1],pages=len(known['spreads']),guard_pages=[s for s in known['spreads'] if 'priestess_guard'in s],guard=[r for r in groups if r['group']=='priestess_guard'])
    save(close/'summary.json',output)
    print('CARRY_LIVE',str(output)[:1180])
if __name__=='__main__':summary()
