from review import *
import base64, io, shutil
hand=json.loads((work/'hand_regions.json').read_text())
history=json.loads((work/'history.json').read_text())
custom={'m249_0':"M249 · ReloadAudit21 的初版待机与当前 GripMount40 的差量对照。握把后续也换过安装位置。",'super90_0':'使用 10 月 7 日前握把资料与 10 月 12 日修订后资料，在相同基础骨架上重建。','saiga12k_0':'从早期 AKM 斜握配置切换到 AKM_R2 专用动作，拇指与其他四指的握持关系已改变。','svch_0':'现有 DA_SVCH_Grip_angled 与 10 月 19 日的待机左手局部轨道相符。仍需处理手与枪身接触区的相交。','m870_0':'与 10 月 16 日通用护木的斜握配置比对，待机手部修正轨道一致。','rsh12_0':'与已归档的单持共振握姿一致。12 月 19 日改动针对检视。更早的腕部调整主要涉及肩肘，不在本次单持待机回退范围。','pkm_lowpoly_0':'与 Accessories14 的斜握待机对照，掌指基准一致。','svd_0':'与 9 月 23 日独立斜握动画相比，腕部旋转发生变化。三指内部排列沿用旧版。','lmg201_0':'与 Accessories22 独立斜握动画相比，手指随腕部上翻，手套与枪身相交，属于优先处理项。','m4a1_2':'握点仍取 M4A1 共用动作。能量加速的握把相对原厂后移 8.0 毫米、下移 18.4 毫米。','akm_1':'与原厂共用待机手型。握把相对原厂下移约 27.2 毫米。','akm_2':'共振二代沿用通用斜握组件，魔晶护盾专用夹座分支没有包含 angled。相对原厂下移约 21.4 毫米。','qbz191_0':'本次共振二代沿用旧手型，下挂相对旧基准后移 7.5 毫米、上移约 0.35 毫米。','qbz191_1':'沿用原厂掌指参考，下挂较旧基准前移 6 毫米、下移约 5.73 毫米。','qbz191_2':'下挂迁至长底轨，较旧基准下移约 15.10 毫米。掌指参考仍与原厂共用。'}
family={'ash12':'12 月 18 日 Oden Support R2 重设了斜握手掌及指骨。12 月 19 日导轨版仅调整了原厂空握，斜握数据保留。','m16a2':'MW19_R1 改用每个枪身独立的下挂动画，手指贴在斜梁上段。','a762':'MW19 保留旧手型。新夹座调整上盖，握持部主体未随之整体移动。','hk416':'MW19 保留旧三指基准。肘部方向与前臂姿态另有变化。','m4a1':'以 9 月沿用的 WristNatural 版为准。新旧腕部和指骨接近，肩肘变化明显。','akm':'MW19 复用旧共振二代的掌指参考，前臂与肘部姿态变化。'}
def jpg(im):
    data=io.BytesIO();im.save(data,format='JPEG',quality=94,subsampling=0)
    return 'data:image/jpeg;base64,'+base64.b64encode(data.getvalue()).decode()
def group(k):
    if k in ('m16a2','ash12','saiga12k','super90','m249'):return '手型变化'
    if k in ('svd','lmg201'):return '腕向变化'
    if k in ('m4a1','hk416','qbz191','akm','a762'):return '沿用掌指'
    return '待机轨道相符'
def pair(n,k):
    if k=='historical0':
        return [hand[n+'_'+k+'_'+part]['handGrip']>0 for part in ('skin','gloves')]
    return [clips[n][k][part]['grip']>0 for part in ('skin','gloves')]
def yn(p):return '、'.join([key for key,v in zip(('裸手','手套'),p) if v]) or '未检出'
def line(n):
    fam=n.rsplit('_',1)[0];k=antique(n);E=stats[n][k] if k else {}
    row=clips[n]['now']
    h=pair(n,'now');old=pair(n,k or 'prior')
    d=work/n
    P=pose(d/'now.pose')
    thumb=round(float(np.linalg.norm(P['middle_03_l'][:3]-P['ring_03_l'][:3])),2)
    archived=k not in ('first','prior','historical0')
    r={'id':n,'name':tag(n),'class':group(fam),'note':custom.get(n,family.get(fam,'')),
        'source':(d/'done.txt').read_text('utf8').splitlines()[:4],
        'reference':k or 'same_tracks','wrist':round(E['wrist'],2) if k else None,'angle':round(E['angle'],2) if k else None,'shape':round(E['shape'],2) if k else None,'elbow':round(E['elbow'],2) if k else None,
        'now':yn(h),'old':yn(old),'body':yn([row[p]['gun']>0 for p in ('skin','gloves')]),'spacing':thumb}
    active=poseview(n,'now',728,470,-1)
    r['images']=[jpg(poseview(n,k,728,470,-1)) if k else None,jpg(active)]
    return r
keys=['ash12','m16a2','saiga12k','m249','super90','lmg201','svd','m4a1','hk416','qbz191','akm','a762','pkm_lowpoly','svch','rsh12','m870']
rows=[line(n) for key in keys for n in cases if n.rsplit('_',1)[0]==key]
payload=json.dumps(rows,ensure_ascii=False)
for r in rows:del r['images']
(out/'summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
for k in ('hand_regions.json','contacts.json','tissue.json','finger_hits.json','history.json','trial_hit.log','oden_hit.log','cases.json'):
    shutil.copy2(work/k,out/k)
(work/'review-data.json').write_text(payload,encoding='utf8')
print('Rows',len(rows))
