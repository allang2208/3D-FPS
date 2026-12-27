"""Bind each frame, recipe and accepted asset. Include the complementary body variant for every garment."""
from hand_sections import *
import hashlib,csv
from PIL import Image,ImageStat,ImageChops
from collections import Counter
def complementary():
    paired={};base=read(art/'Close27/final.json')['meshes']
    for k,r in specs.items():
        if r['kind']!='web':continue
        sex='Jason' if r['sex']=='Kaitlin'else 'Kaitlin'
        q=contacts[sex,r['item'],r['shirt']]
        ref=q['harness'];id_=key(ref);record=base[id_]
        assert record['sha256']==sha(disk(ref))
        if (ac/'Close27/Geometry'/(id_+'.bin')).exists()and id_ in read(ac/'Close27/applied.json'):
            where=paint=ac/'Close27/Geometry'
        else:
            where=work/'Mesh';paint=cache/'Masks'
            assert mm.meta(id_)['sha256']==record['sha256']
        b,levels=mm.unpack(id_,folder=where)
        raw=np.fromfile(paint/(id_+'.rgba'),'u1').reshape(-1,4)[:,2].astype(float)/255.
        assert [a['tris']for a in levels]==[v['tris']for v in record['lods']]
        results=[];offset=0
        for a in levels:
            m=raw[offset:offset+len(a['v'])];offset+=len(a['v'])
            results.append({p:section(sex,a,b,m,p,q,env(sex,r['group'],p))for p in phase})
        assert offset==len(raw)and len(results)==3
        paired[k]=dict(ref=ref,sex=sex,hash=record['sha256'],item=r['item'],group=r['group'],levels=results)
    assert len(paired)==14
    save(hand/'opposite.json',paired)
    print('HAND27_COMPLEMENT',len(paired),len(paired)*9)
def info(path):
    with Image.open(path)as img:
        img.verify()
    with Image.open(path)as img:
        lum=img.convert('L')
        assert img.size==(1080,864)and ImageStat.Stat(lum).stddev[0]>7,path
    return sha(path)
def readable(r):
    return (next(s['name']for s in sets if s['id']==r['group']).removesuffix('套装')+'　/　'+('女'if r['sex']=='Kaitlin'else '男')+'　/　' if r['kind']=='web'else '')+r['title']
def build():
    files=read(root/'published.json')
    checks=read(pictures/'verified.json')
    actual=read(pictures/'cold.json')
    assert set(files)==set(checks)==set(actual)==set(specs)
    assert read(pictures/'contacts.json')['unchanged_motion']==210
    registry=read(P/'Tools/BackpackFit/fit_registry.json')
    updated=read(root/'BackpackFit/affected.json')
    assert len(updated)==14 and all(registry['routes'][r['route']]==r['replacement']for r in updated)
    a,b=[art/v/'Studio' for v in ['Hand27Before','Hand27After']]
    before=read(a/'cameras.json');after=read(b/'cameras.json')
    orig=read(a/'cases.json');fresh=read(b/'cases.json')
    assert len(before)==92 and len(after)==204
    frames={};assets=[];hashes={}
    face=read(hand/'faces.json')
    assert not face['flags']and len(face['records'])==14
    save(pictures/'triangles.json',face)
    cross=read(root/'cross.json')
    save(pictures/'cross.json',cross)
    save(pictures/'display.json',read(root/'display.json'))
    near=read(hand/'cut_baseline.json')
    save(pictures/'baseline.json',near)
    save(pictures/'opposite.json',read(hand/'opposite.json'))
    now=table('player_body')
    for k,r in specs.items():
        row=files[k];proof=checks[k];ref=row['installed']
        assert sha(disk(ref))==row['final']==proof['digest']==actual[k]['sha256']
        assert sha(Path(r['backup']))==r['source']and not proof['issues']
        web=r['kind']=='web'
        if web:
            assert packref(now,r['sex'],r['item'],r['shirt'])==[ref+'.'+r['name'],r['cargo']]
            note=profiles[name(r)]['note']
            assert sha(Path(row['patch']))==row['patch_sha']
            assert len(proof['levels'])==3 and proof['levels'][0]['tris']==proof['original']['tris']
            if name(r) in bends:note+='。三个层级同步修整了局部贴合'
        else:
            note='保留可编辑源、材质和展示朝向。图标棚直接使用第一级。'
            assert proof['levels'][0]['tris']<proof['original']['tris']
        views=['持枪 · 背侧','持枪 · 正面','下蹲 · 背侧','下蹲 · 肩带近景']if web else ['正向','斜侧']
        pairs=[]
        for view in ('ABCD' if web else 'XY'):
            n=r['code']+'_'+view
            sf=a/(n+'.png')
            assert orig[n]['key']==k and orig[n]['sha256']==r['source']
            if n not in hashes:hashes[n]=info(sf)
            pics=[]
            for l in (range(3)if web else range(1)):
                stem=n+('_L'+str(l)if l else '')
                dest=b/(stem+'.png')
                assert before[n]==after[stem] and fresh[stem]['lod']==l and fresh[stem]['baseline']==n
                assert fresh[stem]['sha256']==row['final'] and fresh[stem]['key']==k
                h=info(dest)
                with Image.open(sf)as old,Image.open(dest)as new:
                    diff=ImageChops.difference(old.convert('RGB'),new.convert('RGB'))
                    stat=ImageStat.Stat(diff)
                    mad=sum(stat.mean)/3
                    pct=100.*sum(diff.convert('L').histogram()[25:])/(1080*864)
                frames[stem]=dict(camera=before[n],original=n,old=hashes[n],new=h,mean_difference=round(mad,4),over24_pct=round(pct,4))
                pics.append(stem)
            pairs.append([n,pics])
        levels=[q['tris']for q in proof['levels']]
        actual_before=[q['tris']for q in r['original']['lods']]
        assets.append(dict(key=k,name=readable(r),kind=r['kind'],code=r['code'],source=r['ref'],active=ref,sex=r.get('sex'),note=note,
            original=actual_before,levels=levels,views=views,pairs=pairs,peak=max(f['max_mm']for level in face['records'][k] for f in level.values())if web else None))
    assert set(frames)==set(after) and len(hashes)==len(before)
    save(pictures/'cameras.json',frames)
    save(pictures/'index.json',assets)
    with (pictures/'models.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(['角色和装备','修前各档三角面','修后各档三角面','修前包','当前包','处理','前后机位组','当前 SHA256'])
        for r in assets:
            w.writerow([r['name'],' / '.join(map(str,r['original'])),' / '.join(map(str,r['levels'])),r['source'],r['active'],r['note'],sum(len(p[1])for p in r['pairs']),files[r['key']]['final']])
    summary={'before_frames':len(before),'pairs':len(frames),'cold':len(actual),'camera_mismatches':0,'orientations':Counter(q['sex']for q in assets if q['sex'])}
    for group in ('web','display'):
        rows=[x for x in assets if x['kind']==group]
        summary[group]=dict(count=len(rows),base=sum(x['original'][0]for x in rows),after=[sum(x['levels'][l]for x in rows)for l in range(3)],all_tiers=sum(len(x['levels'])for x in rows))
    total=[]
    for l in range(3):
        group=[p for items in face['records'].values()for p in items[l].values()]
        total.append(dict(fixed=sum(p['fixed']for p in group),inside=sum(p['inside']for p in group),outside=sum(p['outside']for p in group),peak_mm=max(p['max_mm']for p in group),worst_p95_mm=max(p['p95_mm']for p in group)))
    summary['sampling']=total
    summary['internal_and_external_intersection_cm']=[round(sum(sum(sum(z.values())for z in q[l].values())for q in cross.values()),3)for l in range(4)]
    summary['poses_and_tiers']={'new':14*3*3,'opposite':len(read(hand/'opposite.json'))*3*3}
    summary['unchanged_anchors']=210
    prior=[q for pose in near.values()for q in pose.values()]
    summary['reference']={attr:sum(v[attr]for v in prior)for attr in ('fixed','inside','outside')}
    summary['frame_alerts']=[k for k,f in frames.items()if f['over24_pct']>4.5 or f['mean_difference']>6]
    save(pictures/'report.json',summary)
    html=(tools/'hand_gallery.html').read_text(encoding='utf-8-sig').replace('__DATA__',json.dumps(assets,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    (pictures/'index.html').write_text(html,encoding='utf-8')
    print('CARRY_HAND_REPORT',str(summary)[:990])
if __name__=='__main__':{'opposite':complementary,'build':build}[sys.argv[1]]()
