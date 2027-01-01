"""Expand the approved vector masters to all released carton designs."""
from pathlib import Path
import json, subprocess, sys
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from PIL import Image, ImageDraw
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent))
import cartons as art

out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
def liner(a,t):
    w,d=a.w,a.d
    art.box(-.5,-.5,w+1,d+1,'#c89b66')
    art.L(.4,.83,w-.4,.83,'#d6ae78',.19)
    art.L(1.1,d-.78,w-1.1,d-.78,'#966c47',.25)
    for x in (1.65,w-1.65):art.L(x,1.3,x,d-.9,'#9f764c',.19)
    art.txt(.051*w,.505*d,'COLD STEEL   /   PACKING DIV.',2.7,'#69462f','mb','l',.45*w)
    art.txt(.051*w,.644*d,'SERIES '+art.CAP[t]+'    •    '+a.en,2.2,'#745037','mb','l',.42*w)
    art.crest(a,.89*w,.545*d,min(.123*w,d*.46),'#8a5e3e','#c89b66')
    art.grain(w,d,192,'#9f723f',2.2)

def sole(a,t):
    with art.field((0,a.w),(0,-1),(1,0)):
        w,d=a.w,a.d
        art.box(0,0,w,d,art.PALETTE[t][2])
        art.stripe_code(t,5,d*.32,17,10,art.CREAM)
        art.txt(28,d*.55,a.key+'    /    '+art.sku(a,t)+'    /    '+a.en,5.2,art.CREAM,'mb','l',w*.68-28)
        art.txt(28,d*.74,'COLD STEEL    ·    LOT '+str(2417+t),2.65,art.CREAM,'mb','l',w*.68-28)
        art.barcode(.72*w,.23*d,.22*w,.43*d,art.CREAM,12+t)

def atlas(a,t,panels,S,f):
    pdf=f.with_suffix('.pdf')
    c=art.c=Canvas(str(pdf),pagesize=(S*mm,S*mm),invariant=1,pageCompression=1)
    c.translate(0,S*mm);c.scale(mm,-mm)
    c.setLineJoin(1);c.setLineCap(1)
    art.box(0,0,S,S,art.PALETTE[t][0])
    for key,fn in [('front',art.face),('back',art.back),('side',art.side),
                   ('lid',art.roof),('flap',art.tab),('liner',liner),('floor',sole)]:
        x,y,w,h=panels[key]
        with art.local(x,y):fn(a,t)
    c.showPage();c.save()
    subprocess.run(['pdftoppm.exe','-singlefile','-scale-to','4096','-png',str(pdf),str(f)],check=True)

catalog=[]
for a in art.ALL:
    w,d,h,f=a.w,a.d,a.h,a.front
    panels=dict(front=[3,3,w,f],side=[w+7,3,d,h],back=[3,6+f,w,h],
        lid=[3,9+f+h,w,d],flap=[3,12+f+h+d,w,a.flap],
        liner=[3,15+f+h+d+a.flap,w,d],floor=[w+7,h+7,d,w])
    S=max((w+d+12)/.83,18+f+h+d*2+a.flap,w+h+10)
    if a.num==1:
        wolf=base.parent/'CS01_762_R1/Print'
        data=json.loads((wolf/'uv.json').read_text())
        S,panels=data['artboard'],data['panels']
    pack=dict(artboard=S,panels=panels,width=w,depth=d,height=h,front=f,notch=a.notch,flap=a.flap,
        angle=112,outline=art.frontshape(a),tongue=art.flapshape(a),kind=a.kind,cols=a.cols,rows=a.rows,
        label=a.key+' '+a.en,tiers=[])
    for t,(_,uid,_) in a.variants().items():
        if not uid: continue
        code=art.sku(a,t)
        p=out/uid
        if a.num==1: src=wolf/('CS01_'+code+'.png')
        else:
            src=p.with_suffix('.png')
            if not src.exists(): atlas(a,t,panels,S,p)
        baseink,_,dark=art.PALETTE[t]
        hull={'ammo_12g':'#982d27','ammo_12g_flechette':'#606244','ammo_12g_slug':'#224a86'}.get(uid,'#94582a')
        swatches=['#c19a69','#d8b788','#825d3d','#74573e','#49372b','#d6a661','#fad48b','#d88655','#b5bdc3','#292e36','#7a542b','#edd0a2','#98693e',baseink,dark,hull]
        img=Image.open(src).convert('RGB').resize((2048,2048),Image.Resampling.LANCZOS)
        mask=Image.new('RGB',(256,256),(0,192,0))
        for i,color in enumerate(swatches):
            ImageDraw.Draw(img).rectangle((1792,i*128,2047,i*128+127),fill=color)
            metal=5<=i<=10
            ImageDraw.Draw(mask).rectangle((224,i*16,255,i*16+15),fill=(226 if metal else 0,80 if metal else 167,0))
        img.save(out/('T_'+uid+'.png'))
        mask.save(out/'T_CartonFinish.png')
        pack['tiers'].append(dict(id=uid,code=code,t=t,base=baseink,dark=dark,hull=hull,source=str(src.relative_to(out)) if a.num!=1 else 'CS01_'+code+'.png'))
        print(uid,flush=True)
    catalog.append(pack)
(out/'cartons.json').write_text(json.dumps(catalog,indent=2),encoding='utf8')
