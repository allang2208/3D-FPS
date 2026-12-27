"""Create a scale drawing from the saved actor coordinate frames and component envelopes."""
from pathlib import Path
import json,re,math,html
r=Path(__file__).resolve().parent
iv=json.loads((r.parents[1]/'Work'/r.name/'inventory.json').read_text(encoding='utf8'))
parts=[(a['label'],c) for a in iv['actors'] for c in a['comps']]
spaces={'AP_Floor_Balcony':'海景阳台','AP_Floor_Master':'书房','AP_Floor_Living':'客厅','AP_Floor_Bed2':'卧室 A','AP_Floor_Bed3':'卧室 B','AP_Floor_Kitchen':'餐厨','AP_Floor_Foyer':'玄关','AP_Floor_Corridor':'走廊','AP_Floor_Laundry':'洗衣','AP_Floor_Service':'家政','AP_Gym_Floor':'健身房','AP_BathFinish':'卫浴','AP_EntryLanding':'入口平台'}
out=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 1050" width="1440" height="1050" font-family="Segoe UI, Microsoft YaHei, sans-serif">
<rect width="1440" height="1050" fill="#101e27"/>
<path stroke="#3b515e" d="M56 108H1384M56 962H1384"/>
<text x="56" y="53" fill="#8cccd2" font-size="15" letter-spacing="4">APARTMENT    /    R22</text>
<text x="56" y="87" fill="#f6f1e6" font-size="26" font-weight="bold">海湾公寓  ·  房间与家具定位</text>
<text x="1384" y="80" fill="#efbd83" font-size="18" text-anchor="end">正 Y 方向朝向海湾  ↑</text>
<g transform="translate(0 0)">''']
def box(c):
    m=iv['meshes'][c['mesh']]
    lo,hi=m['lo'],m['hi']
    p,q,s=c['t'];a=math.atan2(2*(q[3]*q[2]+q[0]*q[1]),1-2*(q[1]**2+q[2]**2))
    ox,oy=[.5*(lo[j]+hi[j])*s[j] for j in (0,1)]
    x=p[0]+math.cos(a)*ox-math.sin(a)*oy
    y=p[1]+math.sin(a)*ox+math.cos(a)*oy
    return 398+.25*x,302-.25*y,.25*(hi[0]-lo[0])*abs(s[0]),.25*(hi[1]-lo[1])*abs(s[1]),-math.degrees(a)
def draw(c,ink,line,sw):
    x,y,w,h,angle=box(c)
    out.append(f'<rect x="{x-w/2:.2f}" y="{y-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{ink}" stroke="{line}" stroke-width="{sw}" transform="rotate({angle:.3f} {x:.2f} {y:.2f})"/>')
    return x,y,w,h
labels=[]
for name,c in parts:
    if name not in spaces:continue
    fill='#213e4d' if name in ['AP_Floor_Balcony','AP_BathFinish','AP_Gym_Floor'] else '#243844'
    x,y,w,h=draw(c,fill,'#a3b1b5',1.5)
    labels.append((x,y,w,h,spaces[name]))
for name,c in parts:
    if name.startswith('Door_') and 'Leaf' in c['id']:
        draw(c,'#75d4d7','#75d4d7',1.3)
    if re.fullmatch('AP_(Living_(Sofa|CoffeeTable|TV)|Bed[23]_(Bed|Chair|Desk)|Dining_Chair.|Kitchen_Dining|Laundry_Washer|Bath1_(Toilet|VanityTop)|Balcony_(Chair.|Table)|Office_(Chair|Workstation)|Gym_(Weights|Bench|Rower|CableTrainer|Treadmill))',name) or (name.startswith('AP_Container_') and c['id']=='Body'):
        draw(c,'#495051','#d2a978',1.15)
for x,y,w,h,t in labels:
    bw=min(w-4,26+len(t)*15)
    out.append(f'<rect x="{x-bw/2}" y="{y-15}" width="{bw}" height="30" rx="2" fill="#15242e" fill-opacity=".92"/><text x="{x}" y="{y+5}" fill="#f2f1e9" font-size="15" text-anchor="middle">{t}</text>')
spawn=next(a for a in iv['actors'] if a['class']=='PlayerStart')['position']
out.append(f'<circle cx="{398+spawn[0]*.25}" cy="{302-spawn[1]*.25}" r="6" fill="#ff9866"/>')
out.append('''</g>
<g font-size="16" fill="#d6e1e4">
<rect x="65" y="342" width="19" height="12" fill="#495051" stroke="#d2a978"/><text x="100" y="354">主要家具外框</text>
<path stroke="#75d4d7" stroke-width="4" d="M65 389h19"/><text x="100" y="395">推拉门扇</text>
<circle cx="74" cy="429" r="6" fill="#ff9866"/><text x="100" y="435">出生点</text>
<text x="65" y="544" fill="#8cccd2" letter-spacing="2">SCALE</text>
<path stroke="#d6e1e4" d="M65 576h125m-125 -8v16m25 -16v16m100 -16v16"/>
<text x="61" y="606">0</text><text x="87" y="606">1</text><text x="183" y="606">5 m</text>
<text x="58" y="1003" fill="#96b0bb">据恢复关卡内地面分区、主要家具的局部包围盒与实际变换绘制。门洞净距及碰撞以关卡组件为准。</text>
<text x="1384" y="1003" text-anchor="end" fill="#92cbd2">L_CyberpunkApartment</text>
</g></svg>''')
(r/'Design/Plan.svg').write_text('\n'.join(out),encoding='utf8')
print('AP22 floor sections',len(labels))
