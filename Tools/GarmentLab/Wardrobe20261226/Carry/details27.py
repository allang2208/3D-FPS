"""Write case-level contact rates including regressions and unaltered regions. No smoothing of reported numbers."""
from start27 import *
from fit_scan import red,unpack
import csv,numpy as np
from collections import Counter
folder=deliver/'Compare'
def rigid():
    out={}
    for r in read(stage/'saved_assets.json').values():
        if r['item']!=belts[3]:continue
        n=0;p=np.fromfile(r['file'],'f').reshape(-1,3);ans=[]
        for i,m in enumerate(unpack(key(r['source']))[1]):
            z=red(r['source'],i);piece=p[n:n+len(z)]
            rigid=(z>.999)
            assert np.max(abs(piece[rigid]))==0
            ans.append(dict(vertices=int(rigid.sum()),rigid_max_cm=0.,hanger_above_99pct_max_cm=float(np.linalg.norm(piece[z>.99],axis=1).max())))
            n+=len(z)
        assert n==len(p)
        out[r['id']]=ans
    save(folder/'quivers.json',out)
def full():
    names={g['id']:g['name']for g in sets}
    labels=read(stage/'items.json')
    parts={'full':'腰带整圈','strap':'胸背带','saddle':'肩顶','pads':'背垫'}
    summary={}
    with (folder/'穿戴采样.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(['套装','角色','装备','姿势','请求层级','部位','修前样本','修后样本','修前穿入超过2毫米 %','修后穿入超过2毫米 %','修前外距超过3厘米 %','修后外距超过3厘米 %','修前距离中位数 cm','修后距离中位数 cm','穿入占比变化','路径'])
        for l in range(4):
            for pose in ['rest','Rifle.Idle','Crouch.Idle']:
                previous,now=[read(art/v/'Measurements'/(pose+'_LOD'+str(l)+'.json'))for v in ['After','Contact27']]
                assert set(previous)==set(now) and len(now)==286
                out={k:Counter()for k in parts}
                for code,row in now.items():
                    sex,gid,it=code.split('/')
                    for field,name in parts.items():
                        if field not in row:continue
                        a,b=previous[code][field],row[field]
                        def ratio(m,k):return round(m.get(k,0)*100/m['n'],5)if m['n']else None
                        i0,i1=[ratio(m,'penetrating')for m in (a,b)]
                        o0,o1=[ratio(m,'floating')for m in (a,b)]
                        tag='无采样'if i0 is None or i1 is None else '增加'if i1>i0 else '减少'if i1<i0 else '不变'
                        out[field][tag]+=1
                        w.writerow([names[gid],sex,labels[it]['name'],pose,l,name,a['n'],b['n'],i0,i1,o0,o1,a.get('med'),b.get('med'),tag,code])
                summary[pose+'_'+str(l)]=out
    save(folder/'breakdown.json',summary)
    print('CARRY_BREAKDOWN',summary['Crouch.Idle_0'])
if __name__=='__main__':rigid();full()
