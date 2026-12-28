from roster import *
from detail import check
import csv
def analyze(run='scan12',refresh=None):
    d=V/run
    assert (d/'exit.txt').read_text('utf-8-sig').strip()=='0'
    ref=load(S/'roster.json')
    assert all(r['exists'] for r in ref.values())
    active=load(L/'paths.json')
    h=load(L/'current-mesh-hashes.json')
    pubs=load(L/'published.json')
    baseline=load(S.parent/'LOD6/Results.json')
    previous=load(D/'Closeout7/inventory.json')['meshes']
    revised={x['path']:x for x in load(S.parent/'Topology11/Results.json').values()}
    rows={}
    lines=(d/'saved.tsv').read_text('utf-8-sig').splitlines()
    provenance={run:sha(d/'saved.tsv')}
    if refresh:
        extra=V/refresh
        assert (extra/'exit.txt').read_text('utf-8-sig').strip()=='0'
        assert (extra/'module.txt').read_bytes()==(d/'module.txt').read_bytes()
        fresh=(extra/'saved.tsv').read_text('utf-8-sig').splitlines()
        keys={x.split('\t')[1] for x in fresh if x.startswith('M\t')}
        assert keys=={k for k,r in ref.items() if r['role']=='added'}
        lines=[s for s in lines if s.split('\t')[1] not in keys]+fresh
        provenance[refresh]=sha(extra/'saved.tsv')
    for line in lines:
        kind,k,*f=line.split('\t')
        if kind=='M':
            assert k in ref and ref[k]['path']==f[0] and k not in rows
            rows[k]=dict(path=f[0],role=ref[k]['role'],published=k in pubs,**dict(zip(('nanite','enabled','nanite_data','lods','slots','bodies','shapes','convex','bones','morphs'),map(int,f[1:11]))),levels=[],materials=[])
        elif kind=='L':
            rows[k]['levels'].append(dict(screen=float(f[-2]),hysteresis=float(f[-1]),**dict(zip(('level','vertices','triangles','sections','uv_channels','morphs','joint','wrist','elbow','invalid_slot','auto_morph'),map(int,f[:-2])))))
        elif kind=='S':
            rows[k]['materials'].append(f[-1])
    assert set(rows)==set(ref)
    assert set(active)==set(k for k,r in rows.items()if r['role'] in ('hand','glove'))
    issues=defaultdict(list)
    for k,r in rows.items():
        levels=r['levels']
        if r['nanite'] or r['enabled'] or r['nanite_data']:issues[k].append('Nanite')
        if not levels or len(levels)!=r['lods']:issues[k].append('LOD count')
        for l,q in enumerate(levels):
            if not q['uv_channels'] or q['invalid_slot'] or not q['triangles'] or not q['vertices']:issues[k].append('invalid geometry/slot')
            if l and q['screen']>=levels[l-1]['screen']:issues[k].append('non-descending screen')
            if l and q['triangles']>levels[l-1]['triangles']:issues[k].append('triangle growth')
            if q['wrist']!=levels[0]['wrist'] or q['elbow']!=levels[0]['elbow']:issues[k].append('joint loss')
        if r['role']=='legacy':continue
        if r['lods'] not in (3,4):issues[k].append('LOD count')
        if r['shapes']:issues[k].append('collision')
        if k in active:
            assert r['path']==active[k]
            b=previous[k]
            if b['slots']!=r['materials']:issues[k].append('material changed')
            if len(b['levels'])!=len(levels):issues[k].append('LOD changed')
            for old,cur in zip(b['levels'],levels):
                if r['path'] in revised:
                    new=revised[r['path']]['new'][cur['level']]
                    if any(new[t]!=cur[t]for t in ('vertices','triangles')) or abs(cur['screen']-new['screen'])>1e-5 or cur['morphs']!=new['active']:issues[k].append('T11 changed')
                    if any(cur[t]!=old[t] for t in ('uv_channels','elbow','wrist')):issues[k].append('hand data changed')
                elif any(old[t]!=cur[t]for t in cur):issues[k].append('level changed')
            r['sha256']=h[k]
        else:r['sha256']=sha(P/'Content'/(r['path'][6:]+'.uasset'))
    stats={}
    for category,groups in {'accepted':['hand','glove'],'new':['added'],'old':['legacy'],'all':['hand','glove','added','legacy'],'published':['hand','glove']}.items():
        meshes=[r for r in rows.values()if r['role'] in groups and (category!='published'or r['published'])]
        levels=[q for r in meshes for q in r['levels']]
        stats[category]=dict(models=len(meshes),distribution=dict(Counter(r['lods']for r in meshes)),levels=len(levels),nanite=sum(r['nanite']for r in meshes),activeNanite=sum(r['enabled']for r in meshes),naniteData=sum(r['nanite_data']for r in meshes),physics=sum(r['shapes']for r in meshes),invalid_slots=sum(q['invalid_slot'] for q in levels),no_uv=sum(q['uv_channels']==0 for q in levels),morphs=sum(r['morphs']>0 for r in meshes))
    print(stats)
    print('issues',len(issues),[(rows[k]['path'].split('/')[-1],v)for k,v in issues.items()][:14])
    print('new',[(r['path'].split('/')[-1],r['morphs'],[l['triangles']for l in r['levels']])for r in rows.values() if r['role']=='added'])
    return dict(provenance=provenance,reader=(d/'module.txt').read_text('utf-8-sig').strip(),tsv=sha(d/'saved.tsv'),stats=stats,issues=dict(issues),meshes=rows)
def export():
    data=analyze('scan12',sys.argv[1] if len(sys.argv)>1 else None)
    if (S/'gold-installed.json').is_file():
        receipt=S/('revised-gold-installed.json' if (S/'revised-gold-installed.json').exists()else 'gold-installed.json')
        for g in load(receipt).values():
            k=next(k for k,t in data['meshes'].items()if t['path']==g['path'])
            if data['meshes'][k]['sha256']!=g['current']:
                assert len(sys.argv)>1 and sys.argv[1]=='refreshac' and receipt.name=='gold-installed.json'
                print('new mesh since first correction',k)
                continue
            assert all(q['joint']==8 and q['elbow']==4 and q['wrist']==4 for q in data['meshes'][k]['levels'])
    geo=check()
    assert not geo['differences']
    assert set(snapshot())==set(data['meshes'])
    for k,r in load(L/'published.json').items():assert data['meshes'][k]['sha256']==r['after']
    output=Path(str(V.resolve().parent).replace('ArtProduction','ArtReviews'))
    output.mkdir(exist_ok=True,parents=True)
    save(output/'meshes.json',data)
    save(S/'mesh-summary.json',dict(stats=data['stats'],issues=data['issues'],sha256=data['provenance'],reader=data['reader']))
    with (output/'levels.csv').open('w',encoding='utf-8-sig',newline='') as fh:
        w=csv.writer(fh)
        w.writerow('范围,资产包,已修复包,Nanite设置,有效开关,Nanite数据,层级,顶点,三角面,分段,UV通道,有效形变,腕部形变,肘部形变,无效材质,切换阈值,回差,碰撞形状'.split(','))
        label={'hand':'手部载体','glove':'手套','added':'后续配置源枪体','legacy':'历史源'}
        for r in data['meshes'].values():
            for q in r['levels']:w.writerow([label[r['role']],r['path'],int(r['published']),r['nanite'],r['enabled'],r['nanite_data'],*[q[t]for t in ('level','vertices','triangles','sections','uv_channels','morphs','wrist','elbow','invalid_slot','screen','hysteresis')],r['shapes']])
if __name__=='__main__':export()
