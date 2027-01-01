# coding: utf-8
"""Cold Steel. Game prop plates and editable 2D CAD projections.

Run from any location with Python 3 + ReportLab on the project workstation.
The sole live project input is the ammunition catalogue (read-only).
"""
import math, random, json, csv
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=HERE/'R1'
OUT.mkdir(exist_ok=True)
SNAP=OUT/'catalog-source.json'
if SNAP.exists():
    DATA=json.loads(SNAP.read_text(encoding='utf-8'))
else:
    src=json.loads((ROOT/'Content/ColdSteelData/ammo_types.json').read_text(encoding='utf-8-sig'))['types']
    DATA=[{k:a[k] for k in ('id','group','group_name','name','tier_name','tier_color','order','enabled') if k in a}
          for a in src if a['enabled'] and a['id'].startswith('ammo_')]
    SNAP.write_text(json.dumps(DATA,ensure_ascii=False,indent=2),encoding='utf-8')
for key,basename in [('r','Deng'),('b','Dengb'),('m','consola'),('mb','consolab'),('i','impact'),('a','arialbd')]:
    pdfmetrics.registerFont(TTFont(key,'C:/Windows/Fonts/'+basename+'.ttf'))

@dataclass(frozen=True)
class Carton:
    num: int
    group: str
    cal: str
    kind: str
    w: float
    d: float
    h: float
    front: float
    cols: int
    rows: int
    animal: str
    emblem: str
    en: str
    @property
    def key(self): return f'CS-{self.num:02d}'
    @property
    def notch(self): return min(self.front*.168,self.w*.053)
    @property
    def flap(self): return self.h-self.front+self.notch+1.5
    @property
    def sku(self):return sorted([d for d in DATA if d['group']==self.group and d['enabled']],key=lambda a:a['order'])
    @property
    def hero(self):return 3
    @property
    def use(self):return {'R':'步枪弹','L':'长步枪弹','P':'手枪弹','V':'左轮弹','X':'大口径步枪弹','S':'霰弹'}[self.kind]
    @property
    def typecode(self):return {'R':'RIFLE','L':'RIFLE','P':'PISTOL','V':'REVOLVER','X':'HEAVY','S':'SHOTGUN'}[self.kind]
    def variants(self):
        out={}
        for d in self.sku:
            n={'绿阶':1,'蓝阶':2,'红阶':3}.get(d.get('tier_name'),1)
            if n in out:n=4
            out[n]=(d['name'],d['id'],d.get('tier_name','') or '未分阶')
        for n in (1,2,3):
            if n not in out:out[n]=('待命名','','概念')
        return dict(sorted(out.items()))

# Shell-package envelopes only, in scene mm. No cartridge manufacturing profiles.
ALL=[
    Carton(1,'ammo_762','7.62×39','R',128,30,62,46,10,2,'灰狼','wolf','WOLF'),
    Carton(2,'ammo_556','5.56×45','R',107,26,62,46,10,2,'游隼','falcon','FALCON'),
    Carton(3,'ammo_58','5.8×42','R',114,28,64,48,10,2,'山峰','peak','SUMMIT'),
    Carton(4,'ammo_45acp','.45 ACP','P',108,42,37,27,8,3,'野牛','bull','BISON'),
    Carton(5,'ammo_357','.357 MAG','V',120,40,46,34,10,3,'雄鹿','stag','STAG'),
    Carton(6,'ammo_9','9 mm','P',108,36,35,26,10,3,'野兔','hare','HARE'),
    Carton(7,'ammo_50ae','.50 AE','P',126,46,46,34,8,3,'棕熊','bear','BEAR'),
    Carton(8,'ammo_127','12.7×55','X',127,39,85,64,7,2,'犀牛','rhino','RHINO'),
    Carton(9,'ammo_pkm_762x54r','7.62×54R','L',153,35,82,61,10,2,'雪松','pine','CEDAR'),
    Carton(10,'ammo_m24_762x51','7.62×51','L',135,31,77,57,10,2,'夜枭','owl','OWL'),
    Carton(11,'ammo_12g','12 GA','S',119,48.5,69,52,5,2,'飞鸭','duck','MALLARD'),
]
WHITE='#fffdf6';PAPER='#f5f4ee';INK='#1b2c35';SUB='#536875';HAIR='#acb9ba';GRID='#e1e5e0'
TEAL='#11685f';RED='#b2442e';BRASS='#bc8542';KRAFT='#c59459';TAB='#e4ded0';CREAM='#f3e8c9'
PALETTE={1:('#265c48','#92bc88','#173e32'),2:('#28557b','#8bc7e5','#173955'),
         3:('#a33931','#f1a068','#6f261e'),4:('#295778','#9ed1df','#0d3951')}
ROMAN={1:'I',2:'II',3:'III',4:'II'}
CN={1:'绿阶',2:'蓝阶',3:'红阶',4:'蓝阶'}
CAP={1:'01',2:'02',3:'03',4:'02B'}
def fmt(n):return f'{n:g}'
def mix(a,b,f):
    av=bytes.fromhex(a[1:]);bv=bytes.fromhex(b[1:])
    return '#'+bytes(round(x+(y-x)*f) for x,y in zip(av,bv)).hex()
def shade(a,f):
    return mix(a,'#000000',-f) if f<0 else mix(a,'#ffffff',f)

def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def add(a,b):return (a[0]+b[0],a[1]+b[1])
def mul(a,f):return (a[0]*f,a[1]*f)
def pts(v):return list(zip(v[0::2],v[1::2]))
def geo(s):
    a=[float(t) for t in s.split()]
    return pts(a)
@contextmanager
def field(o=(0,0),x=(1,0),y=(0,1)):
    c.saveState();c.transform(*x,*y,*o)
    try: yield
    finally:c.restoreState()
@contextmanager
def local(x,y,s=1,t=None):
    with field((x,y),(s,0),(0,s if t is None else t)):yield
def path(p,closed=True):
    q=c.beginPath();q.moveTo(*p[0])
    for pt in p[1:]:q.lineTo(*pt)
    if closed:q.close()
    return q
def setink(fill,stroke,width):
    if fill:c.setFillColor(HexColor(fill))
    if stroke:c.setStrokeColor(HexColor(stroke));c.setLineWidth(width)
def poly(p,fill=None,stroke=None,width=.28):
    setink(fill,stroke,width);c.drawPath(path(p),fill=int(bool(fill)),stroke=int(bool(stroke)))
def line(p,col=INK,w=.24,dash=None):
    setink(None,col,w)
    if dash:c.setDash(dash)
    c.drawPath(path(p,False),stroke=1,fill=0)
    if dash:c.setDash()
def L(x,y,u,v,col=INK,w=.24,dash=None):line([(x,y),(u,v)],col,w,dash)
def box(x,y,w,h,fill=None,stroke=None,lw=.23):
    setink(fill,stroke,lw);c.rect(x,y,w,h,fill=int(bool(fill)),stroke=int(bool(stroke)))
def circle(x,y,rx,col=None,st=None,lw=.22,ry=None):
    ry=rx if ry is None else ry
    setink(col,st,lw);c.ellipse(x-rx,y-ry,x+rx,y+ry,fill=int(bool(col)),stroke=int(bool(st)))
def txt(x,y,s,size=3.2,col=INK,font='r',align='l',maxw=0,track=0):
    s=str(s)
    if not s:return
    length=pdfmetrics.stringWidth(s,font,size)+max(0,len(s)-1)*track
    xs=min(1,maxw/length) if maxw and length else 1
    with field((x-{'l':0,'c':.5,'r':1}[align]*length*xs,y),(xs,0),(0,-1)):
        c.setFillColor(HexColor(col));t=c.beginText(0,0);t.setFont(font,size);t.setCharSpace(track);t.textOut(s);t.setCharSpace(0);c.drawText(t)
def clip(p):c.clipPath(path(p),stroke=0,fill=0)
def grad(p,p1,p2,colors,pos=None):
    c.saveState();clip(p);c.linearGradient(*p1,*p2,[HexColor(v) for v in colors],positions=pos,extend=True);c.restoreState()
def cross(x,y,s=1.65,col=SUB):
    L(x-s,y,x+s,y,col,.18);L(x,y-s,x,y+s,col,.18);circle(x,y,s*.63,None,col,.14)
def stripe(x,y,w,h,col):
    poly([(x,y+h),(x+h*.5,y),(x+h*.5+w,y),(x+w,y+h)],col)
def tag(x,y,w,text,col=INK,ink=WHITE,fs=3.2):
    box(x,y,w,6.7,col);txt(x+w/2,y+4.55,text,fs,ink,'mb','c',w-2,.15)

# Original two-ink stamps in a 100-unit crest. The animal silhouette is
# constant within a caliber; the tier code remains legible without color.
def emblem(kind,x,y,size,fg,bg):
    with local(x-size*.5,y-size*.5,size/100):
        def P(s,color=fg):poly(geo(s),color)
        def Q(s,col=fg,w=3):line(geo(s),col,w)
        def mirror(fn):
            fn()
            with local(100,0,-1,1):fn()
        if kind=='wolf':
            P('10 8 37 26 50 22 63 26 90 8 83 43 91 58 77 54 82 70 65 64 56 88 50 94 44 88 35 64 18 70 23 54 9 58 17 43')
            def half():
                P('17 19 32 31 22 35',bg);P('20 40 42 49 44 57 33 52',bg)
                P('25 49 35 57 30 59',bg);P('33 33 48 42 43 45',bg)
                P('35 61 43 56 47 74',bg)
            mirror(half);P('43 76 57 76 50 84',bg);P('44 87 56 87 50 90',bg)
        elif kind=='falcon':
            P('3 35 25 32 39 18 63 16 79 26 78 33 92 42 94 55 81 49 68 55 56 80 25 90 35 71 11 77 27 56 6 60 23 42')
            P('23 34 56 31 72 34 69 40 51 42 57 60 42 44',bg);circle(62,35,3,fg)
            P('74 35 78 41 88 44 74 43',bg);Q('22 68 37 53 44 53',bg,3.2);Q('38 75 52 58',bg,3.6)
        elif kind=='peak':
            P('3 77 28 29 37 46 53 12 95 77')
            P('15 68 29 38 32 54 28 52',bg);P('34 62 54 20 70 50 56 39 52 54 47 45',bg)
            P('26 77 48 57 44 75 62 46 77 77',bg);L(10,84,90,84,fg,4);circle(78,22,7,fg)
        elif kind=='bull':
            P('3 13 13 31 31 22 50 20 73 23 88 31 97 13 96 34 82 45 92 50 77 56 69 80 59 89 41 89 31 80 23 56 8 51 19 45 5 34')
            def half():
                P('17 37 31 31 19 42',bg);P('25 45 43 50 37 57',bg);P('36 76 43 72 46 80',bg)
            mirror(half);Q('31 70 43 65 57 65 69 70',bg,3);Q('42 28 52 33 63 27',bg,3.4)
        elif kind=='stag':
            def half():
                Q('46 51 39 37 18 28 10 11',fg,5);Q('22 30 22 12 29 4',fg,3.5);Q('38 36 32 19 40 9',fg,4);Q('24 31 9 29 4 23',fg,3.6)
                P('41 53 18 44 26 57 40 60')
            mirror(half);P('30 47 50 42 70 47 62 63 56 86 50 93 44 86 38 63')
            P('37 55 47 61 45 66',bg);P('63 55 53 61 55 66',bg);P('44 80 56 80 50 87',bg)
        elif kind=='hare':
            P('11 83 36 59 35 45 15 15 16 4 29 12 50 43 46 14 54 4 61 25 58 41 76 49 93 66 80 73 62 72 43 88')
            P('19 12 32 29 38 44',bg);P('57 54 67 54 70 59 60 60',bg);P('62 67 86 67 70 70',bg);P('14 72 37 61 25 72',bg)
        elif kind=='bear':
            circle(23,28,14,fg);circle(77,28,14,fg)
            P('13 36 34 17 64 17 85 31 93 67 77 64 81 78 53 91 29 83 16 70 7 73')
            P('21 38 42 44 38 50 26 49',bg);P('79 38 58 44 62 50 74 49',bg)
            P('26 72 43 52 57 52 73 72 58 81 42 81',bg);P('37 59 63 59 50 70');Q('50 70 50 76',fg,3)
        elif kind=='rhino':
            P('4 31 19 21 36 30 39 16 54 39 67 46 77 30 78 51 96 28 90 63 94 74 77 83 47 70 32 86 23 65 8 75')
            P('31 34 22 44 34 62 15 43',bg);P('43 42 57 50 47 51',bg);P('38 56 61 59 48 62',bg);circle(82,67,3.3,bg)
        elif kind=='pine':
            for cx,cy,h in [(23,33,45),(77,33,45),(50,7,72)]:
                with local(cx-h*.42,cy,h*.0084,h*.01):
                    P('50 0 9 48 29 44 3 72 22 68 0 93 45 93 45 102 55 102 55 93 100 93 78 68 97 72 71 44 91 48')
            L(6,86,94,86,fg,4);L(24,93,76,93,fg,2)
        elif kind=='owl':
            P('10 9 34 23 50 19 66 23 90 9 86 49 78 74 50 94 22 74 14 49')
            def half():
                circle(33,45,15,bg);circle(34,45,8,fg);circle(36,43,3,bg);Q('27 64 45 76',bg,3)
            mirror(half);P('45 54 55 54 50 67',bg)
        else:
            P('3 57 25 49 9 21 29 23 51 39 63 34 75 23 86 24 87 31 98 35 80 37 65 58 46 70 30 70 22 63 6 67')
            Q('17 28 35 44 47 43',bg,3.5);circle(80,29,2.2,bg);L(10,77,72,77,fg,3);L(27,85,89,85,fg,3)

def sku(a,t):
    name,uid,tier=a.variants()[t]
    return {'普通弹':'STD','标准弹':'STD','00 鹿弹':'00 BUCK','独头弹':'SLUG','箭型弹':'FLECHETTE','待命名':'SERIES '+ROMAN[t]}.get(name,name)

def frontshape(a):
    w,h,f=a.w,a.h,a.front;n=a.notch
    return [(0,0),(.38*w,0),(.42*w,n),(.58*w,n),(.62*w,0),(w,0),(w,f),(0,f)]

def flapshape(a):
    w,f=a.w,a.flap
    return [(0,0),(w,0),(w,f-2.2),(w-2.2,f),(2.2,f),(0,f-2.2)]

def stripe_code(n,x,y,w,h,tint):
    n=2 if n==4 else n
    s=w/(n*1.45-.45+.62)
    for j in range(n):
        a=x+j*1.45*s
        poly([(a,y+h),(a+.62*s,y),(a+1.62*s,y),(a+s,y+h)],tint)

def grain(w,h,seed,col,dense=1):
    r=random.Random(seed)
    for _ in range(int(w*h*.072*dense)):
        x,y=r.uniform(.1,w-.32),r.uniform(.1,h-.3)
        L(x,y,x+r.uniform(.07,.46),y+r.uniform(-.09,.16),col,r.uniform(.025,.13))

def crest(a,x,y,S,fg,bg):
    # octagonal printer's mark with witness lines
    with local(x-S*.5,y-S*.5,S/100):
        frame=geo('4 25 24 5 76 5 96 25 96 72 74 95 26 95 4 72')
        poly(frame,None,fg,1.8);emblem(a.emblem,50,50,84,fg,bg)
        for xx in (4,96):L(xx,39,xx,61,fg,3.6)

def barcode(x,y,w,h,col,seed):
    r=random.Random(9032+seed);z=0
    for i in range(43):
        dx=r.choice([1,1,1.5,2,3,3.5])
        if z+dx>=95:break
        if i%2==0:box(x+w*z/95,y,w*dx/95,h,col)
        z+=dx

def face(a,t,detail=1):
    w,f=a.w,a.front;base,accent,dk=PALETTE[t];p=frontshape(a)
    grad(p,(0,0),(0,f),[shade(base,.062),base,shade(base,-.145)])
    c.saveState();clip(p)
    box(0,0,.258*w,f,dk)
    for j in range(12):
        yy=f*(j+.4)/12
        L(.015*w,yy,.246*w,yy,shade(dk,.08),.08)
    # Deliberate relief in the ink, not in the geometry
    dark=mix(base,dk,.53)
    stripe_code(t,w*.739,f*.07,w*.238,f*.91,dark)
    L(.258*w,0,.258*w,f,CREAM,.32);L(.267*w,0,.267*w,f,accent,.27)
    badge=min(.206*w,.64*f)
    box(w*.128-badge*.47,f*.446-badge*.47,badge*.94,badge*.94,dk)
    crest(a,.128*w,.446*f,badge,CREAM,dk)
    txt(w*.128,.865*f,a.en,.088*f,accent,'mb','c',w*.19,.28)
    x=w*.30
    txt(x,.169*f,'CS',f*.096,CREAM,'a','l',.061*w,.12)
    txt(w*.954,.169*f,a.key+'    '+a.typecode,f*.072,CREAM,'mb','r',.267*w,.08)
    L(x,.248*f,w*.954,.248*f,accent,.26)
    txt(x,.665*f,a.cal,.465*f,CREAM,'i','l',.52*w)
    tagw=w*.119
    box(w*.835,f*.31,tagw,f*.365,CREAM)
    txt(w*.895,f*.606,ROMAN[t],.30*f,dk,'i','c',tagw*.83,.15)
    L(x,.73*f,w*.954,.73*f,accent,.28)
    tx=sku(a,t)
    txt(x,.935*f,tx,.195*f,CREAM,'a','l',w*.273,.12)
    stripe_code(t,w*.615,f*.806,w*.104,f*.104,CREAM)
    txt(w*.954,.905*f,'LOT  '+str(2400+17*a.num+t),.092*f,CREAM,'mb','r',w*.199)
    if detail:grain(w,f,78*a.num+33*t,shade(base,.21),1.12)
    c.restoreState()
    line(p+[p[0]],'#453b2d',.43)
    line([(1,.58),(.377*w,.58),(.417*w,a.notch+.55),(.583*w,a.notch+.55),(.623*w,.58),(w-.7,.58)],'#d9b885',.32)
    line([(.61,.8),(.61,f-.68),(w-.62,f-.68),(w-.62,.68)],'#c5a576',.19)
    if detail:
        rng=random.Random(a.num+t)
        for side in [0,w-.35]:
            for j in range(18):
                yy=rng.uniform(.5,f-1.1);L(side+.1,yy,side+.22,yy+rng.uniform(.14,.9),'#bf9666',rng.uniform(.065,.3))

def tab(a,t):
    w,f=a.w,a.flap; base,accent,dk=PALETTE[t]
    grad(flapshape(a),(0,0),(0,f),[shade(base,-.3),base,shade(base,-.13)])
    stripe_code(t,w*.035,.28*f,.14*w,.45*f,CREAM)
    txt(w*.205,f*.68,'COLD STEEL',f*.44,CREAM,'a','l',w*.273,.12)
    L(.5*w,.21*f,.5*w,.81*f,accent,.36)
    txt(w*.53,.68*f,a.cal,f*.46,CREAM,'i','l',w*.211)
    txt(w*.96,.68*f,sku(a,t),.39*f,CREAM,'mb','r',w*.18)
    poly(flapshape(a),None,'#513f2c',.39)
    L(.4,.67,w-.4,.67,'#d8b07c',.27)
    L(2.4,f-.61,w-2.4,f-.61,'#e9c393',.29)

def side(a,t):
    d,h,f=a.d,a.h,a.front;base,ac,dk=PALETTE[t];r=h-f
    p=[(0,r),(d*.7,0),(d,0),(d,h),(0,h)]
    grad(p,(0,0),(d,h),[shade(base,-.10),shade(base,-.25),shade(base,-.44)])
    c.saveState();clip(p)
    poly([(0,r),(d*.70,0),(d,0),(d,1.2),(d*.70,1.2),(0,r+1.2)],'#c09d71')
    box(0,r+.04*f,d,.315*f,dk)
    txt(d*.5,r+.257*f,a.cal,.215*f,CREAM,'i','c',d*.76)
    stripe_code(t,.14*d,r+.413*f,d*.72,f*.121,ac)
    box(.121*d,r+.615*f,d*.76,.282*f,'#d8ccae')
    barcode(.165*d,r+.655*f,d*.68,f*.13,'#382e23',a.num+t)
    txt(d*.5,r+.86*f,a.key+' '+CAP[t],f*.065,'#473626','mb','c',.625*d)
    c.restoreState()
    poly(p,None,'#3f3323',.4);L(d-.99,.4,d-.99,h-.6,'#986d4d',.26)
    L(.84,r+.45,.84,h-.5,'#dfb67e',.23)

def back(a,t):
    w,h=a.w,a.h;base,ac,dk=PALETTE[t]
    box(0,0,w,h,shade(base,-.08),INK,.34)
    box(w*.035,h*.105,w*.93,h*.79,'#e6dcc4',dk,.25)
    txt(.066*w,h*.34,'COLD STEEL    /    '+a.typecode,h*.123,dk,'a','l',.64*w)
    L(.065*w,h*.415,w*.93,h*.415,dk,.25)
    txt(.065*w,h*.67,a.cal,h*.235,dk,'i','l',.4*w)
    txt(.498*w,h*.661,sku(a,t),h*.139,dk,'mb','l',.24*w)
    txt(.065*w,h*.82,'LOT '+str(2400+a.num*17+t)+'   /   '+a.key+'   /   '+a.en,h*.075,dk,'mb','l',.60*w)
    barcode(.77*w,h*.488,w*.155,h*.29,dk,a.num+t)
    stripe_code(t,w*.789,h*.183,.14*w,h*.14,dk)
    L(w*.974,0,w*.974,h,CREAM,.2)

def roof(a,t):
    w,d=a.w,a.d; base,ac,dk=PALETTE[t]
    box(0,0,w,d,base,INK,.34);box(0,0,w*.25,d,dk)
    crest(a,w*.125,d*.50,min(d*.82,w*.199),CREAM,dk)
    txt(w*.28,d*.67,a.cal,d*.52,CREAM,'i','l',w*.329)
    txt(w*.65,d*.619,sku(a,t),d*.32,CREAM,'mb','l',w*.17)
    stripe_code(t,.854*w,d*.258,.114*w,d*.484,CREAM)
    L(0,1,w,1,'#ead0a4',.27);L(0,d-.95,w,d-.95,'#dea56f',.23)

def bullet(a,t,X,Y,pitch,sz,drop,tilt,side_shade=False):
    # External prop silhouettes. No section or cartridge dimensions.
    rx=pitch*.433
    if a.kind=='S':rx=pitch*.451
    fac=.82 if side_shade else 1.
    def metal(colors):
        return [shade(col,fac-1.) for col in colors]
    brass=metal(['#51311f','#ad6a35','#e5b464','#fff1b0','#b77b35','#e4b461','#77532b','#432d21'])
    copper=metal(['#4c291e','#b46136','#f3a86c','#ffdb9a','#aa5430','#84391d','#542b20'])
    steel=metal(['#182528','#546068','#e5e3d9','#8d9591','#3e4d55','#172427'])
    noir=metal(['#131a1c','#384047','#808387','#40464b','#202831','#11191e'])
    def fillpart(p,colors,s=1,outline='#3d3024',width=.24):
        grad(p,(-rx*s,0),(rx*s,0),colors)
        if outline:poly(p,None,outline,width)
    with field((X,Y),(1,0),(tilt,1)):
        ry=rx*drop
        if a.kind=='S':
            col={1:'#a53926',2:'#656b36',3:'#661f1b',4:'#245183'}[t]
            fillpart([(-rx,0),(rx,0),(rx,sz),(-rx,sz)],metal([shade(col,-.42),col,shade(col,.38),col,shade(col,-.4)]))
            for k in range(1,19):
                x=rx*math.cos(k*math.pi/19)
                L(x,ry*.9,x,sz,shade(col,-.32),.11)
            circle(0,0,rx,shade(col,.12),'#422e24',.27,ry)
            circle(0,0,rx*.82,shade(col,-.2),shade(col,.39),.33,ry*.82)
            if t==4:
                circle(0,0,rx*.73,'#928879','#514638',.4,ry*.72)
                circle(-rx*.22,-ry*.12,rx*.26,'#d2cac0',None,.2,ry*.14)
            else:
                for i in range(8):L(0,0,rx*.80*math.cos(i*.7854),ry*.8*math.sin(i*.7854),shade(col,.33),.19)
                circle(0,0,rx*.12,'#321b16',None,.2,ry*.13)
            return
        short=a.kind in ('P','V')
        tip=sz*(.38 if short else .50)
        nr=rx*(.905 if short else (.84 if a.kind=='X' else .665))
        if short:
            seq=[(0,.29),(.028,.46),(.1,.69),(.23,.82),(.47,.944),(.68,.995),(1,1)]
        else:
            seq=[(0,.036),(.046,.146),(.23,.442),(.47,.706),(.674,.866),(.84,.959),(1,1)]
        outline=[(-nr*r,tip*h) for h,r in reversed(seq)]+[(nr*r,tip*h) for h,r in seq]
        fillpart(outline,copper,nr/rx)
        if t in (2,3) and not short:
            frac=.53 if t==3 else .30
            z=frac*tip; capr=(.76 if t==3 else .54)*nr
            cap=[(-capr,z)]+[(-nr*r,tip*h) for h,r in reversed(seq) if h<frac]+[(nr*r,tip*h) for h,r in seq if h<frac]+[(capr,z),(0,z+.13*nr)]
            fillpart(cap,noir if t==3 else steel,capr/rx,width=.14)
        if short:
            if t==3:
                cap=[(-nr*r,tip*z) for z,r in reversed(seq[:5])]+[(nr*r,tip*z) for z,r in seq[:5]]+[(0,.515*tip)]
                fillpart(cap,noir,nr/rx,width=.15)
            if a.num==5 and t==2:
                circle(0,.036*tip,.34*nr,'#542d23','#f5bd7b',.15,.23*ry)
            H=tip+.12*ry
            fillpart([(-rx,H),(0,H+.55*ry),(rx,H),(rx,sz),(-rx,sz)],brass)
            line([(-rx,H+.46),(0,H+.55*ry+.46),(rx,H+.46)],'#ffe890',.22)
        else:
            H=tip+.142*sz
            fillpart([(-nr,tip),(-nr,H),(-rx,H+.127*sz),(-rx,sz),(rx,sz),(rx,H+.127*sz),(nr,H),(nr,tip),(0,tip+.1*nr)],brass)
            line([(-nr,tip+.31),(0,tip+.1*nr+.31),(nr,tip+.31)],'#f2c378',.16)
            line([(-nr,H),(0,H+.18*nr),(nr,H)],'#5f3921',.19)
            line([(-rx,H+.13*sz),(0,H+.13*sz+.17*nr),(rx,H+.13*sz)],'#ffe7ac',.29)
        L(-nr*.36,.30*tip,-nr*.58,tip*.80,'#fdd9a8',.105)

def axes(view):
    if view=='front':return (1,0),(0,0),(0,-1)
    if view=='left':return (0,0),(1,0),(0,-1)
    if view=='plan':return (1,0),(0,-1),(0,0)
    az,el=math.radians(29),math.radians(29)
    return (math.cos(az),math.sin(az)*math.sin(el)),(math.sin(az),-math.cos(az)*math.sin(el)),(0,-math.cos(el))
def point(v,x,y,z):
    A,B,C=v
    return (A[0]*x+B[0]*y+C[0]*z,A[1]*x+B[1]*y+C[1]*z)
def limits(a,view):
    w,d,h=a.w,a.d,a.h;v=axes(view)
    p=[point(v,x,y,z) for x in (0,w) for y in (0,d) for z in (0,h)]
    for x in (0,w):p.extend([point(v,x,d+d*CS,h+d*SN),point(v,x,d+d*CS-SN*a.flap,h+d*SN+CS*a.flap)])
    return (min(i[0] for i in p),min(i[1] for i in p),max(i[0] for i in p),max(i[1] for i in p))
CS,SN=math.sin(math.radians(22)),math.cos(math.radians(22))

def iso(a,t,x,y,W,H,detail=True):
    w,d,h,f=a.w,a.d,a.h,a.front
    v=axes('iso');A,B,C=v
    u0,v0,u1,v1=limits(a,'iso')
    s=min(W/(u1-u0),H/(v1-v0))
    px=x+(W-s*(u1-u0))*.5-s*u0
    py=y+(H-s*(v1-v0))*.5-s*v0
    base,ac,dk=PALETTE[t]
    def P(xx,yy,zz):return point(v,xx,yy,zz)
    def panel(l):
        return [P(*p) for p in l]
    with local(px,py,s):
        # Contact shadow built from nested washes. All geometry is vector.
        for j in range(11):
            r=1.-j/11
            poly(panel([(-r*1.5,-r*2,-.46),(w+r*9,-r*2,-.46),(w+r*12,d+r*4,-.46),(3,d+r*7,-.46)]),mix(PAPER,'#665337',(j+1)*.035))
        # Rear panel, kraft stock plus a reverse tuck with printed lip.
        G=P(0,d,h);V=add(mul(B,CS),mul(C,SN));T=add(G,mul(V,d))
        Q=add(mul(B,-SN),mul(C,CS))
        for xx in (0,w):
            end=P(xx,d,h);tip=add(end,mul(V,d))
            q=[end,tip,add(tip,mul(Q,a.flap*.76)),add(add(end,mul(V,d*.3)),mul(Q,a.flap*.47))]
            poly(q,'#936137','#4c3727',.36)
        with field(T,A,mul(V,-1)):
            grad([(0,0),(w,0),(w,d),(0,d)],(0,0),(0,d),['#986637','#dcaf73','#dbb581','#9b7247'],[0,.25,.72,1])
            box(0,0,w,d,None,'#603f27',.36)
            L(0,.55,w,.55,'#ffdb94',.31);L(1,d-.65,w-1,d-.65,'#795633',.31)
            L(2,1.4,2,d-1.2,'#886138',.17);L(w-2,1.4,w-2,d-1.2,'#886138',.17)
            if detail:
                grain(w,d,a.num*192,'#a77a47',2.2)
                txt(.051*w,.505*d,'COLD STEEL   /   PACKING DIV.',min(2.7,.09*d),'#754d2c','mb','l',.45*w)
                txt(.051*w,.644*d,'SERIES '+CAP[t]+'    •    '+a.en,2.2,'#80552d','mb','l',.42*w)
                crest(a,.89*w,.545*d,min(.123*w,d*.46),'#96693c','#d2a367')
        poly(panel([(0,d,0),(w,d,0),(w,d,h),(0,d,h)]),'#946534','#412c1c',.28)
        poly(panel([(0,0,0),(0,d,0),(0,d,h),(0,d*.70,h),(0,0,f)]),'#ac7c46','#432b1a',.34)
        # Sleeve top edge interrupts the kraft, leaving a thin fibre seam.
        with field(T,A,Q):tab(a,t)
        line([T,add(T,mul(A,w))],'#ffe0a3',.33)
        # Left tuck ear in front of the liner.
        ear=[T,add(T,mul(Q,a.flap*.87)),add(add(G,mul(V,.22*d)),mul(Q,a.flap*.68)),G]
        poly(ear,'#a47644','#57402c',.26)
        line(ear[1:3],'#efd29a',.31)
        deck=f*.75
        poly(panel([(0,0,deck),(w,0,deck),(w,d,deck),(0,d,deck)]),'#493728')
        pitch=(w-3.0)/a.cols
        for row in reversed(range(a.rows)):
            yy=1.5+(row+.5)*(d-3)/a.rows
            lift=h-.067*h
            for j in range(a.cols):
                xx=1.5+pitch*(j+.5)
                top=P(xx,yy,lift)
                if detail:
                    poly(panel([(xx-pitch*.47,yy-pitch*.4,deck),(xx+pitch*.47,yy-pitch*.4,deck),
                                (xx+pitch*.47,yy+pitch*.4,deck),(xx-pitch*.47,yy+pitch*.4,deck)]),'#392c21','#b69662',.25)
                bullet(a,t,*top,pitch,(h-f+a.notch+4)*.954,.47,0.,row>0)
        # Front and side faces close the portion of the cartridges inside.
        with field(P(w,0,h),B,mul(C,-1)):side(a,t)
        with field(P(0,0,f),A,mul(C,-1)):face(a,t,detail)
        line([P(w,0,f),P(w,0,0)],'#eac08b',.55)
        line([P(w,.1,f),P(w,d*.70,h),P(w,d,h)],'#ebc898',.64)
        # Front-wall board thickness and the exposed thumb cut.
        edge=[P(x0,0,f-y0) for x0,y0 in frontshape(a)[:6]]
        poly(edge+[add(pt,mul(B,1.15)) for pt in reversed(edge)],'#e9c99b','#624331',.125)
        line(edge,'#ffe4b5',.26)
    return lambda xx,yy,zz:(px+P(xx,yy,zz)[0]*s,py+P(xx,yy,zz)[1]*s)

# Orthogonal drawing functions. Coordinates are the same project mm used by
# the DXF writer. Front is the lowered wall, hinge is the high rear edge.
def dim(x,y,a,b,out,caption,sz=3.0):
    h=abs(x-a)>abs(y-b)
    co=TEAL
    if h:
        p=y+out
        L(x,y,x,p+math.copysign(1.25,out),co,.16);L(a,b,a,p+math.copysign(1.25,out),co,.16)
        L(x,p,a,p,co,.17)
        for j,k in [(x,1),(a,-1)]:
            poly([(j,p),(j+k*2.2,p+.42),(j+k*2.2,p-.42)],co)
        txt(.5*(x+a),p-.95,caption,sz,co,'mb','c')
    else:
        q=x+out
        L(x,y,q+math.copysign(1.2,out),y,co,.16);L(a,b,q+math.copysign(1.2,out),b,co,.16)
        L(q,y,q,b,co,.17)
        for j,k in [(y,1),(b,-1)]:
            poly([(q,j),(q+.42,j+k*2.2),(q-.42,j+k*2.2)],co)
        with field((q-.92,.5*(y+b)),(0,-1),(1,0)):txt(0,0,caption,sz,co,'mb','c')

def orthos(a,t):
    w,d,h,f=a.w,a.d,a.h,a.front
    r=h-f
    # Centre two registered projections and allocate space for dimension lines.
    k=.75
    x=240+(163-(w+d)*k-15)*.5
    y=126-h*k
    xs=x+w*k+15
    txt(236,48,'02     闭合正投影',4.35,INK,'b')
    txt(403,48,'S  3:4     /     mm',3.25,SUB,'mb','r')
    L(236,51,404,51,HAIR,.2)
    with local(x,y,k):
        box(0,0,w,h,WHITE,INK,.44)
        box(0,0,w,r,shade(TAB,.1))
        L(0,r,w,r,SUB,.21,[2,1])
        with local(0,r):face(a,t,False)
        tab(a,t)
        line([(0,0),(0,h),(w,h),(w,0),(0,0)],INK,.48)
        with local(w+15/k,0):
            box(0,0,d,h,WHITE,INK,.38)
            side(a,t)
            poly([(0,0),(d,0),(d*.70,r*.66),(0,r+1.6)],'#d6c5ab',INK,.31)
            L(1,1,d-1,1,SUB,.22,[1,.85])
            L(1,r+.76,d*.7,r*.66-.9,'#9e8061',.27)
    dim(x,y,x+w*k,y,-5,fmt(w))
    dim(x,y,x,126,-5,fmt(h))
    dim(xs,y,xs+d*k,y,-5,fmt(d))
    L(x-2,126.6,xs+d*k+2,126.6,HAIR,.18)
    txt(x+w*k/2,132,'正视  /  FRONT',3.25,SUB,'b','c')
    txt(xs+d*k/2,132,'右视  /  R',3.25,SUB,'b','c')
    # Section of the same fold, drawn open at 112 degrees
    txt(236,143,'03     俯视与开盖侧视',4.35,INK,'b')
    txt(403,143,'TOP  1:2    /    OPEN  3:10',3.25,SUB,'mb','r')
    L(236,146,404,146,HAIR,.2)
    k=.5
    lx=240+(82-w*k)*.5
    ly=174-d*k/2
    with local(lx,ly,k):roof(a,t)
    txt(281,197.8,'俯视  /  TOP',3.25,SUB,'b','c')
    k=.30
    ox=355; oy=191
    # Match physical lid, ear and tab angles in the open side elevation.
    with local(ox,oy,k):
        P=(d,-h);U=(d+d*CS,-h-d*SN);V=(U[0]-a.flap*SN,U[1]-a.flap*CS)
        shell=[(0,0),(d,0),P,(.70*d,-h),(0,-f)]
        poly(shell,'#e3dbca',INK,.55)
        for i in range(1,14):
            p=d*i/14
            L(p,-.7,p,-min(4.,p*.8),SUB,.27)
        L(1.6,-f+.2,1.6,-1.4,SUB,.36);L(d-1.6,-h+.3,d-1.6,-1.4,SUB,.36)
        L(0,-h,d,-h,SUB,.32,[2,1.5])
        poly([P,U,add(U,(-1.2,.5)),add(P,(-1.2,.5))],KRAFT,INK,.36)
        line([P,U,V],INK,.75)
        circle(*P,1,INK)
        for j in range(a.rows):
            Y=(j+.5)*d/a.rows
            L(Y,-h+3,Y,-2,HAIR,.27,[2,1])
        arc=[(d+math.cos(math.radians(v))*d*.55,-h-math.sin(math.radians(v))*d*.55) for v in range(68,181,4)]
        line(arc,TEAL,.57)
        L(d,-h,d+23,-h,TEAL,.33,[2,1.4])
    txt(ox+d*k+8.6,oy-h*k-2.5,'112°',3.25,TEAL,'mb','l')
    dim(ox,oy-f*k,ox,oy,-4.6,fmt(f),2.8)
    txt(365,197.8,'开盖  /  OPEN',3.25,SUB,'b','c')

def header(num,title,subtitle,code,total):
    c.saveState();c.translate(0,297*mm);c.scale(mm,-mm);c.setLineJoin(1);c.setLineCap(1)
    box(0,0,420,297,PAPER)
    box(0,0,420,3.2,INK)
    box(0,3.2,86,1.1,RED)
    for X in (8.2,411.8):
        for Y in (9,287.2):cross(X,Y,1.65,HAIR)
    txt(16,13.7,'FPSGAME     /     COLD STEEL',3.5,RED,'mb','l',0,.24)
    txt(16,28.3,title,10.25,INK,'b','l',257)
    txt(16,35.8,subtitle,3.75,SUB,'r','l',265)
    L(304,10.1,304,35.2,HAIR,.25)
    txt(311,14,'ITEM DESIGN   /   AMMUNITION',3.2,SUB,'mb','l',66,.12)
    txt(311,25.5,code,8.55,INK,'i')
    txt(311,33.3,'R1    ·    2026.12.31',3.5,SUB,'mb')
    L(379,10.1,379,35.2,HAIR,.25)
    txt(403,23.8,f'{num:02d}',12,INK,'i','r')
    txt(403,33.3,'/  '+str(total).zfill(2),3.6,SUB,'m','r')
    L(15.8,39.9,404.2,39.9,INK,.45)

def footer(left,right='单位 mm    /    A3 横版    /    游戏道具概念尺寸'):
    L(16,279.6,404,279.6,INK,.37)
    txt(16,287.3,left,3.28,SUB,'r','l',268)
    txt(404,287.3,right,3.27,INK,'b','r',113)
    c.restoreState();c.showPage()

def tickbox(x,y,w,h):
    for i,j,dx,dy in [(x,y,1,1),(x+w,y,-1,1),(x+w,y+h,-1,-1),(x,y+h,1,-1)]:
        line([(i+dx*3.5,j),(i,j),(i,j+dy*3.5)],HAIR,.23)
def background(x,y,w,h):
    for i in range(1,int(w/5)):
        L(x+5*i,y,x+5*i,y+h,GRID,.12 if i%4 else .205)
    for i in range(1,int(h/5)):
        L(x,y+5*i,x+w,y+5*i,GRID,.12 if i%4 else .205)
    tickbox(x,y,w,h)
def anchorletter(x,y,k,co):
    circle(x,y,2.53,co);txt(x,y+1.06,k,3.2,WHITE,'mb','c')

def label_strip(a):
    items=a.variants()
    N=len(items)
    L(16,204,404,204,INK,.36)
    txt(16,212,'04     包装贴面',4.4,INK,'b')
    txt(60,212,'FRONT ARTWORK    /    '+a.en,3.25,SUB,'mb','l',123,.14)
    txt(404,212,'同口径沿用徽记，斜纹数量与罗马数字标明等级。',3.36,SUB,'r','r')
    step=392/N
    for j,(tier,(name,uid,stage)) in enumerate(items.items()):
        X=16+j*step
        w=step-7
        k=min((w-1)/a.w,39/a.front)
        base,ac,dk=PALETTE[tier]
        if j:L(X-3.5,216.7,X-3.5,274.3,HAIR,.22)
        tag(X,216.9,15,ROMAN[tier],base)
        hint=CN[tier]+'  /  '+name if stage not in ('概念','未分阶') else ('基础款  /  '+name if stage=='未分阶' else CN[tier]+'  /  包装提案')
        txt(X+18.1,221.85,hint,4.35,base,'b','l',w-19)
        with local(X+(w-k*a.w)/2,246-a.front*k*.5,k):face(a,tier,False)
        if uid:
            txt(X+w*.5,272.3,uid,3.05,SUB,'m','c',w-4)
        else:
            txt(X+w*.5,272.3,'预留图案   /   尚无对应弹种',3.1,RED,'r','c',w-4)

def marker(n,start,elbow,end,txt1,txt2,right=False):
    line([start,elbow,end],TEAL,.28)
    circle(*start,.95,WHITE,TEAL,.33)
    X=end[0]
    anchorletter(X,end[1],n,TEAL)
    dx=-4 if right else 4; align='r' if right else 'l'
    txt(X+dx,end[1]-1.5,txt1,3.8,INK,'b',align,46)
    txt(X+dx,end[1]+3.5,txt2,2.8,SUB,'r',align,47)

def individual(a,page,total):
    title=f'{a.cal}   /   {a.use}纸盒'
    chosen=a.hero
    desc='折叠卡纸   ·   内侧原色牛皮纸   ·   '+a.animal+'徽记     /     闭合外廓  '+fmt(a.w)+' × '+fmt(a.d)+' × '+fmt(a.h)+' mm'
    header(page,title,desc,a.key,total)
    txt(16,48,'01     半开状态',4.35,INK,'b')
    txt(223,48,('红阶  ·  '+sku(a,chosen) if a.variants()[chosen][1] else '红阶包装提案')+'    /    轴测示意',3.35,RED,'b','r')
    background(16,52,207,148)
    at=iso(a,chosen,33,59,176,129,True)
    # Callouts are routed outwards, keeping the printed face unobstructed.
    A=at(.030*a.w,a.d,a.h)
    B=at(a.w-1.5-1.5*(a.w-3.)/a.cols,a.d-1.5-.5*(a.d-3)/a.rows,a.h*.895)
    C=at(.012*a.w,0,.16*a.front)
    line([A,(A[0]-6,A[1]-7),(20,A[1]-7)],TEAL,.24)
    circle(*A,.91,WHITE,TEAL,.28);anchorletter(20,A[1]-7,'A',TEAL)
    txt(24,A[1]-8.3,'翻盖压痕',3.2,INK,'b')
    line([B,(B[0]+8,B[1]-7),(217,B[1]-7)],TEAL,.24)
    circle(*B,.91,WHITE,TEAL,.28);anchorletter(217,B[1]-7,'B',TEAL)
    txt(218,B[1]-11.2,'露出封口' if a.kind=='S' else '露出弹头',3.2,INK,'b','r')
    line([C,(C[0]-6,C[1]+9),(21,C[1]+9)],TEAL,.24)
    circle(*C,.91,WHITE,TEAL,.28);anchorletter(21,C[1]+9,'C',TEAL)
    txt(25,C[1]+13.7,'纸板包边',3.2,INK,'b')
    txt(220,197.2,'OPEN  112°    /    '+a.key,3.08,SUB,'mb','r')
    L(229,43,229,200,HAIR,.2)
    orthos(a,chosen)
    label_strip(a)
    msg='盒内排列为外观示意，不代表拾取数量。各视图按标注比例绘制，未标注视图仅供造型参考。'
    if a.num==11:msg='12 号箭型弹与独头弹均为蓝阶，保留两种独立包装。红阶为预留款。'
    if a.num in (6,8,10):msg='当前基础弹种未设置等级。绿色与 I 标记为系列包装提案，不改变现有配置。'
    footer(msg)

def gallery(page,total):
    header(page,'弹药纸盒   /   全口径系列','折纸翻盖、压纹徽记与局部露弹      ·      11 种口径      /      红阶外观横向比较','CS   /   III',total)
    cw=98;ch=77
    for j,a in enumerate(ALL):
        X=15+cw*(j%4);Y=43+ch*(j//4)
        k=a.hero
        ix=X+47
        if j%4:L(X-2,Y+1,X-2,Y+ch-3,HAIR,.2)
        if j//4:L(X,Y-1,X+93,Y-1,HAIR,.2)
        iso(a,k,X+6,Y+2,80,56,False)
        txt(X+2,Y+65.6,a.cal,5.3,INK,'a','l',49)
        txt(X+92,Y+65.6,a.animal+'  /  '+a.en,3.35,SUB,'b','r',40)
        txt(X+2,Y+71.5,a.key,3.1,SUB,'mb')
        txt(X+92,Y+71.5,sku(a,k) if a.variants()[k][1] else '红阶提案',3.4,RED,'b','r')
    X=15+3*cw;Y=43+2*ch
    box(X,Y+2,93,70,INK)
    txt(X+6,Y+13,'包装识别',5.2,WHITE,'b')
    txt(X+86,Y+13,'KEY  /  01',3.1,'#d9d0b8','mb','r')
    for i,(title,meaning) in enumerate([('I','绿阶  /  单斜纹'),('II','蓝阶  /  双斜纹'),('III','红阶  /  三斜纹')]):
        b,ac,d=PALETTE[i+1];y=Y+19+i*11
        box(X+6,y,21,8,b);stripe_code(i+1,X+9,y+1.8,13.5,4.4,WHITE)
        txt(X+31,y+5.65,title,4.15,WHITE,'mb')
        txt(X+87,y+5.65,meaning,3.85,WHITE,'b','r')
    L(X+6,Y+54,X+86,Y+54,'#6e7f84',.25)
    txt(X+6,Y+61.8,'有专名的红阶款沿用游戏弹种。',3.32,WHITE,'r')
    txt(X+6,Y+67.4,'SERIES III 仅为预留包装。',3.32,WHITE,'r')
    footer('图案与纸盒比例提案。每款独立缩放以便比较，实际外廓尺寸见各口径分图。','CS    /    AMMUNITION     •     SERIES III')

def collection(page,total):
    header(page,'包装图案   /   等级与口径对照','同一口径沿用同一徽记，三档采用独立斜纹和色块。未分阶的基础弹种单列说明。','CS   /   ID',total)
    txt(17,48,'口径与徽记',3.9,INK,'b')
    for t in (1,2,3):
        X=94+(t-1)*105
        tag(X,43,14,ROMAN[t],PALETTE[t][0]);txt(X+17,47.9,CN[t],4.,INK,'b')
    rows=ALL
    for j,a in enumerate(rows):
        y=52+20.25*j
        L(16,y,404,y,HAIR,.18)
        crest(a,25,y+10.1,16.3,INK,PAPER)
        txt(37,y+8.6,a.cal,5.1,INK,'a','l',47)
        txt(37,y+15,a.key+'   /   '+a.animal,3.2,SUB,'b')
        for t in (1,2,3):
            X=94+(t-1)*105
            k=min(48/a.w,16/a.front)
            with local(X+(48-k*a.w)/2,y+10.1-k*a.front*.5,k):face(a,t,False)
            name,uid,tier=a.variants()[t]
            col=INK if uid else SUB
            words='箭型弹  /  独头弹' if (t==2 and a.num==11) else (name if uid else '预留包装')
            txt(X+52,y+8.8,words,3.85,col,'b','l',49)
            note='双蓝阶 · 见分图' if (t==2 and a.num==11) else ('未分阶 · 基础款' if tier=='未分阶' else (uid or 'CONCEPT'))
            txt(X+52,y+14.5,note,2.9,RED if not uid else SUB,'m' if note.isascii() else 'r','l',48)
    footer('12 号保留箭型弹与独头弹两种蓝阶贴面。提案只用于美术设计，不新增弹种或修改游戏数值。')

def startpdf(file,title):
    global c
    c=Canvas(str(OUT/file),pagesize=(420*mm,297*mm),pageCompression=1,invariant=1)
    c.setTitle(title);c.setAuthor('FPSGAME   /   Cold Steel')
    c.setCreator('FPSGAME  •  Prop design / cartons.py')
def plates():
    startpdf('CS_Ammo_Cartons_R1.pdf','冷钢弹药纸盒  /  包装设计与口径分图')
    P=len(ALL)+2
    seq=[('hero_'+a.key,lambda a=a,i=i:individual(a,i+1,P)) for i,a in enumerate(ALL)]
    seq.extend([('III',lambda:gallery(P-1,P)),('Index',lambda:collection(P,P))])
    for code,draw in seq:
        c.bookmarkPage(code);c.addOutlineEntry(code.replace('hero_',''),code)
        draw()
    c.save()
    with (OUT/'CS_Ammo_Catalogue.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        out=csv.writer(fp)
        out.writerow(['分图','口径','徽记','贴面','显示标签','现有弹种','物品 ID','表内等级','设计状态','道具纸盒外廓 mm'])
        for a in ALL:
            for t,(label,uid,tier) in a.variants().items():
                out.writerow([a.key,a.cal,a.animal,ROMAN[t],sku(a,t) if sku(a,t)!='+P' else "'+P",label if uid else '',uid,tier,
                    '原弹种' if uid and tier!='未分阶' else ('基础款待定色' if uid else '预留包装，不定义弹种'),
                    f'{a.w} × {a.d} × {a.h}'])

def comparison():
    startpdf('CS_Ammo_Open_Sets_R1.pdf','冷钢弹药纸盒  /  三档开盒对照')
    for page,chosen in enumerate([ALL[0:4],ALL[4:8],ALL[8:]],1):
        c.bookmarkPage('Set%d'%page)
        c.addOutlineEntry('Set %d'%page,'Set%d'%page)
        header(page,'三档开盒对照   /   '+chosen[0].key+' — '+chosen[-1].key,
               '同款盒型与徽记    ·    颜色、斜纹和罗马数字识别等级    ·    同一行使用相同比例','CS   /   SET',3)
        start=80
        txt(16,49.2,'口径   /   系列',3.65,INK,'b')
        for k in (1,2,3):
            X=start+(k-1)*109
            col=PALETTE[k][0]
            tag(X,43.6,14,ROMAN[k],col)
            txt(X+17,48.8,CN[k]+'   /   '+['基础款','双斜纹','三斜纹'][k-1],3.8,col,'b')
            stripe_code(k,X+88,45.1,15,3.8,col)
        for j,a in enumerate(chosen):
            Y=53+j*56
            L(16,Y,404,Y,HAIR,.22)
            txt(16,Y+12,a.key,3.6,SUB,'mb')
            txt(16,Y+21,a.cal,6.1,INK,'a','l',55)
            crest(a,26,Y+36,19,INK,PAPER)
            txt(39,Y+35,a.animal,4.2,INK,'b')
            txt(39,Y+41,a.en,3.5,SUB,'mb')
            for k,(name,uid,stage) in a.variants().items():
                X=start+(min(k,3)-1)*109
                y=Y
                if k==4:
                    X=start+109
                    y=Y+56
                    L(16,y,404,y,HAIR,.22)
                    txt(16,y+13,'CS-11   /   II-B',3.6,SUB,'mb')
                    txt(16,y+23,'12 GA',6.1,INK,'a')
                    txt(16,y+31,'独头弹',4.2,SUB,'b')
                    txt(start,y+20,'同阶异款',4.8,INK,'b')
                    txt(start,y+29,'两种蓝阶霰弹沿用相同的飞鸭徽记。',3.55,SUB,'r')
                    txt(start,y+36,'用弹种名称、壳色与封口轮廓区分。',3.55,SUB,'r')
                    txt(start+225,y+20,'包装边界',4.8,INK,'b')
                    txt(start+225,y+29,'图示只表达开盒后的外观。',3.55,SUB,'r')
                    txt(start+225,y+36,'不改变掉落数量或装填规则。',3.55,SUB,'r')
                co=PALETTE[k][0]
                L(X-4,y+4,X-4,y+52,HAIR,.18)
                iso(a,k,X+1,y+3,63,48,False)
                txt(X+67,y+22,sku(a,k),4.95,co,'i','l',35)
                if a.kind=='S':
                    finish={1:'红壳折口',2:'绿壳折口',3:'绛红壳折口',4:'蓝壳卷口'}[k]
                elif a.kind in ('P','V'):
                    finish='深色顶标' if k==3 else ('凹口轮廓' if a.num==5 and k==2 else '铜色圆头')
                else:
                    finish={1:'铜色弹尖',2:'银灰尖标',3:'深色尖标'}[k]
                txt(X+67,y+29,finish,3.5,INK,'b','l',36)
                note='预留包装' if not uid else ('基础款未分阶' if stage=='未分阶' else (name if a.kind=='S' else (a.key+' / '+CAP[k])))
                txt(X+67,y+36,note,2.9,SUB,'r')
        footer('各行按版面独立缩放。未定义弹种采用 SERIES 编号，不新增物品。','CS    /    AMMUNITION     •     COLOR KEY')
    c.save()

if __name__=='__main__':
    plates()
    comparison()
