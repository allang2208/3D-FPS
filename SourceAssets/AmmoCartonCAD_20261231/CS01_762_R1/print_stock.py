"""Generate flat ink plates for CS-01 from the R1 vector masters, with no camera projection."""
from pathlib import Path
import json
import sys
import subprocess
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import cartons as art

PACK=art.ALL[0]
OUT=HERE/'Print'
OUT.mkdir(exist_ok=True)
S=212.
# Coordinates in planar UV artwork mm, origin at top left. Re-use the same
# flats for both sides, mirrored in 3D by changing the physical face axes.
areas=dict(front=[3,3,128,46],side=[135,3,30,62],back=[3,52,128,62],
           lid=[3,117,128,30],flap=[3,150,128,PACK.flap],liner=[3,177,128,30],
           floor=[135,69,30,128])

def inner(a,t):
    w,d=a.w,a.d
    # Keep the board interior uncoated. Only the printer's stamp, corner
    # scores and score shadows belong in this flat, not the studio lighting.
    art.box(-.5,-.5,w+1,d+1,'#c89b66')
    art.L(.4,.83,w-.4,.83,'#d6ae78',.19)
    art.L(1.1,d-.78,w-1.1,d-.78,'#966c47',.25)
    for x in (1.65,w-1.65):art.L(x,1.3,x,d-.9,'#9f764c',.19)
    art.txt(.051*w,.505*d,'COLD STEEL   /   PACKING DIV.',2.7,'#69462f','mb','l',.45*w)
    art.txt(.051*w,.644*d,'SERIES '+art.CAP[t]+'    •    '+a.en,2.2,'#745037','mb','l',.42*w)
    art.crest(a,.89*w,.545*d,min(.123*w,d*.46),'#8a5e3e','#c89b66')
    art.grain(w,d,192,'#9f723f',2.2)

def bottom(a,t):
    with art.field((0,a.w),(0,-1),(1,0)):
        art.box(0,0,a.w,a.d,art.PALETTE[t][2])
        art.stripe_code(t,5,9.5,17,10,art.CREAM)
        art.txt(28,16.5,'CS-01    /    '+art.sku(a,t)+'    /    WOLF',5.2,art.CREAM,'mb')
        art.txt(28,22,'COLD STEEL    ·    LOT '+str(2417+t),2.65,art.CREAM,'mb')
        art.barcode(92,7,28,13,art.CREAM,12+t)

def make(t):
    stem=OUT/('CS01_'+art.sku(PACK,t))
    pdf=stem.with_suffix('.pdf')
    c=art.c=Canvas(str(pdf),pagesize=(S*mm,S*mm),invariant=1,pageCompression=1)
    c.setTitle('CS-01  /  '+art.sku(PACK,t)+'  /  Flat print master')
    c.translate(0,S*mm);c.scale(mm,-mm)
    c.setLineJoin(1);c.setLineCap(1)
    art.box(0,0,S,S,art.PALETTE[t][0])
    for key,fn in [('front',art.face),('back',art.back),('side',art.side),
                   ('lid',art.roof),('flap',art.tab),('liner',inner),('floor',bottom)]:
        x,y,w,h=areas[key]
        with art.local(x,y):fn(PACK,t)
    c.showPage();c.save()
    subprocess.run(['pdftoppm.exe','-singlefile','-scale-to','4096','-png',str(pdf),str(stem)],check=True)

for tier in (1,2,3):make(tier)
(OUT/'uv.json').write_text(json.dumps(dict(artboard=S,panels=areas,
    width=PACK.w,depth=PACK.d,height=PACK.h,front=PACK.front,notch=PACK.notch,flap=PACK.flap,
    angle=112,outline=art.frontshape(PACK),tongue=art.flapshape(PACK),
    tiers=[dict(id=PACK.variants()[n][1],code=art.sku(PACK,n),base=art.PALETTE[n][0],
        dark=art.PALETTE[n][2],lot=2417+n) for n in (1,2,3)]),indent=2),encoding='utf8')
