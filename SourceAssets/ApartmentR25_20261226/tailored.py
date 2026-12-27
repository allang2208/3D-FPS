"""Fitted hallway objects from the R24 mount survey. Body, seams and all joints are true 3D."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jeweller import *
def canopy(x,y,z,top,tone,tilt,lean,theta):
    axis=Vector((tilt,lean,1.)).normalized()
    dx=Vector((1.,0.,-tilt)).normalized();dy=axis.cross(dx)
    def p(u,v,h):
        return Vector((x,y,z))+axis*h+dx*u+dy*v
    h=top-21.4
    # Chromed end, telescopic shaft, locking button, collar and separate upper ferrule.
    spindle(p(0,0,0),axis,[(0,.42),(1.15,.57),(6.,.68),(8.,.51),(h,.52),(h+1.,.79),(h+4.,.73),(top-2.,.79)],'Titanium',18)
    spindle(p(0,0,h-.53),axis,[(0,1.32),(.31,1.67),(1.14,1.65),(1.28,1.56),(1.34,1.03),(2.25,1.01)],'Black',20)
    loop(p(0,0,h+.93),axis,1.65,.14,'Bronze',26,6)
    # Eight separate gores overlap in a helical wrap. Tension gathers above and below the tie.
    def pt(i,t,g,dr=0):
        a=theta+2*pi*i/8.+(.84*t-.12*sin(2*pi*t))+.671*g+.028*sin(6.*g+i*.5)
        v=math.sin(pi*t)
        f=max(0.,(g-.848)/.152)
        length=(h-8.)*g+8.-(3.68+1.09*sin(i*2.8)+.66*sin(3*i))*f*f*(.45+.65*v)
        clamp=exp(-((length-h+18.7)/4.89)**2)
        width=1.02+2.75*max(0.,sin(g*pi*.59))**.67+1.09*g
        width*=1.-.205*f*f
        relief=(.47*v-.61*sin(t*pi*2)+.35*sin(4.*t*pi+g*10.)+.19*cos(6*pi*t+.67*i))*(.57+.51*g)
        ripple=.23*sin(15*g+i*1.7+t*2.95)+.15*sin(32*g-4*t+i)
        rad=(width+relief+ripple)*(.997-.85*clamp)+3.44*.85*clamp+dr
        return p(rad*cos(a),rad*sin(a),length)
    us=[0,.064,.19,.36,.53,.71,.88,.964,1.]
    vs=[0.,.16,.33,.49,.55,.601,.65,.705,.74,.78,.825,.861,.899,.927,.955,.981,1.]
    for i in range(8):
        surface=[[pt(i,u,v)for u in us] for v in vs]
        for row in range(len(vs)-1):
            for j in range(len(us)-1):
                pts=[(row,j),(row,j+1),(row+1,j+1),(row+1,j)]
                face([surface[m][n] for m,n in pts],tone,True,[(.05*us[n]+i*.057,(vs[m]*(h-8)+.41*i)*.01)for m,n in pts])
        # Rolled seam, canvas return and the polished rib tip emerging at the crown.
        sweep([pt(i,.964,v,.046)for v in vs],.078,'Trim',5)
        hem=[pt(i,u,1.,.045)for u in us]
        sweep(hem,.127,'Trim',6)
        for t in range(len(us)-1):
            a,b=hem[t:t+2]
            face([a,b,pt(i,us[t+1],1.,-.46),pt(i,us[t],1.,-.46)],tone,True)
        q=pt(i,.964,1.)
        pin(q,q+axis*1.08,.167,'Nickel',8)
        sweep([q-axis*.034,p(.93*cos(theta+i*pi/4+1.477),.93*sin(theta+i*pi/4+1.477),h-.91)],.13,'Onyx',6)
    strap=h-18.7
    # Close the eight overlapping canopy returns around the runner. Tucked cotton hem, visible fabric tips and press studs.
    spindle(p(0,0,h-4.2),axis,[(0,.64),(.32,2.11),(1.19,2.71),(3.1,2.87),(3.42,2.58),(3.86,1.45),(4.33,.98)],tone,32,lambda i,t:1.-.09*cos(t*8.0))
    for i in range(8):
        pt0=pt(i,.17,.814,.02)
        pt1=pt(i,.19,.926,.02)
        pt2=pt(i,.22,.989,.02)
        sweep([pt0,pt1,pt2],.047,'Seam',4)
    # A raised keeper carries double stitched edges and a recessed press stud.
    spindle(p(0,0,strap),axis,[(-1.64,3.72),(-1.49,3.98),(1.42,4.02),(1.61,3.72)],'Leather',36)
    for h0 in [-1.21,1.19]:loop(p(0,0,strap+h0),axis,4.03,.055,'Seam',32,5)
    spindle(p(-3.89,0,strap),-dx,[(0,1.03),(.38,1.19),(.49,1.14),(.57,.94),(.59,.67)],'Tan',20)
    spindle(p(-4.43,0,strap),-dx,[(0,.73),(.12,.74),(.24,.59),(.28,.34)],'Bronze',18)
    # The last sixteen centimetres of the handle form a continuous oval crook, not mitred bars.
    spindle(p(0,0,top-10.),axis,[(0,1.15),(.63,1.29),(1.,1.21),(2.42,1.21),(2.69,1.43)],'Black',18)
    spindle(p(0,0,top-8.),axis,[(0,1.34),(.12,1.43),(.69,1.45),(.82,1.34)],'Bronze',26)
    line=[p(0,0,top-7.16),p(0,0,top-5.),p(0,0,top)]
    for j in range(1,29):
        a=pi*j/28.
        line.append(p(.45*(1-cos(a)),4.45*(1-cos(a)),top+4.8*sin(a)))
    line.extend([p(.9,8.9,top-1.68),p(.82,8.83,top-3.49),p(.76,8.73,top-4.17)])
    sweep(line,[1.32+.138*sin(pi*i/(len(line)-1.)) for i in range(len(line))],'Walnut' if tone=='Indigo' else 'Leather',14,up=(1,0,0))
    spindle(line[-1],-axis,[(-.06,1.31),(.13,1.36),(.38,1.33),(.56,1.03),(.62,.25)],'Bronze',21)
    for g in [0,1.8,3.6]:loop(p(0,0,top-6.4+g),axis,1.39,.057,'Bronze',20,5)
    tether=[p(-.53-1.87*sin(pi*i/17),-.3+1.77*sin(2*pi*i/17),top-9.2-11.3*sin(pi*i/17))for i in range(18)]
    sweep(tether,.13,'Saddle',6)
def vessel():
    x,y=2079.,-1899.
    # A hollow slat screen, inner drip bucket and bottom feet.
    for i in range(4):
        a=i*pi*.5+.78;cylinder(x+cos(a)*9.,y+sin(a)*9.,1.79,1.58,1.02,'Rubber',12)
    turn(x,y,2.75,[(11.76,0),(13.,.36),(13.61,1.24),(13.61,3.2),(13.05,3.84),(12.35,3.84),(12.11,1.93)],'Graphite',48)
    turn(x,y,4.52,[(11.26,0),(11.7,.79),(11.74,38.7),(11.87,39.31),(11.81,39.79),(11.35,39.8),(11.11,39.31),(11.03,1.4)],'Onyx',48)
    for g in range(30):
        a=g*pi/15.
        pts=[(x+12.71*cos(a),y+12.71*sin(a),6.03),(x+13.13*cos(a),y+13.13*sin(a),48.18)]
        beam(pts[0],pts[1],1.76,.76,'Onyx',.15,(cos(a),sin(a),0))
    for z,r0,m in [(5.69,13.58,'Bronze'),(9.15,13.15,'Graphite'),(45.1,13.54,'Graphite'),(49.18,13.5,'Bronze')]:
        loop((x,y,z),(0,0,1),r0,.43,m,48,8)
    turn(x,y,47.12,[(12.0,0),(13.74,0),(14.,.36),(14.,1.8),(13.77,2.14),(12.61,2.14),(12.27,1.88),(12.22,.31)],'Graphite',48)
    for t in [pi,pi*.5,0,pi*1.5]:hexhead((x+13.94*cos(t),y+13.94*sin(t),48.05),(cos(t),sin(t),0),.435)
    canopy(2075.04,-1902.05,5.85,94.,'Indigo',-.029,-.031,.1)
    canopy(2082.,-1895.8,5.85,87.,'Rust',.019,.036,1.3)
def tray():
    x,y,z=2071,-1741,100.02
    # Formed leather insert and bound edge.
    stone(x,y,z,30.55,43.5,1.7,5.6,'Saddle',6,.43)
    stone(x,y,z+1.54,28.5,41.8,.25,4.88,'Leather',6,.09)
    jog(x,y,z+1.34,29.67,42.75,5.21,'Tan',.64)
    jog(x,y,z+1.9,29.45,42.7,5.17,'Seam',.081)
    # Machined key ring with two individually cut keyways.
    for j in range(2):loop((2068,-1753,102.03+.23*j),(0,0,1),2.37,.133,'Chrome',29,6)
    for sign in [-1,1]:
        qx=2068+sign*1.63;qy=-1750.39
        loop((qx,qy,102.14),(0,0,1),1.19,.365,'Champagne',16,6)
        d=Vector((sign*.417,.908,0));a=Vector((qx,qy,102.17))+d*1.
        beam(a,a+d*5.2,1.37,.368,'Champagne',.075)
        beam(a+d*.27+Vector((0,0,.181)),a+d*4.87+Vector((0,0,.181)),.166,.072,'Nickel',0)
        for j in range(4):
            p=a+d*(j*.63+2.66)
            beam(p,p+Vector((sign*(.73+.24*(j%2)),-.32,0)),.36,.32,'Champagne',.041)
    # Card wallet with folded spine and actual projecting cards.
    for dz,m in [(0,'Saddle'),(.46,'Black'),(.72,'Paper'),(.94,'Teal'),(1.27,'Saddle')]:
        stone(2072,-1732.+dz*.39,101.83+dz,11.95-(.86 if .2<dz<1. else 0),8.1,.424 if m=='Saddle' else .23,1.17,m,4,.139)
    jog(2072,-1731.54,103.55,11.09,7.32,.79,'Seam',.052)
    box((2072,-1732.,103.58),(3.39,1.51,.19),'Bronze',.06)
    for i in [-1,1]:cylinder(2072+i*1.32,-1732.,103.71,.108,.23,'Black',8)
def fragrance():
    stone(2071,-1817,100.03,28.,34.,1.51,5.5,'Smoked',7,.41)
    jog(2071,-1817,101.51,26.82,32.81,5.2,'Bronze',.19)
    x,y=2075,-1823
    spindle((x,y,101.55),(0,0,1),[(0,3.41),(.35,3.96),(.92,4.14),(9.23,4.13),(9.76,4.03),(10.21,3.69),(10.79,2.4),(11.42,1.94),(12.24,1.85)],'Ink',40,lambda i,t:1.+(.019*sin(18*t) if i in (2,3) else 0))
    cylinder(x,y,113.45,2.04,1.45,'Bronze',32)
    cylinder(x,y,114.92,1.68,.031,'Black',26)
    for i in range(7):
        t=i*2.39
        sweep([(x+.63*cos(t),y+.64*sin(t),114.),(x+4*cos(t),y+4*sin(t),126.),(x+8.91*cos(t),y+8.91*sin(t),134.+1.6*i)],.127,'Birch' if i%2 else 'Walnut',7)
    x,y=2066,-1811
    turn(x,y,101.55,[(4.97,0),(5.32,.34),(5.42,1.01),(5.42,7.1),(5.28,7.8),(4.8,7.8),(4.8,7.1)],'Clay',38)
    for h in (103.1,103.46,108.11):loop((x,y,h),(0,0,1),5.43,.079,'Bronze',36,5)
    turn(x,y,109.32,[(5.51,0),(5.68,.22),(5.64,1.33),(5.3,1.68),(4.8,1.73)],'Walnut',32)
    loop((x,y,111.05),(0,0,1),4.4,.112,'Bronze')
    # Engraved border and five small breaks in the porcelain label.
    box((2070.86,-1823,106.9),(.19,5.1,4.21),'Bone',.069)
    for i in range(5):box((2070.75,-1823,105.72+i*.53),(.038,2.14+.54*cos(i),.091 if i<4 else .31),'Ink',.012)
start('Parasols')
vessel()
start('HallTable')
tray();fragrance()
vase(2072,-1680.,100.04,13.1,21.5,'Clay')
twig(2072,-1680,119.53,43.,16.,16,13)
twig(2071,-1679,119.53,26.,12.8,43,6)
emit(base/'TailoredSource','FoldStudy.blend')
pack('Tailored','FoldStudy_LOD0')
