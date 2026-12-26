"""R8. The first two hand shapes come from the two supplied photos.
Angles are art-directed in palm space. Preserve bind offsets and twist.
0=open reference, .56=second reference, 1=final contraction.
"""
import math, hashlib, json
from math import sin, cos, radians
from pathlib import Path
def smooth(t,a,b):
    u0=max(0.,min(1.,(t-a)/(b-a)))
    return u0*u0*(3.-2.*u0)

def lerp(a,b,k):return a+(b-a)*k

def mul(a,b):
    x,y,z,w=a
    X,Y,Z,W=b
    return (w*X+x*W+y*Z-z*Y,w*Y+y*W+z*X-x*Z,w*Z+z*W+x*Y-y*X,w*W-x*X-y*Y-z*Z)
def inv(a):return (-a[0],-a[1],-a[2],a[3])
def unit(v):
    n=math.sqrt(sum(q*q for q in v))
    return tuple(q/n for q in v)
def rotate(q,v):return mul(mul(q,tuple(v)+(0.,)),inv(q))[:3]
def rx(d):return (sin(radians(d*.5)),0.,0.,cos(radians(d*.5)))
def ry(d):return (0.,sin(radians(d*.5)),0.,cos(radians(d*.5)))
def arc(a,b):
    x,y,z=unit(a)
    X,Y,Z=unit(b)
    return unit((y*Z-z*Y,z*X-x*Z,x*Y-y*X,1+x*X+y*Y+z*Z))
def aim(fan,flex):return mul(ry(fan),rx(flex))
def basis(v):
    x,y,z=unit(v)
    return aim(math.degrees(math.atan2(x,z)),math.degrees(math.asin(-y)))

# Absolute segment flexion relative to the palm. Radial spread diminishes
# during closure. The outer fingers lead on the way in.
SHAPES={
    'index': ((-2,2,3),(7,23,40),(22,77,108),(41,108,154)),
    'middle':((-1,0,0),(10,26,43),(26,83,117),(47,116,160)),
    'ring':  ((-2,-3,-3),(12,30,49),(31,89,126),(52,120,165)),
    'little':((6,2,0),(14,33,50),(30,87,121),(56,124,167))
}
# Metacarpal, proximal and distal directions of the opposing thumb.
THUMB=[
    ((-.56,-.44,.72),(-.33,-.63,.72),(.15,-.78,.69)),
    ((-.435,-.723,.572),(.295,-.88,.368),(.805,-.53,.305)),
    ((-.30,-.628,.73),(.525,-.64,.585),(.92,-.27,.365))
]
def qpose(progress,bind):
    Q={k:unit(row['world'][1]) for k,row in bind.items()}
    for digit,(name,data) in enumerate(SHAPES.items()):
        for n in range(3):
            b=name+'_%02d'%(n+1)
            a=smooth(progress,.042*n+.023*(3-digit),.48+.036*n+.009*(3-digit))
            z=smooth(progress,.56+.022*n+.012*(3-digit),.924+.022*n+.009*(3-digit))
            flex=lerp(lerp(data[1][n],data[2][n],a),data[3][n],z)
            fan=lerp(lerp(data[0][0],data[0][1],a),data[0][2],z)
            current=Q[b]
            Q[b]=mul(mul(aim(fan,flex),inv(basis(rotate(current,(0.,-1.,0.))))),current)
        # Bring the outer two metacarpals in as the palm cups.
        stem=name+'_metacarpal'
        angle=(1.2 if name=='index' else -1.9 if name=='ring' else -3.9 if name=='little' else 0.)
        Q[stem]=mul(ry(angle*(.35+.65*smooth(progress,.06,.47))),Q[stem])
    for n in range(3):
        b='thumb_%02d'%(n+1)
        a=smooth(progress,.045+.069*n,.49+.035*n)
        z=smooth(progress,.575+.048*n,.94+.03*n)
        target=[lerp(lerp(x,y,a),w,z) for x,y,w in zip(THUMB[0][n],THUMB[1][n],THUMB[2][n])]
        # Carry the metacarpal's axial roll to the two smaller segments.
        pre=mul(Q[bind[b]['parent']],bind[b]['local'][1])
        Q[b]=mul(arc(rotate(pre,(0.,-1.,0.)),target),pre)
    return {b:unit(mul(inv(Q[row['parent']]),Q[b])) if row['parent'] in Q else Q[b] for b,row in bind.items()}


def make_tracks(bind):
    frames=[qpose(j/120.,bind) for j in range(121)]
    return dict(hz=120,mesh='/Game/Monsters/FleshHand/SK_FleshHand_Green.SK_FleshHand_Green',
        recipe=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12],
        transforms={b:dict(parent=r['parent'],translation=r['local'][0],scale=r['local'][2],
        rotations_xyzw=[row[b] for row in frames]) for b,r in bind.items()})

if __name__=='__main__':
    folder=Path('F:/FPSGAMEData/ArtProduction/HandBrain/ThroatR8_20261226')
    value=make_tracks(json.loads((folder/'bind.json').read_text(encoding='utf8')))
    (folder/'finger-tracks.json').write_text(json.dumps(value,separators=(',',':')),encoding='utf8')
