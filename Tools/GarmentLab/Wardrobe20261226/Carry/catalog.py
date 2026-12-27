"""Pair actual UE images by recorded camera, inspect encodings and link every source to all contexts."""
from binding import *
import csv,math
from PIL import Image,ImageStat
from refresh import collect
gallery=art/'Compare'
def make():
    gallery.mkdir(exist_ok=True,parents=True)
    collect()
    assert not read(cache/'pending_photos.json')['groups']
    quiver_config=read(ac/'After/modular_outfits.json')
    viewsheets={phase:read(art/phase/'Studio/cases.json') for phase in ('Before','After')}
    score={(v,p):read(cache/v/(p+'_LOD0.json'))for v in ['Before','After']for p in ['Rifle.Idle','Crouch.Idle']}
    before=read(ac/'Before/inventory.json');after=read(ac/'After/inventory.json')
    index=read(art/'After/audit.json')
    names={g['id']:g['name']for g in sets}
    items=read(ac/'Before/items.json')
    titles={k:items[k]['name']for k in belts+bags}
    rt={'Kaitlin':'女 · Kaitlin','Jason':'男 · Jason'}
    ix={q['key']:q['index']for q in index['ledger']}
    lookup={};assets={};cases={};worn=[];both=[];props=[];originals=[]
    routes=collections.defaultdict(list)
    roles=dict(AuxHarness='备用背带与包体',AuxCargo='备用分离包体',belt='腰带',Harness='背带与软包',Cargo='分离包体',Companions='展示或备用资产')
    for k,v in index['details'].items():
        orig=key(v['source'])
        lookup[k]=orig
        assets[k]=dict(i=ix.get(orig),src=v['source'].split('.')[0],dst=v['target'].split('.')[0],role=roles[v['role']],
            prior=[l['triangles']for l in v['prior']],after=[l['triangles']for l in v['result']],d0=sum(l['degenerate']for l in v['prior']),d1=sum(l['degenerate']for l in v['result']))
    def code(r):return '_'.join([r['group'],r['rig'],r['item']])
    order={code(r):r for r in before['rows']}
    for row in after['rows']:
        c=code(row);old=order[c];records=[]
        for x,y in zip(old['selected'],row['selected']):
            if not y:continue
            a,b=key(x),key(y)
            if lookup.get(b)!=a:raise RuntimeError((x,y))
            if b not in records:records.append(b)
        assert old['wear']==row['wear']
        for q in records:routes[lookup[q]].append(c)
        it=row['item']
        views=['正面腰封','背面与侧挂','下蹲'] if it in belts else ['背面包体','正面肩带','下蹲']
        cases[c]=dict(group=row['group'],rig=row['rig'],item=it,records=records,views=views,pics=['Studio/'+c+'_'+s for s in 'ABC'],
            name='　/　'.join([names[row['group']],rt[row['rig']],titles[it]]))
        for v,picked in [('Before',old),('After',row)]:
            actual=viewsheets[v][c]
            if it in belts:
                assert actual['mesh']==picked['selected'][0]
                if it==belts[-1]:
                    assert actual['arrows']==5
                    if v=='After':
                        assert actual['tips']==route(quiver_config,row['rig'],it,row['shirt'])['quiver_motion']['arrow_tips']
            else:assert [actual['mesh'],actual['cargo']]==picked['selected']
        sid='/'.join([row['rig'],row['group'],row['item']])
        pairs=[]
        for stance in ['Rifle.Idle','Rifle.Idle','Crouch.Idle']:
            detail=[]
            for key_,caption in ([('full','腰带')]if it in belts else [('strap','胸背带'),('saddle','肩顶'),('pads','背垫')]):
                values=[]
                for phase in ['Before','After']:
                    t=score[phase,stance][sid][key_]
                    values.append(('%.2f%%'%(t['penetrating']*100/t['n']))if t['n'] else '无采样')
                detail.append(caption+'  '+' → '.join(values))
            pairs.append('　 ·　'.join(detail))
        cases[c]['stats']=pairs
        worn.append(c)
    for r in aliases():
        if r['kind']!='Companions'and not r.get('companion'):continue
        k=key(r['source']);d=key(r['dest']);props.append(k)
        title=titles[r['item']]
        name=r.get('companion',r['id'])
        part='物品展示'if 'InventoryFront'in name else '背板'if 'Contact'in name else '悬挂包体'if 'Pouch'in name else '备用背带'if r['skin']else '拾取展示'
        sex=next((rt[x]for x in rigs if x in name),'')
        channel='炭灰毛衣'if 'charcoal'in name else '默认款'if 'bare'in name else ''
        cases[k]=dict(name='　/　'.join(v for v in (title,sex,channel,part)if v),records=[d],views=['独立视角'],pics=['Product/'+k])
        for ver,path in [('Before',r['source']),('After',r['dest'])]:
            assert read(art/ver/'Product/parts.json')[k]==path
        routes[k].insert(0,k)
    for q in index['ledger']:
        assert routes[q['key']]
        originals.append(dict(index=q['index'],name=q['ref'].split('/')[-1],keys=routes[q['key']]))
    assert len(originals)==151 and len(props)==25 and len(worn)==286
    combined=read(art/'After/Combined/cases.json')
    prev=read(art/'Before/Combined/cases.json')
    for label,data in combined.items():
        g,s,it,p=[data[k]for k in ['group','sex','belt','pack']]
        for a in ['group','sex','belt','pack']:assert data[a]==prev[label][a]
        for ver,case in (('Before',prev[label]),('After',data)):
            assert case['meshes']==[viewsheets[ver][label+'_'+it],viewsheets[ver][label+'_'+p]]
        cases[label]=dict(name='　/　'.join([names[g],rt[s],titles[it]+' + '+titles[p]]),group=g,rig=s,
            records=cases[label+'_'+it]['records']+cases[label+'_'+p]['records'],
            views=['站姿侧后','下蹲侧后','远景层级'],pics=['Combined/'+label+'_'+str(i)for i in range(3)])
        both.append(label)
    assert len(both)==26
    allpics={f for c in cases.values()for f in c['pics']}
    evidence={};identical=[];suspect=[]
    for name,count in [('Studio',858),('Combined',78),('Product',25)]:
        old,new=[read(art/ver/name/'cameras.json')for ver in ['Before','After']]
        assert len(old)==len(new)==count and set(old)==set(new)
        for stem,cam in old.items():
            if cam!=new[stem]:raise RuntimeError(('camera mismatch',stem))
            rel=name+'/'+stem
            assert rel in allpics
            self={}
            for ver in ['Before','After']:
                path=art/ver/(rel+'.png')
                with Image.open(path) as img:
                    img.verify()
                with Image.open(path) as img:
                    if img.size!=(1080,864):raise ValueError((img.size,stem))
                    stat=ImageStat.Stat(img.convert('L'))
                    if stat.stddev[0]<8:suspect.append([rel,ver,stat.stddev[0]])
                self[ver]=sha(path)
            if self['Before']==self['After']:identical.append(rel)
            evidence[rel]=dict(camera=cam,**self)
    assert len(evidence)==len(allpics)==961
    save(gallery/'cameras.json',dict(count=len(evidence),identical=identical,inspect=suspect,pairs=evidence))
    data=dict(sets=list(names.items()),items=list(titles.items()),cases=cases,assets=assets,worn=worn,both=both,extra=props,originals=originals)
    template=(tools/'gallery.html').read_text(encoding='utf-8-sig')
    (gallery/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')),encoding='utf-8')
    save(gallery/'index.json',data)
    with (gallery/'资产清单.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(['原序号','原包','原始 SHA256','原各级三角面','原退化面','原异常法线','实际保存包','修订 SHA256','新各级三角面','新退化面','新异常法线','对应图组'])
        for r in index['ledger']:
            revised=[index['details'][k]for k in r['outputs']]
            w.writerow([r['index'],r['ref'],r['input_hash'],' / '.join(str(l['triangles'])for l in r['lods']),sum(l['degenerate']for l in r['lods']),sum(l['invalid_normals']for l in r['lods']),
                '\n'.join(q['target'].split('.')[0]for q in revised),'\n'.join(q['sha256']for q in revised),'\n'.join(' / '.join(str(l['triangles'])for l in q['result'])for q in revised),
                sum(l['degenerate']for q in revised for l in q['result']),sum(l['invalid_normals']for q in revised for l in q['result']),'\n'.join(routes[r['key']])])
    print(len(evidence),'camera pairs;',len(identical),'identical;',len(suspect),'inspect')
if __name__=='__main__':make()
