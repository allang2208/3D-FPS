"""ArcaneCirclesV3 packed channels. Keep the mine astrolabe and compose new bind-runes."""
import math
from pathlib import Path
import random
import sys
from PIL import Image, ImageDraw

project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Skills'))
import generate_arcane_circle_textures_v3 as arc

out=project/'SourceAssets/HandBrain20260910/SigilR10'
out.mkdir(exist_ok=True,parents=True)
layers=[Image.new('L',(arc.SIZE_HI,arc.SIZE_HI)) for i in range(4)]
rim,script,heart,jewels=map(ImageDraw.Draw,layers)
tau=math.tau
p=arc.polar
for draw,rings in (
    (rim,[(.968,12),(.95,5),(.892,7),(.806,9),(.793,4)]),
    (script,[(.768,8),(.755,3),(.594,3),(.581,8)]),
    (heart,[(.548,9),(.532,4),(.362,7),(.348,3),(.214,7),(.16,5)])):
    for r,width in rings:arc.draw_ring(draw,r,width,250 if width>5 else 204)
for i in range(360):
    t=i*tau/360
    radius,width=(.892,6) if i%30==0 else (.902,5) if i%15==0 else (.916,4) if i%5==0 else (.930,2)
    arc.draw_seg(rim,p(radius,t),p(.968 if i%30==0 else .949,t),width,230)
for i in range(12):
    t=i*tau/12
    arc.draw_diamond(rim,.852,t,.056,.017,width_px=5,outline_val=255)
    arc.draw_diamond(rim,.852,t,.028,.008,fill_val=255)
    arc.draw_medallion(rim,.848,t+tau/24,.036,mode='frost')
    arc.draw_dot(jewels,p(.968,t),14,240)
    for stride,width in ((2,5.2),(3,3.6)):
        arc.draw_clipped_chord(rim,p(.944,t),p(.944,t+stride*tau/12),.808,.946,width,235)
    for stride,width in ((4,6),(2,4)):
        arc.draw_clipped_chord(heart,p(.544,t),p(.544,t+stride*tau/12),.216,.544,width,237)
    arc.draw_seg(heart,p(.214,t),p(.352,t),5,225)
    arc.draw_diamond(heart,.452,t,.036,.014,width_px=4.5,outline_val=245)
    arc.draw_seg(heart,p(.214,t),p(.214,t+tau/6),5,250)
    for r in (.548,.362):arc.draw_dot(jewels,p(r,t),12,245)

# Seeded stems, paired hooks and countersigns. No frame-time RNG or text/font dependencies.
rng=random.Random(0x48423130)
alphabet=list(range(len(arc.GLYPH_DEFS)))
rng.shuffle(alphabet)
for i in range(32):
    t=i*tau/32
    glyph=alphabet[i%len(alphabet)]
    arc.draw_glyph(script,glyph,.675,t,.054,.034,9.5,5.5,5.4)
    sign=rng.choice((-1,1))
    r=.675+.066*sign
    d=rng.uniform(.013,.024)
    arc.draw_polyline(script,[p(r,t-d),p(r-sign*.006,t),p(r,t+d)],4.5,245)
    arc.draw_dot(script,p(.675-.064*sign,t),5.5,240)
    arc.draw_divider(script,rng.randrange(3),.675,t+tau/64,.049)
    if not i%4:arc.draw_dot(jewels,p(.675,t+tau/64),12,230)
arc.pack_and_save(*layers,arc.build_radial_grid(),.135,(.565,.785),out/'T_HB10_BloodSigil_2K.png')
