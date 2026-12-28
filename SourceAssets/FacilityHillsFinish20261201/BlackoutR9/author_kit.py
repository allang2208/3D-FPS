"""Blackout. Modular service galleries, real expansion joints, machines and guard fittings."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meshkit import *
from design import *
(SRC/'Meshes').mkdir(exist_ok=True)
(SRC/'Kit').mkdir(exist_ok=True)
lib={}
def save(g,suffix,solid=False,r=.16,n=2):
    key='SM_B9_'+suffix
    lib[key]=dict(slots=g.save(key,r,n),solid=solid)
    write(BATCH/'kit.json',lib)
def unit(k):
    g=Kit()
    # Feet with isolated elastomer pads and shear bolts.
    for x in (-113,113):
        for y in (-42,39):
            g.turned((x,y,0),(0,0,1),[(0,10),(2,10),(3,8),(8,8),(9,10),(11,10)],'seal',16)
            g.rod((x,y,10),(x,y,19),5,'trim',8)
        g.box(x,0,16,14,110,8,'steel')
    g.box(0,-4,24,274,112,12,'iron')
    g.box(0,52,23,264,2,7,'accent')
    for x in range(-124,125,31):g.rod((x,52,23),(x,55,23),1.75,'trim',6)
    return g
def case(g,x,y,z,w,h,depth):
    g.box(x,y-depth/2,z+h/2,w,depth,h,'accent')
    g.box(x,y+.4,z+h/2,w-6,1,h-5,'seal')
    g.box(x,y+1.5,z+h/2,w-8,1.4,h-7,'steel')
    for a in (-1,1):
        for b in (-1,1):g.rod((x+a*(w/2-7),y+2,z+h/2+b*(h/2-7)),(x+a*(w/2-7),y+3.1,z+h/2+b*(h/2-7)),1,'trim',6)
    for i in range(6):g.box(x,y+3,z+10+i*3.5,w*.64,2.6,1,'iron')
def valve(g,x,y,z):
    g.flange(x,y,z,14)
    g.rod((x,y,z),(x,y+22,z),3,'trim')
    for i in range(4):
        a=pi/2*i+.34
        g.rod((x,y+20,z),(x+18*cos(a),y+20,z+18*sin(a)),1.4,'red')
    g.turned((x,y+20,z),(0,1,0),[(sin(i*pi/4)*1.8,18+cos(i*pi/4)*1.8) for i in range(8)],'red',32,True)
def drum(g,x,z,r,window=True):
    # Deep roll-formed annular lip and a recessed, ribbed chamber.
    g.turned((x,47,z),(0,1,0),[(-12,r),(-4,r*1.06),(0,r*1.06),(3,r),(5,r*.98),(5,r*.86),(2,r*.81),(-8,r*.81),(-12,r*.84)],'trim',48,True)
    g.rod((x,44,z),(x,46,z),r*.82,'seal',40)
    if window:
        for i in range(3):
            a=i*pi/1.5
            g.rod((x+cos(a)*r*.6,46,z+sin(a)*r*.6),(x+cos(a+.7)*r*.58,46,z+sin(a+.7)*r*.58),2,'steel')
    else:
        g.turned((x,46,z),(0,1,0),[(0,r*.78),(4,r*.77),(8,r*.56),(9,r*.23)],'accent',40)
        valve(g,x,54,z)
    for i in range(12):
        a=i*pi/6
        g.rod((x+r*.925*cos(a),51,z+r*.925*sin(a)),(x+r*.925*cos(a),54,z+r*.925*sin(a)),1.1,'iron',6)
    g.pipe([(x+r,42,z-13),(x+r,61,z-13),(x+r,61,z+13),(x+r,42,z+13)],2,'steel')
def vessel(g,x,r,h,mat='accent'):
    g.turned((x,-3,30),(0,0,1),[(0,r*.78),(3,r*.87),(9,r),(h-20,r),(h-11,r*.94),(h-5,r*.72),(h,r*.31),(h+6,r*.31)],mat,36)
    for z in (46,h//2+34,h+7):
        g.turned((x,-3,z),(0,0,1),[(-3,r),(-2,r+1.7),(2,r+1.7),(3,r),(2,r-.5),(-2,r-.5)],'steel',32,True)
    g.rod((x,-3,30+h),(x,-3,44+h),r*.175,'steel')
    g.pipe([(x,-3,h+42),(x+16,-3,h+42),(x+16,-24,h+42),(x+16,-24,h+18)],2,'trim')
def equipment(zone,kind):
    g=unit(kind)
    if zone=='medical' and kind==0 or zone=='staff_living' and kind==0:
        sterile=zone=='medical'
        for x in (-67,67):
            case(g,x,40,30,131,170,94)
            drum(g,x,110,47,not sterile)
            g.box(x,44,182,103,6,20,'iron')
            for j in range(4):g.rod((x+j*8-38,46,182),(x+j*8-38,50,182),2.4,'signal' if j==0 else 'seal')
            g.dial(x+32,51,182,8)
            if sterile:
                for s in (-1,1):g.rod((x+s*45,47,70),(x+s*45,47,152),2,'trim')
    elif zone=='medical':
        for x in (-102,-34,34,102):
            vessel(g,x,26,150,'trim' if x<0 else 'accent')
            g.dial(x,24,190,9)
            g.pipe([(x,-3,190),(x,-3,211),(x,32,211),(x,32,185)],2.5,'steel')
            g.rod((x,23,184),(x,32,184),5,'iron')
        for h in (66,135):
            g.box(0,24,h,264,4,8,'iron')
            for x in (-130,0,130):g.box(x,20,h,4,20,9,'yellow')
        g.rod((-126,31,211),(126,31,211),5,'trim')
    elif zone=='staff_living':
        for i in range(5):
            x=(i-2)*53
            case(g,x,45,30,52,191,98)
            for z in (75,184):g.rod((x-19,47,z-6),(x-19,47,z+6),1.5,'iron')
            g.pipe([(x+14,46,109),(x+14,55,109),(x+14,55,128),(x+14,46,128)],1.4,'iron')
            g.box(x,48,185,26,1,15,'accent');g.label(x,48.7,185,str(415+i),9)
    elif zone=='freight' and kind==0:
        for x in (-119,119):
            g.box(x,0,64,14,98,68,'accent');g.flange(x,51,58,11)
        for x in range(-104,105,16):
            g.rod((x,-50,94),(x,52,94),7,'trim',18)
            g.rod((x,-55,94),(x,56,94),3,'iron',6)
        for y in (-51,51):
            g.box(0,y,82,273,5,22,'steel')
            for x in range(-125,128,32):g.box(x,y*1.067,76,13,1.4,5,'yellow')
        g.pipe([(-116,-30,96),(-116,-30,212),(116,-30,212),(116,-30,96)],5,'yellow')
        for x in (-113,113):
            g.box(x,-30,161,14,25,35,'iron')
            g.rod((x-9,-30,161),(x+9,-30,161),6,'signal')
    elif zone=='freight':
        for x in (-105,105):
            g.box(x,0,76,14,91,92,'steel')
            g.rod((x-11,0,117),(x+11,0,117),38,'accent',32)
            g.rod((x-16,0,117),(x+16,0,117),17,'steel',12)
        g.rod((-94,0,117),(94,0,117),38,'iron',32)
        for x in (-86,86):g.rod((x-4,0,117),(x+4,0,117),57,'yellow',40)
        for x in range(-79,81,6):g.turned((x,0,117),(1,0,0),[(sin(j*pi/3)*3,41+cos(j*pi/3)*3) for j in range(6)],'steel',32,True)
        g.pipe([(-71,42,120),(-71,57,75),(-31,57,34),(25,49,33)],3,'seal')
        case(g,0,45,30,80,36,70)
    elif zone=='treatment' and kind==0:
        g.box(0,-5,68,231,97,76,'iron')
        for x in (-71,0,71):
            g.loft([[(x+u*w,-4+v*d,h) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]] for w,d,h in [(13,19,96),(31,44,158),(31,44,184),(28,41,184),(28,41,158),(11,16,96)]],'accent',True)
            g.box(x,-4,111,25,34,2,'seal')
            g.flange(x,44,67,22)
            g.rod((x,44,67),(x,55,67),11,'yellow')
            for y in (-48,40):g.box(x,y,178,67,5,9,'steel')
    elif zone=='treatment':
        g.box(0,-5,103,264,92,146,'iron')
        for x in (-65,65):
            g.flange(x,45,106,55)
            for i in range(12):
                a=pi*i/6
                g.rod((x+cos(a)*10,45,106+sin(a)*10),(x+cos(a+.44)*42,45,106+sin(a+.44)*42),5.4,'steel')
            g.rod((x,42,106),(x,54,106),14,'accent',24)
            for i in range(-4,5):
                s=(50**2-(10*i)**2)**.5
                g.rod((x-s,56,106+10*i),(x+s,56,106+10*i),.92,'trim',6)
            g.pipe([(x-32,0,176),(x-32,0,233),(x+33,0,233),(x+33,0,176)],16,'steel',24)
    elif zone=='ecology':
        for x in ([-88,0,88] if kind else [-102,-62,-22,18,58,98]):
            vessel(g,x,38 if kind else 17,162)
            g.pipe([(x,-3,199),(x,-3,237),(x,44,237),(x,44,167)],4,'trim')
        for z in (59,166):
            g.rod((-130,43,z),(130,43,z),6,'steel',20)
            for x in (-88,0,88):
                g.rod((x,37 if kind else 4,z),(x,52,z),7,'iron')
                if z==59:valve(g,x,53,z)
                else:g.dial(x,57,z)
        for x in (-131,131):g.box(x,42,132,6,6,203,'iron')
    elif kind:
        case(g,0,37,30,248,141,88)
        for x in range(-110,114,10):g.box(x,46,101,3,26,121,'iron')
        for x in (-76,0,76):
            g.turned((x,-9,171),(0,0,1),[(0,17),(6,18),(11,10)]+[(15+i*6,15 if i%2==0 else 8) for i in range(11)]+[(81,6)],'seal',24)
            g.rod((x,-9,250),(x,-9,261),5,'trim')
        g.rod((-92,-9,259),(92,-9,259),3,'steel')
    else:
        for x in (-88,0,88):
            case(g,x,39,30,86,211,92)
            for i in (-1,1):g.dial(x+i*19,49,210,13)
            for i in (-1,0,1):
                g.box(x+i*18,43,151,14,5,39,'iron')
                g.box(x+i*18,48,160+(i==1)*-15,11,9,11,'red' if i==1 else 'seal')
                g.box(x+i*18,47,181,9,2,4,'signal' if i==0 else 'steel')
            for z in range(74,119,15):g.box(x,44,z,62,4,10,'seal')
    save(g,ZONES[zone][0]+'_Plant'+str(kind),True,.135,2)
def instrument():
    g=Kit()
    case(g,0,19,0,106,118,20)
    g.dial(-21,27,85,18);g.dial(20,27,85,18)
    for x in range(-30,31,15):
        g.rod((x,21,51),(x,26,51),4,'iron',12)
        g.rod((x,24,51),(x,29,51),2.5,'signal' if x==0 else 'red',10)
    for x in (-32,-20,20,32):g.pipe([(x,10,0),(x,10,-20),(x,-2,-20)],2,'seal')
    save(g,'Instruments',False,.11)
def beacon():
    g=Kit()
    g.box(0,0,0,101,24,5,'iron')
    for x in (-42,42):
        g.box(x,0,-6,5,19,12,'steel')
        for y in (-8,8):g.rod((x,y,-10),(x,y,4),1,'trim',6)
    for y in (-4,4):g.rod((-42,y,-7),(42,y,-7),3.15,'cool',16)
    for x in range(-37,38,10):g.pipe([(x,-10,-1),(x,-10,-14),(x,10,-14),(x,10,-1)],.54,'steel',6)
    for y in (-9,9):g.rod((-43,y,-14),(43,y,-14),.66,'steel',8)
    save(g,'CagedLight',False,.08)
def gallery(zone,k):
    L,H,D,W,side,A,B=profile(zone,k)
    # Articulated footprint. Make the side bays at floor level large enough for
    # equipment, neck the checks and upper ramp, preserve a 3 m clear portal.
    run=[0,152,A,B,L-152,L]
    widths=[(238,238),(W,W-86),(310+30*k,314+(k%2)*94),(W-26,W),(238,238)]
    g=Kit();h=Kit();prev=None
    for i,(x,x2) in enumerate(zip(run,run[1:])):
        z=0 if i<3 else D;z2=0 if i<2 else D
        R,F=widths[i][::side]
        g.slab(x,x2,-R,F,z,z2,22,'plate' if i==2 else 'floor')
        g.slab(x,x2,-R-20,F+20,H+20,H+20,20,'ceiling')
        for sign,span in ((-1,R),(1,F)):
            # The physical wall follows the grade, no exposed undercut.
            g.slab(x,x2,min(sign*span,sign*(span+20)),max(sign*span,sign*(span+20)),H,H,H-min(z,z2)+3,'wall')
            if prev:
                old=prev[sign==1]
                if old!=span:
                    u,v=sorted([sign*old,sign*span])
                    g.box(x+(10 if span>old else -10),(u+v)/2,(z+H)/2,20,v-u,H-z,'wall')
            yy=sign*(span-4)
            for top,depth,mat in [(18,18,'iron'),(21,3,'accent'),(104,7,'accent'),(111,1.4,'trim')]:
                h.slab(x+1,x2-1,yy-3.9,yy+3.9,z+top,z2+top,depth,mat)
            if i==2:
                for off in (54,104):
                    h.rod((x,sign*247,z+off),(x2,sign*247,z2+off),2.3,'trim',14)
                for j in range(6):
                    t=j/5;at=x+(x2-x)*t;dz=z+(z2-z)*t
                    g.box(at,sign*247,dz+50,7,7,103,'steel')
                    h.box(at,sign*247,dz+3,19,19,6,'iron')
                h.slab(x,x2,sign*245-8,sign*245+8,z+11,z2+11,11,'yellow')
            if i in (1,3):
                for at in (x+16,x2-16):
                    g.box(at,sign*(span-11),(H+z)*.5,21,22,H-z,'iron')
                    h.box(at,sign*(span-23),(H+z)*.5,28,3,H-z,'accent')
                    for base in (z+18,z+56,H-67):
                        for off in (-9,9):
                            h.rod((at+off,sign*(span-25),base),(at+off,sign*(span-28),base),1.56,'trim',6)
                h.box((x+x2)/2,sign*(span-10),H-30,x2-x,21,56,'iron')
        prev=(R,F)
    for x,z,flip in [(10,0,False),(L-10,D,True)]:
        for sign in (-1,1):
            g.box(x,sign*194,z+(H-z)/2,20,88,H-z,'wall')
            h.box(x,sign*162,z+140,21,21,280,'iron')
        g.box(x,0,(H+z+280)/2,20,300,H-z-280,'wall')
        h.box(x,0,z+292,22,342,22,'accent')
    for at in [122,A-22,B+22,L-122]:
        h.box(at,0,H-12,16,474,24,'steel')
        h.box(at,0,H-24,26,476,4,'iron')
        h.box(at,0,H-50,10,438,4,'steel')
        for s in (-1,1):h.rod((at,s*218,H-50),(at,s*218,H-20),1.4,'trim')
    for y,r in [(-202,11),(-170,14),(-138,7),(153,6),(175,7),(194,5),(209,5)]:
        h.rod((0,y,H-33),(L,y,H-33),r,'accent' if r==14 else 'iron',20)
        for at in (122,A-22,B+22,L-122):
            h.rod((at-5,y,H-33),(at+5,y,H-33),r+1.9,'trim',20)
    # Drain trough and removable heel guards are flush to within 3 mm.
    for edge in (-1,1):
        y=205*edge
        h.slab(A,B,y-12,y+12,.22,D+.22,1.2,'iron')
        for i in range(int((B-A)/9)):
            x=A+4+i*9;z=(x-A)/(B-A)*D
            h.slab(x-2,x+2,y-10,y+10,z+.37-2*D/(B-A),z+.37+2*D/(B-A),.21,'steel')
    for x,z in [(A,0),(B,D)]:
        h.box(x,0,z+.18,12,377,.39,'yellow')
        for y in range(-162,164,33):h.box(x,y,z+.42,11,16,.12,'iron')
    # Raised cast identification plates on both faces of the transverse beam.
    for x,z,rev in [(A-22,0,False),(B+22,D,True)]:
        h.box(x,0,H-50,7,194,1,'iron')
    name=title(zone,k)[3:]
    save(g,name+'_Shell',True,.37,1)
    save(h,name+'_Fit',False,.105,1)
    p=Kit();p.box(0,0,0,222,4,66,'iron')
    for u in (-105,105):
        for v in (-27,27):p.rod((u,1,v),(u,4,v),1.5,'trim',6)
    p.label(0,2.3,6,ZONES[zone][0]+'   /   0'+str(k+1),31,'trim')
    p.label(0,2.3,-19,['ASCENT' if D>0 else 'DESCENT','ASCENT' if D>0 else 'DESCENT','SERVICE','AUXILIARY','AIRLOCK'][k],11,'yellow')
    save(p,name+'_Plate',False,.16)
if __name__=='__main__':
    instrument();beacon()
    for zone in ZONES:
        for kind in range(2):equipment(zone,kind)
        for k in range(5):gallery(zone,k)
