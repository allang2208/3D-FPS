from plates import *
stats=json.loads((work/'contacts.json').read_text())
clips=json.loads((work/'tissue.json').read_text())
def tag(k):
    m,t=k.rsplit('_',1)
    return dict(m4a1='M4A1',qbz191='QBZ-191',ash12='ASH-12',svch='SVCh',rsh12='RSh-12',m16a2='M16A2',lmg201='LMG-201',pkm_lowpoly='PKM',super90='Super 90',saiga12k='Saiga-12K').get(m,m.upper())+'  '+(cases[k][2].split(' ·')[0].replace('系统','').replace('枪机','').replace('枪身','').replace('消音一体化','').replace('能量','能量') if t!='0' else '原厂')
def antique(n):
    if n in ['m249_0','super90_0']:
        stats[n]['historical0']=diff(pose(work/n/'now.pose'),pose(work/n/'historical0.pose'))
        return 'historical0'
    return 'prior' if n=='saiga12k_0' else 'first' if 'first' in stats[n] else None
def poseview(n,key,width,height,sign=-1):
    d=work/n
    g,t=raw(d/'grip.bin');center=(g.min(0)+g.max(0))*.5
    b,f=trim(*raw(d/'body.bin'),center-156,center+156)
    x,y=trim(*raw(d/(key+'.gloves')),center-160,center+160)
    h=pose(d/(key+'.pose'))
    centerpts=x[y].mean(1)
    def nearest(side):
        return np.stack([np.linalg.norm(centerpts-h[k[:-1]+side][:3],axis=1) for k in left(h)+['hand_l'] if k[:-1]+side in h]).min(0)
    y=y[nearest('l')<nearest('r')]
    draw=[(b,f,[107,129,146]),(g,t,[232,161,76]),(x,y,[77,184,176] if key in ('now','ads') else [154,175,209])]
    if n in ['m870_0','super90_0']:
        eye=[-sign,-.12,.0];up=[0,-1,0];center=center-[0,9,0]
    else:eye=[sign,-.12,-.10];up=[0,0,1];center=center-[0,0,4]
    return project(draw,width,height,min(width/243,height/172),center,eye,up,2)
def sheet(name,title,sample,foot):
    img=Image.new('RGB',(1400,144+len(sample)*294),'#0b121b')
    text(img,(24,14),title,29)
    text(img,(26,65),'型号   /   相对枪身的变化',18,'#adbed0')
    text(img,(404,61),'历史手型套在现用握把上',21,'#bacdec')
    text(img,(939,61),'现用握姿',21,'#70d1c2')
    for k,n in enumerate(sample):
        y=104+k*294
        key=antique(n)
        prev=stats[n][key]
        img.paste(poseview(n,key,508,284),(357,y))
        img.paste(poseview(n,'now',508,284),(875,y))
        text(img,(24,y+32),tag(n),24)
        text(img,(24,y+86),'手腕位移    %.1f mm'%prev['wrist'],20,'#d3dfea',False)
        text(img,(24,y+122),'手腕转角    %.1f°'%prev['angle'],20,'#d3dfea',False)
        text(img,(24,y+158),'指节变化    %.1f mm'%prev['shape'],20,'#d3dfea',False)
        text(img,(24,y+218),'旧姿直接套用会相交',19,'#f4b378')
    text(img,(22,img.height-36),foot,16,'#a0b5c8',False)
    img.save(out/name)
def lineup():
    order=[f'{k}_{i}' for k in ['m4a1','hk416','qbz191','akm','a762','ash12','m16a2'] for i in range(3)]
    order+=[k+'_0' for k in ['lmg201','pkm_lowpoly','m249','svd','svch','rsh12','saiga12k','super90','m870']]
    for page in range(2):
        im=Image.new('RGB',(1440,1845),'#0b121b')
        text(im,(20,15),'共振二代   /   现用握姿    ·    '+str(page+1)+'  /  2',29)
        text(im,(21,64),'第一人称待机基准    ·    灰蓝为枪身，橙色为握把，青色为手套    /    只显示握持区',18,'#acc0d5',False)
        for i,n in enumerate(order[page*15:page*15+15]):
            x=12+(i%3)*476;y=113+(i//3)*345
            text(im,(x+6,y+1),tag(n),20)
            im.paste(poseview(n,'now',464,295),(x,y+36))
        im.save(out/f'All_{page+1}.jpg',quality=94,subsampling=0)
if __name__=='__main__':
    sheet('Changed.png','共振二代    /    手型变化明显的三款武器',['ash12_0','m16a2_0','saiga12k_0'],'UE 第一人称待机几何投影，手套与握把均为现用模型。指节变化为对齐手掌后，指关节最大位移。')
    sheet('Wrist.png','共振二代    /    腕部方向与安装位置',['svd_0','lmg201_0','m4a1_2','qbz191_2','akm_2'],'前两行取早期独立斜握动画。后三行的手型基本沿用，握把位置与各自原厂不同。橙色为握把。')
    sheet('Earlier.png','共振二代    /    早期左手动作对照',['m249_0','super90_0'],'左列分别使用 M249 的 ReloadAudit21 和 Super 90 的第一版握把轨道重建，保持现用枪身与握把。数值为静态估计。')
    lineup()
