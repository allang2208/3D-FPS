"""Generate the local same-camera viewer and per-piece results from two real UE readbacks."""
from inventory import *
import csv,html
from PIL import Image
from fittings import bundle
def take(ver):
    root=batch/ver
    return read(root/'inventory.json'),read(root/'modular_outfits.json'),read(root/'player_body.json'),read(review/ver/'metrics.json')
def active(inv,mo,pb,g,sex):
    if sex=='Horse':
        return {r['routes'][0].split('/')[1].split('_')[2]:r['ref'] for r in inv['assets'].values()if r['routes'][0].startswith('horse/SK_Tack_')}
    if sex=='FP':
        return {r+tag:mo['items'][g['pieces'][ix]]['rig_meshes'][r]for r in ['M4','ASH12','RuneSword'] for ix,tag in [(1,' 衣袖'),(3,' 手套')]}
    m=rigged(mo,sex);b=rigged(pb,sex)
    q=outfit(m,b,sex,g)
    inner=m['items'][g['pieces'][1]].get('underlayer_meshes',{})
    for p in ('pants','boots'):q[p]=inner.get(q[p],q[p])
    return q
poses=[('Front','正面'),('Side','侧面'),('Back','背面'),('Collar','领口'),('Knee','膝盖与靴口'),('Crouch','蹲姿'),('Raised','举臂'),('Guard','格挡受击'),('Dead','倒地末帧'),('Far','远景网格')]
arms=[(q+'_'+part,n+' · '+lab)for q,n in [('M4Reload','M4 换弹'),('ASH12','ASH12'),('RuneSword','符文剑')]for part,lab in [('Eye','视角'),('l','左臂'),('r','右臂')]]+[('M4Reload_'+side+'_'+q,'换弹 · '+title+desc)for side,title in [('l','左'),('r','右')]for q,desc in [('Fold','肘内'),('Shoulder','肩口')]]
horse=[('Horse_'+clip+'_'+k,title+' · '+label)for clip,title in [('Idle','站立'),('Canter','跑动'),('HurdleJump','腾越')]for k,label in [('Side','正面'),('Front','左侧'),('Back','右侧'),('Rear','背面')]]
pnames=dict(head='头部',shirt='上身',owner='本人低头',gloves='手套',pants='裤装',boots='鞋靴',Horseshoes='马蹄铁',Saddle='马鞍',Barding='马面甲',Saddlebags='鞍袋')
def cameras_check(ver):
    start,end=[review/q/'Studio'for q in ('Before',ver)]
    old,new=[read(q/'cameras.json')for q in (start,end)]
    for folder in (start,end):
        if read(folder/'issues.json'):raise ValueError(read(folder/'issues.json'))
    if old!=new:raise ValueError(('camera difference',len(old),len(new),list(set(old)^set(new))[:6]))
    assert len(old)==441,len(old)
    dims={}
    for name in old:
        matched=[]
        for q in (start,end):
            with Image.open(q/(name+'.png')) as pic:
                matched.append(pic.size)
                pic.verify()
        if matched[0]!=matched[1]:raise ValueError(name)
        dims[name]=matched[0]
    save(review/ver/'camera_pairs.json',dict(count=len(old),sizes=dims,views=old))
    return old
def main(ver):
    previous=take('Before');current=take(ver)
    groups=current[0]['sets']
    armrows=list(csv.reader((review/ver/'arms.csv').open(encoding='utf-8-sig')))[1:]
    assert len(armrows)==312
    cameras=cameras_check(ver)
    info=[];ledger=[]
    for g in groups+[dict(id='east_gate_cavalry',name='东门骑兵马具')]:
        tag=g['id'];is_horse=tag=='east_gate_cavalry'
        desc=dict(title=g['name'],horse=is_horse,views={},stats={},short=tag=='bandit_marksman')
        for sex in (['Horse']if is_horse else ['Jason','Kaitlin','FP']):
            before,after=[active(*j[:3],g,sex)for j in (previous,current)]
            views=horse if is_horse else [(tag+'_'+sex+'_'+file,caption)for file,caption in (arms if sex=='FP' else poses)]
            assert all(v[0]in cameras for v in views),tag
            desc['views'][sex]=views
            rows=[]
            for p,ref in before.items():
                old,new=[j[-1][key(x)]for j,x in [(previous,ref),(current,after[p])]]
                types=[[lv['render']for lv in d['lods']]for d in (old,new)]
                terms=[]
                if ref!=after[p]:
                    if sex=='FP' and '衣袖'in p:terms.append('肩口内折'if tag=='bandit_marksman' else '缝合内衬')
                    if p in ('shirt','owner')and tag in ('st6_tactical','modern_tactical'):terms.append('肩颈贴合')
                    for k,label in [('degenerate','退化面'),('invalid_normals','法线')]:
                        if new['lods'][0][k]<old['lods'][0][k]:terms.append(label+'修复')
                    if types[1][-1]<types[0][-1]:terms.append('远景减面')
                text='、'.join(terms)or ('原件保留'if ref==after[p]else '同轮廓重建')
                rows.append([pnames.get(p,p),*[' / '.join(f'{n:,}'for n in t)for t in types],text])
                ledger.append(dict(group=tag,sex=sex,part=p,old=ref,new=after[p],triangles=types,change=text))
            desc['stats'][sex]=rows
        if not is_horse:
            data=[r for r in armrows if r[1]==tag]
            desc['rigs']=[[r[2],r[5],*[' / '.join(r[a:a+3])for a in (6,9,12)]]for r in data]
            desc['samples']=sum(int(r[5])for r in data)
        info.append(desc)
    save(review/ver/'changes.json',ledger)
    page=(here/'gallery.html').read_text(encoding='utf-8-sig').replace('__VERSION__',ver).replace('__DATA__',json.dumps(info,ensure_ascii=False).replace('</','<\\/'))
    (review/(ver+'.html')).write_text(page,encoding='utf8')
    if ver=='Release' or not (review/'Release.html').exists():(review/'index.html').write_text(page,encoding='utf8')
    print('Interactive viewer',len(info),'sets',len(cameras),'pairs',len(ledger),'views/parts')
if __name__=='__main__':main(sys.argv[1])
