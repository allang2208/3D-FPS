"""Training equipment. Fit to actual measured R22 pivots and preserve the seat, UI and cable actors."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jeweller import *
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
def numbers(center,number,height,mat):
    # Molded 7-segment weight legends facing the exerciser along +Y.
    x,y,z=center
    for i,digit in enumerate(number):
        segments={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg'}
        t=x+((i+.5)-len(number)*.5)*height*.68
        for letter,(dx,dz,sw,sh) in zip('abcdefg',[(0,.45,.48,.1),(-.24,.23,.096,.4),(-.24,-.23,.096,.4),(0,-.45,.48,.1),(.24,-.23,.096,.4),(.24,.23,.096,.4),(0,0,.48,.1)]):
            if letter in segments[digit]:box((t-dx*height,y,z+dz*height),(sw*height,.071,sh*height),mat,0)
def rail(p,q,w,d,m,bevel=.32):beam(p,q,w,d,m,bevel)
def sidebolt(x,y,z,s=1,r=.78):hexhead((x,y,z),(s,0,0),r)
def bolt(x,y,z,r=.69):hexhead((x,y,z),Y,r)
def sleeve(p,v,r,h,m='Knurl'):
    spindle(p,v,[(0,r*.76),(.42,r),(.73,r),(.91,r*.91),(1.2,r),(h-1.2,r),(h-.91,r*.91),(h-.73,r),(h-.42,r),(h,r*.81)],m,20)
def rack():
    start('Weights')
    for s in [-1,1]:
        x=s*47.
        stone(x,0,0,11,43,4.9,2.,'Rubber',4,.74)
        for yy in [-16,16]:
            rail((x,yy,4),(x,yy*.52,66),4.72,4.52,'Graphite',.61)
            hexhead((x,yy*1.13,4.91),Z,.81)
        rail((x,-13.7,46),(x,13.7,46),4.12,5.5,'Titanium',.34)
        for z in [30.,64.]:
            for y in [-9.,9.]:sidebolt(x+s*2.52,y,z,s,.81)
    for k,z in enumerate([32.,66.]):
        stone(0,0,z-1.32,103.8,32,2.64,1.15,'Graphite',4,.32)
        for s in [-1,1]:
            rail((-51.2,15.6*s,z-2.12),(51.2,15.6*s,z-2.12),1.36,3.4,'Graphite')
            rail((-49.2,16.34*s,z-1.19),(49.2,16.34*s,z-1.19),.3,.42,'Bronze',.08)
        for j in range(3):
            x=33.*(j-1);R=6.34+j*.41+k*.54
            center=z+1.9+R
            spindle((x,0,center),Y,[(-15.,1.26),(-8.23,1.32),(-7.,1.41),(-6.6,1.12),(6.6,1.12),(7.,1.41),(8.23,1.32),(15.,1.26)],'Chrome',18)
            sleeve((x,-6.52,center),Y,1.43,13.04)
            for s in [-1,1]:
                # Curved saddles and urethane feet, not free-floating weights.
                stone(x,s*11.4,z+1.29,17,8.43,.72,1.21,'Sole',3,.22)
                for side in [-1,1]:
                    rail((x+side*5.31,s*11.4,z+1.91),(x+side*7.44,s*11.4,z+5.3),7.92,1.4,'Rubber',.32)
                # Ten flats with a continuous rounded rim and inset metal load face.
                v=(0,s,0)
                def facets(i,t):
                    q=abs((t+pi*.1)%(pi*.2)-pi*.1)
                    return .977/math.cos(min(q,.273))
                spindle((x,0,center),v,[(7.52,R*.63),(7.87,R*.866),(8.68,R*.969),(9.21,R),(14.48,R),(15.03,R*.97),(15.69,R*.865),(15.84,R*.75)],'Rubber',40,facets)
                spindle((x,0,center),v,[(15.72,R*.713),(15.99,R*.71),(16.12,R*.65)],'Black',28)
                loop((x,s*16.13,center),Y,R*.627,.161,'Bronze' if k else 'Titanium',30,6)
                for d in [-1,1]:hexhead((x+s*d*R*.51,s*16.133,center),(0,s,0),.337)
                if s==1:
                    numbers((x,16.17,center+.43),'%02d'%(6+6*k+j*2),R*.493,'Paper')
                    box((x,16.195,center-2.29),(2.8,.08,.31),'Orange',0)
            box((x,16.62,z-2.25),(12.,.32,2.57),'Black')
            numbers((x,16.84,z-2.25),'%02d'%(6+6*k+j*2),1.88,'Bone')
def bench():
    start('BenchWorks')
    for s in [-1,1]:
        for y in [-53.,53.]:
            hexhead((s*19.5,y,8.21),Z,.78)
            for x in [22.,29.]:
                box((s*x,y,7.51),(.78,10.9,.156),'GraphiteGrip',.05)
            for z in [3.,5.]:rail((s*32.57,y-5.2,z),(s*32.57,y+5.2,z),.27,.23,'Nickel',.07)
        for y in [-49.,-13.,5.,37.,51.]:sidebolt(s*3.57,y,30.2,s)
        rail((s*4.49,-50.,34.76),(s*4.49,-8.,34.76),1.14,7.22,'Onyx')
        for j in range(8):
            yy=-45.+4.2*j
            spindle((s*5.064,yy,35.1),(s,0,0),[(0,1.68),(.15,1.67),(.31,1.27)],'Nickel',14)
            spindle((s*5.34,yy,35.1),(s,0,0),[(0,1.24),(.14,1.17)],'Sole',14)
        rail((s*4.,-28.,34.6),(s*4.,-42.,15.79),3.28,2.27,'Titanium')
        sidebolt(s*5.7,-42.,15.79,s,1.)
        sidebolt(s*5.65,-28.,34.6,s,1.05)
    sleeve((6.12,-28,34.6),X,1.72,7.,'Orange')
    # Pad piping and corresponding pairs of raised saddle stitches.
    for y,w,d,z in [(-25.,43.,80.,50.),(38.,40.,42.,47.5)]:
        jog(0,y,z+.74,w+.07,d+.09,3.06,'Trim',.21)
        jog(0,y,z-1.02,w+.08,d+.09,2.93,'Seam',.079)
        for s in [-1,1]:
            for j in range(int((d-8.)/1.82)):
                yy=y-d*.5+4.5+1.82*j
                rail((s*(w*.5+.026),yy,z-.47),(s*(w*.5+.026),yy+.91,z-.47),.074,.105,'Saddle',0)
def pull():
    start('Selector')
    for s in [-1,1]:
        x=54*s
        for y in [-45.,45.]:
            stone(x,y,7.78,14,8.25,1.08,1.7,'Black',3,.27)
            for side in [-1,1]:hexhead((x+side*4,y,8.87),Z,.675)
        for y in [-28.1,13.2]:
            pin((x,y,8),(x,y,201),1.52,'Chrome')
            for z in [10.,105.,192.]:cylinder(x,y,z,2.93,4.57,'Onyx',18)
        for z in [24.,172.,212.]:
            spindle((x,-20.,z),X,[(-2.8,4.21),(-2.5,5.22),(-1.7,5.43),(1.7,5.43),(2.5,5.22),(2.8,4.21)],'Titanium',28)
            for side in [-1.,1.]:
                P=x+side*3.05
                rail((P,-31.2,z),(P,-19.8,z),.82,7.7,'Onyx')
                loop((P+side*.54,-20.,z),X,2.37,.36,'Nickel',16,6)
                sidebolt(P+side*.66,-20.,z,side,1.52)
        for z in [22.,107.,196.]:
            for y in [-26.,10.]:
                pin((x,y,z),(x,y+3.6,z),2.68,'Graphite')
            bolt(x,16.,z,.96)
        for z in range(40,165,10):
            spindle((x,-27.98,z),Y,[(0,1.19),(.18,1.04)],'Titanium',12)
            cylinder_axis=(x,-27.77,z)
            spindle(cylinder_axis,Y,[(0,.71),(.041,.69)],'Sole',12)
        sleeve((x-8.9,35.,130.),X,1.98,17.8,'Stud')
        loop((x,34.,144.),Y,2.98,.49,'Chrome',18,7,3.81)
        pin((x,32.36,146.2),(x,30.1,151.),1.17,'Onyx')
        rail((x,-32.,9.),(x,27.,9.),7.64,2.3,'Onyx')
        # Uprights mechanically terminate in a welded saddle over each base.
        for side in [-1,1]:
            rail((x+side*3.1,-30,36),(x+side*3.1,-6,9.89),2.1,3.9,'Graphite')
            sidebolt(x+side*4.3,-30,36,side)
    for j in range(15):
        z=15.+4.5*j
        spindle((0,-13.55,z),Y,[(0,1.24),(.32,1.07),(.36,.82)],'Nickel',14)
        spindle((0,-13.13,z),Y,[(0,.74),(.04,.7)],'Black',12)
        for s in [-1,1]:box((s*9.41,-13.45,z-1.23),(12.6,.14,.214),'GraphiteGrip',0)
    for s in [-1,1]:
        pin((18*s,-28,80),(18*s,-28,84),2.68,'Black')
        rail((s*22,-28,10),(s*22,-32,9),5.7,5.4,'Onyx')
        bolt(44*s,-26.9,220,1.12)
    # Selector tongue snaps into the same numbered holes as AP7.
    pin((0,-13.44,46.5),(0,2,46.5),.66,'Steel')
    sleeve((0,-1.42,46.5),Y,1.96,7.1,'Orange')
    # Cable return, guide eye and stack cap.
    rail((-24.,-28,81.25),(24.,-28,81.25),23.,3.93,'Onyx')
    sweep([(0,-28,82),(0,-28,201),(0,-27.1,207),(0,-25.1,209),(0,-19.63,210.51),(0,-15.,209.51),(0,-11.,206),(0,-10.,200),(0,-10,86)],.475,'GraphiteGrip',8)
    spindle((0,-19.,203.15),X,[(-2.,7.75),(-1.14,8.31),(-.56,7.37),(.56,7.37),(1.14,8.31),(2.,7.75)],'Onyx',24)
    rail((0,-20,203),(0,-32,219),5.64,6.5,'Graphite')
    for s in [-1,1]:sidebolt(s*3.16,-19.,203.,s,1.73)
def rower():
    start('Flywheel')
    for s in [-1,1]:
        x=s*20.1
        def pt(t,r,xx):return (xx,-67.+r*cos(t),45.+r*sin(t))
        for r0,r1 in [(4.63,.92),(14.7,.21),(18.53,.22),(21.9,.92),(23.61,.29)]:loop((x,-67,45),X,r0,r1,'GraphiteGrip' if r1>.5 else 'Nickel',44,6)
        for j in range(36):
            t=j*pi/18
            rail(pt(t,4.71,x),pt(t+.179,21.67,x),.285,.275,'Onyx',0)
            if j%6==0:sidebolt(*pt(t,21.9,x+s*.92),s,.641)
        spindle((x,-67,45),(s,0,0),[(-1.5,5.71),(.16,5.71),(.55,4.55),(1.49,3.2)],'Titanium',32)
        sidebolt(x+s*1.53,-67,45,s,1.71)
        for j in range(8):
            y=-32.5+3.41*j
            box((s*22,y,23.89),(14.64,1.04,.29),'GraphiteGrip',.087)
        for y in [-34.,-6.]:
            for dx in [-5.,5.]:hexhead((s*22+dx,y,23.78),Z,.66)
        # Moulded heel-cup, textile foot strap, tongue, buckle.
        rail((s*14.34,-5.,23.44),(s*29.64,-5,23.44),2.35,5.2,'Graphite')
        for a in [-1,1]:
            xx=s*22+a*7.43
            rail((xx,-6,25),(xx,-15.,23.68),1.37,2.38,'Graphite')
            rail((xx,-18.,24.),(xx,-18.,31.),.72,4.25,'Leather')
        box((s*22,-18.,32.1),(15.33,4.31,2.75),'Leather',.85)
        box((s*25,-18,33.57),(4.8,5.2,.55),'Titanium',.23)
        box((s*25,-18,33.92),(3.15,3.72,.31),'Black',.13)
        rail((s*3.8,-47.,27.25),(s*3.8,114.,27.25),.65,.71,'Chrome')
        rail((s*5.62,24.37,31.),(s*5.62,55.43,31.),1.38,5.4,'Onyx')
        for y in [30.,50.]:sidebolt(s*6.54,y,31.,s)
        sleeve((s*5.,-5.,51.),(s,0,0),1.76,14.31,'Stud')
    jog(0,40.,37.9,36.,29.,3.59,'Seam',.116)
    for y in [-73.,100.]:
        for x in [-16.,16.]:hexhead((x,y,11.09),Z,.82)
    for j in range(20):
        t=j/20.*pi*2
        rail((-13.,-67.+24.18*cos(t),45.+24.18*sin(t)),(13.,-67.+24.18*cos(t),45.+24.18*sin(t)),1.21,.54,'GraphiteGrip',0)
def cardio():
    start('Stride')
    for s in [-1,1]:
        for y in [-76.,77.]:
            spindle((s*45.91,y,17.3),(s,0,0),[(0.,4.81),(.43,4.75),(.86,4.33),(1.,3.9)],'GraphiteGrip',28)
            sidebolt(s*46.96,y,17.3,s,1.43)
        for z in (10.6,22.92):
            rail((s*46.21,-83.,z),(s*46.21,84.,z),.61,.79,'Titanium' if z>20 else 'Black',.16)
        for i in range(7):sidebolt(s*46.61,-66+i*22,16.67,s,.68)
        for i in range(24):
            y=-77.+6.76*i
            box((s*41.4,y,30.41),(8.25,1.15,.291),'GraphiteGrip',.12)
        # Edge gasket, grip cuffs, knurled handle and capacitive HR strip.
        rail((s*33.,-81.,28.),(s*33.,84.,28.),1.02,1.73,'Black')
        sleeve((s*41.4,-39.1,112.46),Y,3.35,32.63,'GraphiteGrip')
        spindle((s*41.4,-27.1,112.6),Y,[(0,3.46),(.68,3.55),(7.92,3.55),(8.52,3.46)],'Nickel',24)
        for y in [-32,-15.]:loop((s*41.4,y,112.7),Y,3.43,.111,'Bronze',24,5)
        for y in [-54.,-51.]:
            rail((s*32.,y,119.),(s*40.8,y,113.2),2.73,2.66,'Onyx')
        for x0 in [-1.,1.]:hexhead((s*41.4+3.24*x0,-68.5,30.37),Z,.66)
        for i in range(6):
            box((s*30.2,-41.35,113.+1.53*i),(5.23,.54,.58),'Sole',.193)
            box((s*30.26,-41.06,113.+1.53*i),(4.72,.19,.24),'Titanium',0)
        for y in [-80.,82.]:hexhead((s*37.,y,30.39),Z,.7)
        for z in [112.5,123.7]:bolt(s*33.55,-41.36,z,.48)
        for x in [6.,15.]:
            spindle((s*x,-41.42,111.42),Y,[(0,1.21),(.98,1.1),(1.32,.84)],'GraphiteGrip',14)
    for j in range(24):
        x=(j-11.5)*2.1
        box((x,92.,26.21),(.94,4.33,.59),'Black',.24)
    rail((-39.,96.26,8.31),(39.,96.26,8.31),.48,.81,'Titanium',.15)
def kit():
    start('Exercise')
    stone(-230,-2237,5.54,132,49,7.8,6,'Rubber',5,1.25)
    jog(-230,-2237,13.4,125,42,5.1,'Titanium',.127)
    for i in range(3):
        x=-273+i*23;z=13.38;y=-2240.;h=60.-i*5
        # Hollow roll, concentric coil and compressed band around the mat.
        turn(x,y,z,[(9.61,0),(10.,.39),(10.,h-.52),(9.67,h),(2.21,h),(2.,h-.32),(2.,.3),(2.21,0)],'Foam' if i==1 else 'GraphiteGrip',36)
        points=[(x+(2.28+7.12*k/160)*cos(k*pi/10),y+(2.28+7.12*k/160)*sin(k*pi/10),z+h+.031)for k in range(161)]
        sweep(points,.118,'Black',4)
        for a in [z+10.,z+h-12.]:
            turn(x,y,a,[(10.,0),(10.33,.26),(10.33,3.08),(10.,3.35)],'Trim',28)
            box((x,y+10.28,a+1.71),(4.3,.99,4.11),'Sole',.33)
            box((x,y+10.84,a+1.71),(2.93,.18,2.2),'Nickel',.07)
    # Isotonic shaker, flip top and textured grip.
    jar(-176.,-2229.,13.41,5.63,25.,'Teal','Black')
    cylinder(-176.,-2229.,32.8,5.57,3.21,'Stud',28)
    box((-176.,-2228.,38.31),(2.94,8.,1.25),'Orange',.43)
    for j in range(3):
        stone(-199.,-2246.,13.36+j*4.77,31,21,4.77,3.61,'Terry',6,1.22)
        for s in [-1,1]:box((-199.+12.6*s,-2246.,18.14+j*4.77),(.73,18.14,.12),'Indigo',.031)
for fn in [bench,pull]:fn()
# Molded badge rail catches the floating PULSE lettering on the original seat.
start('BenchWorks')
box((-5.9,58.68,31.91),(24.11,2.4,5.81),'Black',.55)
box((-5.95,57.17,32.),(22.5,.76,5.62),'Titanium',.22)
box((.0,55.25,31.3),(6.,4.,5.2),'Graphite',.65)
for x in [-17.,4.55]:bolt(x,59.93,31.8,.54)
# Bearing plates & molded underside of both bench cushions.
for y,d,z in [(-25.,78.,43.92),(38.,40.,42.)]:
    stone(0,y,z-1.1,34.,d,1.89,2.9,'Black',5,.34)
    for sx in [-12.,12.]:
        rail((sx,y-.4*d,z-1.2),(sx,y+.4*d,z-1.2),1.76,1.06,'Nickel',.16)
start('Selector')
box((-12.,-25.96,219.8),(53.,1.61,6.4),'Black',.44)
for x in [-37.,13.4]:bolt(x,-25.16,219.82,.57)
for j in range(15):
    h=15.+4.5*j
    box((24.04,-13.17,h),(4.05,1.6,1.74),'Black',.22)
    box((-22.4,-13.33,h),(5.56,.33,1.59),'Nickel',.21)
    bolt(-22.7,-13.16,h,.57)
for s in [-1.,1.]:
    # Fill the hollow space behind the original diagonal adjustment rails.
    rail((s*54.,-5.92,22.),(s*54.,-5.92,196.),4.7,1.72,'Graphite',.41)
    for j in range(13):
        z=45.+10*j
        loop((s*54.,-4.79,z),Y,.78,.144,'Steel',12,4)
    for z in [22.,107.,196.]:
        spindle((s*54.,-8.6,z),Y,[(0,2.64),(1.74,3.23),(3.9,3.23),(4.49,2.34)],'Black',16)
        pin((s*54.,16.,z),(s*54.,16.47,z),1.65,'Nickel',12)
    for h in (9.,214.):
        box((s*54.,-32,h),(9.,9.96,4.35),'Black',.51)
        for j in [-1.,1.]:bolt(s*54+j*2.,-26.93,h,.47)

start('Selector')
# Load-bearing top shoe captures both guide shafts. Datum z=208, crosshead underside z=215.
for s in [-1,1]:
    x=s*18.
    spindle((x,-28.,0),Z,[(207.,1.32),(207.2,1.97),(208.91,1.97),(209.35,2.7),(212.94,2.7),(213.31,3.4),(215.6,3.4)],'Titanium',24)
    loop((x,-28.,209.5),Z,2.745,.24,'Black',18,6)
    stone(x,-29.95,213.21,11.4,12.52,2.04,1.64,'Onyx',4,.34)
    for dx in [-4,4]:hexhead((x+dx,-28.92,213.17),(0,0,-1),.62)
    # Pulley hanger with a vertical tie and diagonal brace, frame towards the back.
    x=s*54.
    for z in [24.,172.,212.]:
        for step in [-1,1]:
            px=x+step*3.44
            box((px,-25.5,z),(.72,12.6,5.4),'Graphite',.194)
            rail((px,-20.,z),(px,-30.,z+6.52),1.15,2.55,'Titanium',.18)
            sidebolt(px+step*.4,-25.4,z,step,.81)
    # An end plug at each termination of the slide rail.
    for y in [-28.1,13.2]:
        cylinder(x,y,201,1.8,.81,'Sole')
        cylinder(x,y,201.76,1.43,.23,'Nickel')
    rail((x,-22.,212),(x,13.2,201.),2.44,3.5,'Onyx',.41)
    rail((x,-19.,172.),(x,12.8,172.),2.04,3.33,'Onyx')
    for z in [172.,197.]:
        cylinder(x,13.2,z-2.85,2.4,5.7,'Titanium')
        loop((x,13.2,z+1.52),Z,2.47,.179,'Onyx',18,6)
    rail((x,-18.5,174.92),(x,19.,174.92),3.34,1.02,'Black')
    spindle((x,18.8,172.9),X,[(-2.23,1.74),(-1.83,2.1),(1.83,2.1),(2.23,1.74)],'Nickel',20)
    for j in [-1,1]:sidebolt(x+j*2.36,18.8,172.9,j,.58)
start('BenchWorks')
# Tie both pivots to the main rail, end stops and the plate backing.
for s in [-1.,1.]:
    box((s*3.76,-51.7,30.12),(1.47,6.49,8.27),'Graphite',.37)
    for j in [1.,-1.]:sidebolt(s*4.58,-51.7+1.58*j,30.12,s,.51)
    rail((s*3.7,48.,31.6),(s*8.6,58.14,31.6),2.14,2.14,'Graphite')
    box((s*3.63,38.,36.75),(1.82,26.28,8.18),'Onyx',.38)
    for j in [1.,-1.]:sidebolt(s*4.62,38.+9.74*j,36.7,s,.67)
emit(base/'BracketsSource','RackBearingCovers.blend')
pack('Brackets','RackBearingCovers_LOD0')
