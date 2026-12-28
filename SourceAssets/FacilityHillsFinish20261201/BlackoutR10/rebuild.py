import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
redirect()
from meshkit import *
from design10 import *
(SRC/'Meshes').mkdir(exist_ok=True)
(SRC/'Kit').mkdir(exist_ok=True)
import meshkit
base_polish=meshkit.polish
lib={}
def deck_polish(bm,edge_width,segments,renew_uv):
    """Keep the walking surface watertight. Put hard-surface fillets on the steelwork only."""
    g,run,widths,side,D=deck
    floor=g.materials.index('floor');plate=g.materials.index('plate')
    discard=[f for f in bm.faces if f.material_index in (floor,plate)]
    bmesh.ops.delete(bm,geom=list({v for f in discard for v in f.verts}),context='VERTS')
    n=base_polish(bm,edge_width,segments,renew_uv)
    layer=bm.loops.layers.uv.verify()
    widths=[pair[::side] for pair in widths]
    ys=sorted(set([-a for a,b in widths]+[b for a,b in widths]))
    nodes={};edges={}
    def vert(x,y,z):
        key=(x,y,z)
        if key not in nodes:nodes[key]=bm.verts.new((x/100,-y/100,z/100))
        return nodes[key]
    def face(poly,material):
        f=bm.faces.new(poly)
        f.material_index=material;f.smooth=False;f.normal_update()
        for loop in f.loops:
            p=loop.vert.co
            loop[layer].uv=(p.x/.95,-p.y/.95) if abs(f.normal.z)>.5 else ((p.x+p.y)/.95,p.z/.95)
    for i,(x,X) in enumerate(zip(run,run[1:])):
        z=0 if i<3 else D; Z=0 if i<2 else D
        a,b=widths[i]
        for y,Y in zip(ys,ys[1:]):
            if y< -a or Y>b:continue
            top=[(x,y,z),(x,Y,z),(X,Y,Z),(X,y,Z)]
            face([vert(*p) for p in top],plate if i==2 else floor)
            face([vert(u,v,w-22) for u,v,w in top[::-1]],floor)
            for start,end in zip(top,top[1:]+top[:1]):
                if (end,start) in edges:del edges[(end,start)]
                else:edges[(start,end)]=1
    for start,end in edges:
        x,y,z=start;u,v,w=end
        face([vert(*end),vert(*start),vert(x,y,z-22),vert(u,v,w-22)],floor)
    bm.normal_update()
    return n
def save(g,suffix,solid=False,r=.16,n=2):
    if suffix.endswith('_Plate'):return
    meshkit.polish=deck_polish if suffix.endswith('_Shell') else base_polish
    key='SM_B9_'+suffix
    lib[key]=dict(slots=g.save(key,r,n),solid=solid)
    write(BATCH/'kit.json',lib)
def beacon():
    g=Kit()
    g.box(0,0,0,101,24,5,'iron')
    for x in (-42,42):
        g.box(x,0,-6,5,19,12,'steel')
        for y in (-8,8):g.rod((x,y,-10),(x,y,2.45),1,'trim',6)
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
            g.slab(x,x2,min(sign*span,sign*(span+20)),max(sign*span,sign*(span+20)),H,H,H-min(z,z2)+22,'wall')
            if prev:
                old=prev[sign==1]
                if old!=span:
                    u,v=sorted([sign*old,sign*span])
                    # Close the step from the INSIDE of the wider slab, including its corner return.
                    # Butt against the longitudinal wall instead of overlapping the post.
                    g.box(x+(8 if span>old else -8),(u+v)/2,(z+H)/2,16,v-u,H-z,'wall')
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
                for at in (x+28,x2-28):
                    g.box(at,sign*(span-11),(H+z)*.5,21,22,H-z,'iron')
                    h.box(at,sign*(span-23),(H+z)*.5,28,3,H-z,'accent')
                    for base in (z+18,z+56,H-67):
                        for off in (-9,9):
                            h.rod((at+off,sign*(span-25),base),(at+off,sign*(span-28),base),1.56,'trim',6)
                h.box((x+x2)/2,sign*(span-11),H-30,x2-x-77,21,56,'iron')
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
        h.box(at,0,H-63,10,438,4,'steel')
        for s in (-1,1):h.rod((at,s*218,H-61),(at,s*218,H-26),1.4,'trim')
    for y,r in [(-202,11),(-170,14),(-138,7),(153,6),(175,7),(194,5),(209,5)]:
        h.rod((20,y,H-43),(L-20,y,H-43),r,'accent' if r==14 else 'iron',20)
        for at in (122,A-22,B+22,L-122):
            h.rod((at-5,y,H-43),(at+5,y,H-43),r+1.9,'trim',20)
            h.box(at,y,H-61+(16.4-r)/2,8,5,16.4-r,'steel')
    # Drain trough and removable heel guards are flush to within 3 mm.
    for edge in (-1,1):
        y=205*edge
        h.slab(A,B,y-12,y+12,.22,D+.22,1.2,'iron')
        for i in range(int((B-A)/9)):
            x=A+4+i*9;z=(x-A)/(B-A)*D
            h.slab(x-2,x+2,y-10,y+10,z+.37-2*D/(B-A),z+.37+2*D/(B-A),.21,'steel')
    for x,z in [(A-7,0),(B+7,D)]:
        h.box(x,0,z+.18,12,377,.39,'yellow')
        for y in range(-162,164,33):h.box(x,y,z+.42,11,16,.12,'iron')

    name=title(zone,k)[3:]
    global deck
    deck=(g,run,widths,side,D)
    save(g,name+'_Shell',True,.37,1)
    save(h,name+'_Fit',False,.105,1)
    p=Kit();p.box(0,0,0,222,4,66,'iron')
    for u in (-105,105):
        for v in (-27,27):p.rod((u,1,v),(u,4,v),1.5,'trim',6)
    p.label(0,2.3,6,ZONES[zone][0]+'   /   0'+str(k+1),31,'trim')
    p.label(0,2.3,-19,['ASCENT' if D>0 else 'DESCENT','ASCENT' if D>0 else 'DESCENT','SERVICE','AUXILIARY','AIRLOCK'][k],11,'yellow')
    save(p,name+'_Plate',False,.16)
beacon()
for zone in ZONES:
    for k in range(5):gallery(zone,k)
