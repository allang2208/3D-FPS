"""Summarise editor readbacks and publish the dedicated-server drop extents."""
from pathlib import Path
from collections import Counter
import hashlib, csv, json, sys, os, shutil
root=Path(__file__).resolve().parents[4]
data=root/'Content/ColdSteelData'
out=Path(sys.argv[1])
def read(file):return json.loads(file.read_bytes())
assets=read(out/'assets.json')
catalog=read(out/'catalog.json')
if assets['failed']:raise RuntimeError(assets['failed'])
boxes=read(out/'pickup-bounds.json')
items=read(data/'items.json')
keys=['engineering_materials','equipment_blueprint_book','ue_alchemy_spellbook','ue_tactical_magazine_belt',
      'ue_leather_quiver_belt','ue_melee_combat_belt','ue_arcane_conduit_belt']
extents={k:boxes[items[k]['world_mesh'].split('.')[0]] for k in keys}
extents['woven_scroll']=boxes['/Game/Items/MagicScroll/Woven/SM_WovenScroll']
mesh=assets['meshes']
def classify(path,row):
    if row['kind']=='SK':
        return '蒙皮腰带，跟随骨盆，显式三级LOD' if 'BeltAtelier' in path else '近景翻页骨骼书，保持页片与书封'
    if 'Proof' in path:return '工坊小游戏装饰底框或拼片，仅固定近景展示，低面单档'
    if '/Reader/' in path:return '固定近景书封，关闭碰撞、光追与距离场光照'
    if path.endswith('SM_Alchemy_Edged'):return '微型书边，444面'
    if '/BeltAtelier' in path:return '腰带物理掉落件，独立盒碰撞及四级LOD'
    return '移动掉落件，独立盒碰撞及三级LOD'
with (out/'models.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['包名','类型','Nanite','LOD数','各档三角形','各档顶点','材质槽','简单碰撞','凸包','物理资产','资产支持光追','距离场倍率','处理依据'])
    for k,v in mesh.items():
        w.writerow([k,v['kind'],v['nanite'],v['lods'],' / '.join(map(str,v['tris'])),' / '.join(map(str,v['vertices'])),
                    len(v['mats']),v.get('simple'),v.get('convex'),v.get('physics'),v['rt'],v.get('distance_field'),classify(k,v)])
for stem in ['textures','materials']:
    group=assets[stem];fields=list(next(iter(group.values())))
    with (out/(stem+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['包名']+fields)
        for key,row in group.items():w.writerow([key]+[row.get(c) for c in fields])
pages=[assets['textures'][k] for k in catalog['spreads']]
sizes=sorted([t['width']*t['height'] for t in pages],reverse=True)
if not all(t['compression']=='TC_BC7' and t['mip']=='TMGS_NO_MIPMAPS' for t in pages):raise ValueError('page texture format changed')
print('meshes',len(mesh),Counter((r['kind'],r['lods']) for r in mesh.values()),'textures',len(assets['textures']),'full_MiB',sum(sizes)/1048576,'3_mib',sum(sizes[:3])/1048576)
if '--publish' in sys.argv:
    target=data/'folio-pickup-bounds.json'
    if target.exists() and not (out/'prior-bounds.json').exists():shutil.copy2(target,out/'prior-bounds.json')
    temp=target.with_suffix('.closeout.tmp')
    temp.write_text(json.dumps(extents,indent=2)+'\n',encoding='utf8')
    os.replace(temp,target)
    print('published',target,hashlib.sha256(target.read_bytes()).hexdigest(),len(extents))
