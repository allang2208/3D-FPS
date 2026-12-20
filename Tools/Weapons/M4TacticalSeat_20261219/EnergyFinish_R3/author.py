"""EA R3. Rebuild the static central casings in the R2 review space. Keep device, marks, separate stock and powered pieces."""
import bpy,bmesh,sys,math,json,numpy as np
from math import cos,sin,pi,tau
from mathutils import Vector, Matrix
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import old,open_file,work,dest,new,camera,cams
sc=open_file(old)
root=bpy.data.objects['M4Energy_Body_root']
def col(name):
    a=bpy.data.collections.new(name)
    sc.collection.children.link(a)
    return a
backup=col('00   |   R2 carrier • archived')
for parent in list(root.users_collection):parent.objects.unlink(root)
backup.objects.link(root);backup.hide_render=backup.hide_viewport=True
rail=next(c for c in sc.collection.children if c.name.startswith('01  |  M4 Energy'))
G=col('05   |   Radiator  •  shroud, ribs, induction bands')
R=col('06   |   Receiver  •  upper, lower, core seat')
F=col('07   |   Emitter  •  vanes and field coils')
sets={'Guard':[G,rail],'Receiver':[R],'Emitter':[F]}
palette={'Ag':'satin titanium','Ni':'bright machine line','Ti':'deep titanium','Fe':'graphite phosphate','An':'charcoal anodized','St':'tempered fastener','Cu':'warm copper key','Ox':'oxide groove','Se':'seal','Bk':'socket well','In':'etched alloy'}
mats={k:bpy.data.materials['EA | '+v] for k,v in palette.items() if 'EA | '+v in bpy.data.materials}
for key in palette:
    if key not in mats:
        m=bpy.data.materials.new('EA | '+palette[key])
        m.use_nodes=True;mats[key]=m
def edge(o,r,n=3):
    if r<=0:return o
    b=o.modifiers.new('Precision radius','BEVEL')
    b.width=r*.001;b.segments=n;b.limit_method='ANGLE';b.angle_limit=.40;b.harden_normals=True
    b.use_clamp_overlap=True;b.miter_outer='MITER_ARC'
    w=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');w.keep_sharp=True;w.weight=66
    return o
def part(label,V,T,m,b=0,n=3):
    # shape coordinates in the source asset basis, positive U facing the energy vanes
    me=bpy.data.meshes.new(label);me.from_pydata([(-d*.001,-u*.001,v*.001) for u,v,d in V],[],T);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0)<.399
    bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.new(label,me);c.objects.link(ob)
    me.materials.append(mats[m])
    return edge(ob,b,n)
def poly(u,z,w,h,r):
    l=u-w/2;k=u+w/2;a=z-h/2;t=z+h/2
    return [(l+r,a),(k-r,a),(k,a+r),(k,t-r),(k-r,t),(l+r,t),(l,t-r),(l,a+r)] if r else [(l,a),(k,a),(k,t),(l,t)]
def circle(u,v,r,N=40,rz=None):
    return [(u+r*cos(i*tau/N),v+(rz or r)*sin(i*tau/N)) for i in range(N)]
def roundrect(u,z,w,h,r,n=5):
    return [(u+(w/2-r)*a+r*cos((j+i/n)*pi/2),z+(h/2-r)*b+r*sin((j+i/n)*pi/2)) for j,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]
def move(P,x,z):return [(a+x,b+z) for a,b in P]
def scale(P,x,z,s,t=None):return [(x+(a-x)*s,z+(b-z)*(t if t else s)) for a,b in P]
def sweep(name,rows,m,b=0,ax=0,loop=False,n=3):
    count=len(rows[0][1]);v=[];f=[]
    for i,(val,P) in enumerate(rows):
        v.extend(((u,z,val) if ax==0 else (val,z,u) if ax==1 else (u,val,z)) for u,z in P)
        if loop or i:
            a=count*i
            f.extend([((a+j-count)%(count*len(rows)),(a+(j+1)%count-count)%(count*len(rows)),a+(j+1)%count,a+j) for j in range(count)])
    if not loop:f.extend([list(range(count-1,-1,-1)),list(range(len(v)-count,len(v)))])
    return part(name,v,f,m,b,n)
def skin(name,P,a,b,m,r=.12,s=1,ax=0,n=3):
    return sweep(name,[(s*a,P),(s*b,P)],m,r,ax,False,n)
def shell(name,start,end,P,m,r=.35,n=3):return skin(name,P,start,end,m,r,1,1,n)
def panel(P,a,b,m,r=.15,s=1,name='Satin panel'):return skin(name,P,a,b,m,r,s)
def frame(name,P,Q,a,b,m,r=.07,s=1,ax=0):
    return sweep(name,[(s*a,P),(s*b,P),(s*b,Q),(s*a,Q)],m,r,ax,True)
def slot(o,P,a,b):
    cutter=skin('Window tool',P,a,b,'Bk',0)
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('Vent • cut','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
def ring(u,v,outer,inner,a,b,m,s,r=.068,name='Turned bezel',N=56):
    return frame(name,circle(u,v,outer,N),circle(u,v,inner,N),a,b,m,r,s)
def disc(u,v,r,a,b,m,s,t=.08,N=48,label='Cap'):
    return panel(circle(u,v,r,N),a,b,m,t,s,label)
def screw(u,v,d,r,s,idx=0,warm=False):
    disc(u,v,r*1.06,d-.36*r,d+.014*r,'Bk',s,.046,32,'Seat • shadow')
    ring(u,v,r,.84*r,d-.14*r,d+.07*r,'Cu' if warm else 'Ni',s,.025,'Crown • micro chamfer',32)
    rows=[]
    for k,h,A in [(.779,-.18,0),(.779,-.032,0),(.68,.048,0),(.435,.048,.053),(.37,-.019,.05),(.37,-.145,.05)]:
        P=[(u+r*(k+A*cos(6*t+idx))*cos(t),v+r*(k+A*cos(6*t+idx))*sin(t)) for t in np.linspace(0,tau,36,endpoint=False)]
        rows.append((s*(d+h*r),P))
    head=sweep('Recessed driver',rows,'St',.012,n=2)
    head.data.materials.append(mats['Bk'])
    for f in head.data.polygons:
        if f.index>=144:f.material_index=1
def tube(name,U,m,r=.1,zc=72,dc=0,k=1,N=72,loop=False):
    return sweep(name,[(u,circle(dc,zc,rad,N,rad*k)) for u,rad in U],m,r,1,loop)
def line(u,v,l,h,d,m,s,incline=0,name='Index'):
    P=[(a+b*incline+u,b+v) for a,b in poly(0,0,l,h,0)]
    panel(P,d-(.58 if v==93.87 else .075),d+.036,m,min(.034,h/4),s,name)
def rack(name,start,end,h,s,count):
    # Repeated distinct faces on the same straight spine.
    pitch=(end-start)/count
    def bar(P,a,b,m,r):return shell(name,a,b,[(x,h+s*y) for x,y in P],m,r)
    bar([(-9.5,-11.3),(-9.5,-8.6),(-7.3,-6.36),(-7.3,-4.67),(7.3,-4.67),(7.3,-6.36),(9.5,-8.6),(9.5,-11.3)],start,end,'Fe',.30)
    bar([(-9.24,-5.85),(-10.18,-4.98),(-10.18,-4.31),(10.18,-4.31),(10.18,-4.98),(9.24,-5.85)],start+.07,end-.07,'An',.128)
    for i in range(count):
        u=start+pitch*(i+.5)
        bar([(-10.18,-4.51),(-10.18,-2.39),(-7.79,0),(7.79,0),(10.18,-2.39),(10.18,-4.51)],u-pitch*.284,u+pitch*.284,'An',.217)
        if i%4==2 and s>0:
            for sign in (1,-1):line(u,h-3.45,1.7,.34,10.18,'Ti',sign)
def collar(a,b,rad,ratio):
    tube('Conductor • elastomer seat',[(a-.45,rad-.91),(b+.35,rad-.91)],'Se',.22,72,0,ratio)
    tube('Brushed copper • flux band',[(a,rad-.91),(a+.96,rad),(b-.96,rad),(b,rad-.91)],'Cu',.17,72,0,ratio,96)
    for p in (a+1.65,b-1.65):
        tube('Turned dark fillet',[(p-.185,rad-.08),(p-.185,rad+.032),(p+.185,rad+.032),(p+.185,rad-.08)],'Ox',.025,72,0,ratio,80,True)
    for p in (a+.12,b-.82):
        tube('Insulation collar',[(p,rad-.79),(p,rad-.11),(p+.67,rad-.11),(p+.67,rad-.79)],'Ti',.063,72,0,ratio,80,True)

# Guard • the right rail is the approved R2 group, in its original transform.
c=G
rack('Radiator  /  crown',202,336,112.8,1,15)
rack('Radiator  /  base',207,336,39.,-1,13)
collar(184.1,201.65,18.51,1.60)
collar(337.62,353.7,20.03,1.45)
P=[(-9,44.5),(9,44.5),(15,46.3),(18.8,50.68),(20.75,53.05),(20.75,88.7),(19.3,94.2),(15.38,100.1),(10.16,104.3),(-10.16,104.3),(-15.38,100.1),(-19.3,94.2),(-20.75,88.7),(-20.75,53.05),(-18.8,50.68),(-15,46.3)]
armor=shell('Titanium • vented monocoque',202.32,336.82,P,'Ag',0)
window=[(214,66.1),(219,61.1),(248.08,61.1),(253.2,66.22),(296,66.22),(304,58.22),(318.4,58.22),(324.18,64),(324.18,79.5),(319.58,84.1),(310,84.1),(301,93.1),(282,93.1),(273,84.1),(218.7,84.1),(214,79.4)]
slot(armor,window,-28,28)
for j in range(3):
    u=222.5+j*12.9
    def louvre(w,h,r):
        return [(u+.58+a+b*.656,56.88+b) for a,b in poly(0,0,w,h,r)]
    slot(armor,louvre(9.35,5.18,.874),-26,26)
    for s in (1,-1):
        # Continuous recessed return on all sides, with a narrow flat blackened throat.
        sweep('Air inlet • chamfer liner',[(19.56*s,louvre(9.49,5.33,.87)),(20.69*s,louvre(9.49,5.33,.87)),(20.79*s,louvre(8.98,4.82,.78)),(20.28*s,louvre(8.44,4.28,.67)),(19.56*s,louvre(8.44,4.28,.67))],'Ti',.037,0,True,2)
edge(armor,.586,4)
armor.modifiers[0].use_clamp_overlap=False
armor.modifiers[0].angle_limit=.32
armor.modifiers[0].width=.000326
armor.modifiers[0].miter_outer='MITER_SHARP'
for u in [202,337.16]:
    shell('Shadow break',u-.47,u+.47,scale(P,0,74,.978,.976),'Ti',.23)
tube('Exchange jacket',[(199.,15.75),(340.55,15.75)],'Fe',.37,71.9,0,1.485)
for s in (1,-1):
    panel(poly(270,73,119,46,5),9.5,15.05,'Bk',.52,s,'Sink • shadow plane')
    panel(poly(268,71.6,115,11.,3),14.4,16.34,'Ti',.39,s,'Packed fin cartridge')
    for i in range(26):
        u=217+4.07*i
        panel([(u,67.2),(u+1.91,67.2),(u+5.04,75.6),(u+3.13,75.6)],16,16.96,'An',.156,s,'Graphite fin')
    for v in (67.48,75.64):
        panel(poly(267,v,112,1.16,.4),16.08,17.11,'St',.152,s,'Cooling ribs')
    panel(poly(268,80.1,114,4.8,1),14.83,16.91,'An',.47,s,'Conductor tray')
    line(268,80.19,107.5,1.12,16.895,'Cu',s)
    line(268,80.3,107.21,.17,16.946,'Ni',s)
    for u in (230,252,278,303):
        panel(poly(u,80.04,3.75,7.8,.8),15.74,18.1,'Ti',.235,s,'Insulated bridge')
        line(u,80.4,1.5,.64,18.14,'Cu',s)
    for i in range(7):
        u=278+i*4.0
        panel([(u,84.0),(u+1.63,84.),(u+4,94.),(u+2.37,94.)],14.16,16.85,'Ti',.16,s,'Vent louvre')
    for i in range(3):
        u=222.5+i*12.9
        panel(poly(u,57,14,9,1),14.73,16.64,'Ti',.59,s,'Subduct')
        for k in (0,1,2):line(u-2.42+2.57*k,56.7,1.13,6.2,16.675,'Fe',s,.66)
    for u in (208.35,330.72):
        for v in (61.9,85.8):
            if s==1 and u>300 and v<70:continue
            screw(u,v,20.836,2.60,s,u+v,True)
        if s==1 and u>300:continue
        line(u,74,1.28,6.52,20.77,'Ti',s)
        for z in (71.3,72.7,74.1):line(u,z,.96,.47,20.817,'Cu',s)
    # Slim milled lining under the top spine. The recess follows the upper window.
    for u,w in ((241,61),(316.7,23.3)):
        path=poly(u,87.5,w,1.21,.59)
        panel(path,20.46,20.816,'Ti',.082,s,'Inset rule')
        line(u-w/2+4.8,87.46,7.37,.665,20.837,'Cu',s,.61)
    if s==-1:
        panel(poly(286,71.78,65,9.4,2.31),16.62,18.33,'Ti',.46,s,'Return • cooling bank')
        for i in range(3):line(303+i*3.51,71.67,1.69,4.77,18.38,'Cu',s,-.53)
    for i in range(3):
        line(262.3+i*3.42,57.48,1.61,3.06,20.78,'Ti',s,.65)
print('Guard shaped',flush=True)

# Receiver • continuous straight upper deck and one-piece visor at the old deformed shoulder.
c=R
rack('Receiver  /  crown',-16.35,182.7,112.3,1,22)
upper=[(-11.,51.2),(11.,51.2),(13.85,55.8),(13.85,84.8),(12.22,89.8),(10.,93.85),(10.,102.84),(-10.,102.84),(-10.,93.85),(-12.22,89.8),(-13.85,84.8),(-13.85,55.8)]
shell('Upper • extruded titanium',-21.8,182.65,upper,'Ag',1.38,5)
tube('Receiver • coupling',[(175.5,12.4),(186.7,12.4)],'Ti',.26,72.,0,1.88)
tube('Extension boss', [(-47.6,11.89),(-36,11.89),(-34,12.83),(-30.,12.83),(-26,15.76),(-20.5,15.76),(-15.5,12.22)],'Ti',.285,72)
tube('End ring', [(-42.,12.34),(-41.4,13.35),(-36.,13.35),(-35.6,12.1)],'Fe',.164,72)
for u in (-39.82,-38.15):tube('Ring / index',[(u,13.416),(u+.49,13.416)],'St',.054,72)
# Forged rear return and stepped shoulder
panel([(-34.1,46),(-34.1,83),(-29.5,89),(-15,89),(-14.1,43.6),(-24.,42.3)],-11.25,11.25,'Ag',1.66,name='Buttress')
shell('Latch • back stop',-24.3,1.63,poly(0,95.5,34.77,14.73,3.14),'Fe',.856)
for s in (1,-1):
    panel(poly(-11.7,95.86,22.7,13.3,3.7),16.11,18.58,'An',.535,s,'Rear shoe')
    screw(-13.71,95.54,18.65,4.61,s,.39)
    for j in range(3):line(-7.97+j*1.73,95.54,.82,5.41,18.581,'Ti',s,.25)
    panel([(2,93.15),(43.,93.15),(48.4,98.55),(94,98.55),(94,99.16),(47.76,99.16),(42.51,93.91),(2,93.91)],9.86,10.43,'Ti',.053,s,'Shoulder engraving')
    panel(poly(17.7,69.54,69.62,26.36,7.),12.8,15.23,'Ag',1.07,s,'Rear sweep')
    P=poly(17.25,70.54,60.84,17.24,4.6)
    panel(P,14.8,15.59,'Ti',.185,s,'Shadow inlay')
    panel(scale(P,17.25,70.54,.971,.889),15.42,15.86,'Fe',.169,s,'Blacked recess')
    for i in range(11):
        u=-5.9+i*4.19
        panel([(u-1,64.83),(u+1.15,64.83),(u+8.1,76.25),(u+5.95,76.25)],15.73,16.45,'An',.18,s,'Rear fins')
    line(12.,81.,34.5,.49,15.23,'Cu',s,.64)
    screw(48.63,85.39,13.92,2.12,s)
    # A defined shadow gap continues around the diagonal guard.
    wedge=[(53.41,70.67),(57.25,67.2),(67.8,70.14),(74.6,87.28),(70.16,91.45),(56.72,91.45),(53.41,85.94)]
    panel(wedge,10.14,15.08,'Ti',.52,s,'Shoulder • gasket')
    W=scale(wedge,62.3,80.,.964,.949)
    sweep('Shoulder • deflector',[(s*14.62,W),(s*17.74,W),(s*22.88,[(u-(u-53.)*.34,v+(.022*(80.-v))) for u,v in W])],'Ag',.96)
    for i in range(3):
        line(56.67+2.65*i,77+i*.44,1.18,6.46,22.888,'Ti',s,.28)
    panel(poly(122.38,72.85,99.55,27.56,6.15),13.18,15.95,'Ti',.62,s,'Drive • border')
    panel(poly(122.38,72.85,96.83,24.9,5.32),15.4,16.47,'Fe',.485,s,'Drive • well')
    panel(poly(105.5,72.29,55.46,16.96,3.66),16.2,16.9,'St',.474,s,'Drive • slider')
    for i in range(6):line(82.6+i*2.89,72.62,1.49,7.7,16.933,'Fe',s,-.27)
    line(91.48,78.3,19.83,.65,16.965,'Cu',s,-.35)
    for v in (58.2,55.52):panel(poly(121.63,v,95,1.65,.77),13.52,17.6,'Ni' if v>57 else 'Ti',.37,s,'Port sill')
    panel(poly(168.49,73,16.,33.75,2),13.,16.8,'Ag',.86,s,'Band wrap')
    for v in (64.08,80.92):screw(169.32,v,16.869,2.28,s,v)
    # Carrier for the original animated cyan disc. Aperture, index ring and clamps are opaque meshes.
    x,z=132.4,72.67
    disc(x,z,28.8,9.,16.61,'Ti',s,.55,96,'Reactor surround')
    disc(x,z,27.63,16.,17.41,'Fe',s,.287,96,'Reactor occluder')
    ring(x,z,28.43,26.52,16.04,19.12,'Ni',s,.191,'Outer bearing',96)
    ring(x,z,26.26,25.66,17.,19.03,'Cu',s,.063,'Copper trace',96)
    ring(x,z,19.48,15.5,16.2,19.4,'An',s,.205,'Rotor • seat',88)
    ring(x,z,16.65,16.03,19.02,19.55,'Cu',s,.049,'Rotor • kerf',88)
    ring(x,z,13.85,12.51,17.1,20.74,'Ni',s,.115,'Core • rim',84)
    for j in range(36):
        t=j*tau/36
        P=[(x+(18.3+b)*cos(t)-a*sin(t),z+(18.3+b)*sin(t)+a*cos(t)) for a,b in poly(0,0,.55 if j%3==0 else .28,1.39 if j%3==0 else .78,0)]
        panel(P,19.34,19.46,'Cu' if j%3==0 else 'Ni',.022,s,'Dial graduation')
    for j in range(4):
        t=j*pi/2+pi/4
        P=[(x+(27.2+b)*cos(t)-a*sin(t),z+(27.2+b)*sin(t)+a*cos(t)) for a,b in poly(0,0,9.26,7.56,1.8)]
        panel(P,15.04,20.22,'Ti',.375,s,'Rotor • retaining shoe')
        screw(x+27.2*cos(t),z+27.2*sin(t),20.288,2.33,s,t,True)
    for i in range(2):line(82.75+4.24*i,93.87,1.88,3.26,10.39,'Cu',s,.51)
# Lower housing, well and trigger silhouette
P=[(-32.9,43.05),(-32.9,52.66),(177.95,52.66),(177.95,41.01),(167.2,32.82),(167.2,1.4),(93.2,-11.07),(83.6,9.6),(73,14.83),(6.3,17.16),(-4.87,22.64),(-11.52,36.73),(-19.23,42.39)]
panel(P,-10.73,10.73,'Ag',1.16,name='Lower • forged frame')
P=[(90,14.2),(90,48.22),(102,51.76),(174.4,51.76),(174.4,39.56),(166.1,31.16),(166.1,1.2),(169.2,-4.4),(169.2,-7.0),(92.51,-19.05),(89.,-15.21)]
panel(P,-16.62,16.62,'Ag',1.24,name='Magazine well')
panel([(87.6,-18.77),(87.6,-13.36),(168.4,-.68),(171.85,-3.26),(171.85,-7.14),(91.,-20.49)],-18.7,18.7,'Ti',.86,name='Well • foot')
panel([(88.3,-17.11),(88.3,-13.75),(168.38,-1.19),(171.43,-3.21),(171.43,-4.45)],-18.88,18.88,'Ni',.425,name='Well • bright lip')
panel([(-12.55,37.22),(-4.42,17.25),(4.28,13.89),(21.36,13.89),(24.32,18.57),(-2.58,26.4)],-10.22,10.22,'An',.829,name='Grip • seal')
for s in (1,-1):
    panel(poly(123.35,45.49,93.3,17.87,2.79),9.82,17.88,'Ti',.47,s,'Port • delineation')
    panel(poly(123.,45.49,91.45,15.91,2.48),17.61,18.34,'Ag',.374,s,'Port • lid')
    for u in (90.,164.):screw(u,45.71,18.49,2.48,s,u)
    panel(poly(88.1,28.5,12.1,21.22,2.5),9.75,15.48,'Ti',.71,s,'Release • shroud')
    panel(poly(88.1,28.56,9.17,18.12,2.),15.06,15.92,'Bk',.558,s,'Release • well')
    panel(poly(88.16,28.71,6.97,15.08,1.36),15.54,17.44,'An',.493,s,'Release • key')
    for i in range(5):line(88.07,24.6+i*2.07,4.75,.64,17.476,'Ti',s)
    panel([(101,27.28),(107,33.2),(154.8,33.2),(161.79,27.52),(161.79,6.84),(101,-2.75)],16,17.34,'Ti',.472,s,'EA cell • recessed edging')
    panel([(102.2,26.67),(107.62,32.09),(154.44,32.09),(161.09,26.87),(161.09,7.76),(102.2,-1.46)],17.09,17.81,'Ag',.275,s,'EA cell • cover')
    for x,z in ((153.07,20.03),(141.79,14.43)):
        P=[(x+.743*a+.67*b,z-.67*a+.743*b) for a,b in poly(0,0,18.36 if x>150 else 14.9,5.41,1.31)]
        panel(P,17.68,18.69,'Ti',.158,s,'Status • inset')
    for u in [107.36,111.3,115.24]:line(u,7.12,1.69,3.82,17.86,'Ti',s,.55)
    for u,v,r in [(45.93,23.36,2.9),(69,33.,2.44),(-2.55,46,2.99)]:screw(u,v,10.98,r,s,v)
    line(38.91,49.75,71,.676,10.76,'Ti',s,.46)
    disc(21.21,34.15,6.45,10.,12.57,'Ti',s,.34)
    ring(21.21,34.15,5.73,5.21,12.24,12.73,'Cu',s)
    panel([(-1.,31.6),(-1.,36.86),(20.53,38.26),(23.57,37.),(24.55,33.3),(21.,30.19)],12.,15.72,'An',.655,s,'Selector')
    for i in range(5):line(2.31+2.28*i,34.24,.98,4.04,15.762,'Ti',s,.16)
    screw(20.85,34.26,15.88,2.55,s)
    for k in range(3):
        a=k*pi/2
        disc(21.21+9.35*cos(a),34.15+9.35*sin(a),.86,10.64,10.94,'Cu' if k==2 else 'Ti',s,.06,16)
# Curved guard bridge in silhouette, also preserves the old cutout around the grip.
P=roundrect(53.88,.03,76.5,41.92,16.53,10)
Q=roundrect(53.88,.68,65.7,32.29,14.09,10)
frame('Bow • curved perimeter',P,Q,-5.53,5.53,'Ag',.883)
P=[(42,19),(53,19),(50,13),(46,7.36),(44.6,3.41),(44.35,.15),(46.2,-4.99),(49.0,-8.86),(53.08,-12.28),(52.46,-13.42),(46.86,-11.87),(41.85,-7.35),(38.67,-.15),(38.71,4.42)]
panel(P,-3.77,3.77,'An',.86,name='Bow • dark key')
print('Receiver shaped',flush=True)

# Front projector • three open annuli and paired swept vanes. The existing powered shaft is unchanged.
c=F
tube('Spool',[(353,14.5),(366,14.5),(367,9.38),(367,5.34),(353,5.34)],'An',.42,72,0,1.,72,True)
for idx,u in enumerate((369.42,397.75,424.31)):
    tube('Field concentrator',[(u-6.5,22),(u-4.5,24.8),(u+4.5,24.8),(u+6.5,22),(u+6.5,16.),(u+4.1,14.91),(u-4.1,14.91),(u-6.5,16.)],'Ti',.35,71.8,0,1,88,True)
    tube('Winding',[(u-2.43,24.38),(u-2.43,24.99),(u+2.43,24.99),(u+2.43,24.38)],'Cu',.104,71.8,0,1,88,True)
    for h in (-1,1):
        a=u+4.56*h
        tube('Return lip',[(a-.524,24.32),(a-.524,24.91),(a+.524,24.91),(a+.524,24.32)],'Ni',.097,71.8,0,1,88,True)
        tube('Field / inner',[(a-.62,15.46),(a-.62,14.63),(a+.62,14.63),(a+.62,15.46)],'Cu',.10,71.8,0,1,72,True)
    for s in (-1,1):
        panel(roundrect(u,71.8,12.35,41.52,5.89),16.2,25.86,'Ag',.512,s,'Flux • bridge')
        panel(poly(u,71.8,8.56,22.81,1.62),25.74,26.1,'Ti',.133,s,'Key • relief')
        for k in (1,-1):
            screw(u,71.8+k*15.24,25.951,2.83,s,k*.2)
            line(u+k*2.13,71.8,.47,16.22,26.13,'St',s)
        line(u,71.8,1.03,13.69,26.15,'Cu',s)
# Axial spine and heat spreader
for h in (1,-1):
    def flip(P):return [(u,z if h==1 else 142.08-z) for u,z in P]
    shell('Carrier  /  web',354.88,438,flip(poly(0,98.04,16.2,9.,2.15)),'Ti',.682)
    panel(flip([(407.,96.5),(440.77,98.66),(497.7,91.87),(497.7,79.28),(494.7,76.64),(443.5,76.64),(437.3,79.43),(427,92.52),(407.,92.52)]),-19.58,19.58,'Fe',.787,name='Ceramic nozzle • body')
    panel(flip([(357,101.03),(405.6,101.03),(447.,94.5),(508.,94.5),(508.,99.0),(496.,103.8),(449.,103.8),(401.,114.),(357,114.)]),-15.,15.,'Ti',.834,name='Shoulder • central brace')
    for s in (1,-1):
        P=flip([(350.6,117.65),(402.1,117.65),(413.8,116.75),(459.7,107.49),(523.4,101.79),(535.19,99.1),(515.38,84.68),(468.1,84.68),(455.2,95.35),(405.48,95.35),(396.48,102.81),(381.9,102.81),(375.94,98.19),(361.67,98.19)])
        sweep('Titanium • swept vane',[(s*10.68,P),(s*22.57,P),(s*25.68,scale(P,436.,(103 if h>0 else 39.),.961,.793))],'Ag',.851,n=4)
        panel(flip([(369.,111.96),(408.2,111.96),(457.5,102.38),(517.5,97.51),(512.9,95.3),(456.8,100.36),(408.,110.01),(371.,110.01)]),25.41,25.808,'Ti',.115,s,'Vane • relief')
        panel(flip([(374.2,111.5),(407.4,111.5),(449.23,103.47),(445.5,103.47),(407.8,110.6),(375.,110.6)]),25.78,25.889,'Cu',.038,s,'Vane • copper ribbon')
        for j in range(3):line(473.91+j*3.41,91.58 if h>0 else 50.5,1.39,3.1,25.7,'Ti',s,-.65*h)
        for u,v,r in [(501.,91.72,2.42),(410.76,103.98,2.11)]:
            screw(u,v if h>0 else 142.08-v,25.75,r,s,idx+h)
        for j in range(5):
            panel(flip([(430+j*4.56,92.12),(432.5+j*4.56,92.12),(443.1+j*4.56,79.61),(440.6+j*4.56,79.61)]),19.4,19.98,'An',.169,s,'Inner rake')
        line(476.,80.54 if h>0 else 61.54,34.2,1.02,19.62,'Ti',s,-.66*h)
    rack('Vane  /  spine',435.,497.35,113.21 if h>0 else 23.0,h,7)
print('Field assembly shaped',flush=True)
# Center the separately editable new parts while leaving parentless reference objects intact.
for grp in (R,G,F):
    for ob in grp.objects:
        center=sum((Vector(v) for v in ob.bound_box),Vector())*.125
        ob.data.transform(Matrix.Translation(-center));ob.location=center
# Existing grip, stock and magazine keep their source UVs and mapped finishes.
sc['purpose']='Energy Accelerator  /  R3 • hard surface & 4K studio master'
sc['source_path']='../EnergyRail_R2/M4_Energy_RH_Rail.blend'
sc['clipping']='The R2 accessory layer is retained. Reference assembly only.'
sc['result']='Source artwork, not a UE replacement'
for name in ['M_Preview_PBR | UE satin titanium']:
    mat=bpy.data.materials.get(name)
    if mat:
        nt=mat.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.49
        node=nt.nodes.new('ShaderNodeMath');node.operation='MAXIMUM';node.location=(504,-121)
        node.inputs[1].default_value=.394
        nt.links.new(p.inputs['Roughness'].links[0].from_socket,node.inputs[0])
        nt.links.new(node.outputs[0],p.inputs['Roughness'])
camera(sc,*cams['Hero'])
sc.render.filepath='//EA_R3.png'
sc['mapset']=json.dumps({key:[a.name for a in groups] for key,groups in sets.items()})
sc['palette']=json.dumps([mats[k].name for k in palette])
sc['matkey']=json.dumps(list(palette))
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'EA_R3_Construction.blend'),relative_remap=True,compress=True)
print('Construction saved',flush=True)
