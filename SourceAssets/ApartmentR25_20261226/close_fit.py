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
        width*=1.-.316*f*f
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
    # Return both edges of the hollow lip without any end caps.
    def lip(x,y,z,section,mat,n):
        a=section+[section[0]]
        for i in range(len(section)):
            r,h=a[i];R,H=a[i+1]
            for j in range(n):
                def v(q,k,t):
                    return x+q*cos(t*2*pi/n),y+q*sin(t*2*pi/n),z+k
                face([v(r,h,j),v(r,h,j+1),v(R,H,j+1),v(R,H,j)],mat,True)
    lip(x,y,47.12,[(12.0,0),(13.74,0),(14.,.36),(14.,1.8),(13.77,2.14),(12.61,2.14),(12.27,1.88),(12.22,.31)],'Graphite',48)
    for t in [pi,pi*.5,0,pi*1.5]:hexhead((x+13.94*cos(t),y+13.94*sin(t),48.05),(cos(t),sin(t),0),.435)
    canopy(2075.04,-1902.05,5.85,94.,'Indigo',-.029,-.031,.1)
    canopy(2082.,-1895.8,5.85,87.,'Rust',.019,.036,1.3)

start('ParasolKit')
vessel()
start('Season')
# A hand-thrown low foot, a rounded bowl and seven different citrus and pear profiles.
turn(1184,-1544,78.29,[(5.65,0),(6.68,.15),(6.78,.88),(7.41,1.13),(9.51,1.98),(12.02,3.48),(14.21,5.93),(15.,7.83),(15.32,8.),(14.78,8.031),(14.43,7.71),(13.8,5.91),(11.73,3.92),(9.,2.42),(6.,1.71)],'Ink',44)
loop((1184,-1544,86.26),(0,0,1),15.19,.116,'Bronze',41,6)
for j,(dx,dy,h,size,tilt) in enumerate([(0,0,5.45,3.91,.12),(-7.12,-3.06,7.04,4.,-.17),(-6.66,4.79,6.83,3.83,.121),(.96,7.47,6.72,3.52,-.22),(7.49,2.1,7.64,3.97,.26),(5.31,-5.91,6.84,3.63,-.15),(-1.42,-7.67,6.53,3.37,.22),(-3.62,.58,12.39,3.77,-.27),(3.68,.02,12.65,3.58,.24)]):
    pear=j in (1,4,7)
    s=size
    axis=Vector((tilt,-.14*cos(j*3.21),1.)).normalized()
    pos=Vector((1184+dx,-1544+dy,78.29+h))
    steps=[(-.89,.19),(-.971,.42),(-.81,.729),(-.51,.913),(-.19,.982),(.16,.91),(.46,.74),(.69,.52),(1.08,.429),(1.31,.316),(1.39,.21),(1.36,.11)] if pear else [(-.92,.12),(-.934,.31),(-.843,.521),(-.673,.763),(-.294,.966),(.02,1.),(.29,.963),(.59,.805),(.806,.587),(.93,.352),(.942,.178),(.88,.094)]
    spindle(pos,axis,[(a*s,d*s)for a,d in steps],'Pear' if pear else 'Ochre',24,lambda i,t:1.+.025*cos(5*t+j)+.012*sin(3*t))
    a=pos+axis*steps[-1][0]*s
    e=a+axis*(1.58 if pear else .47)
    pin(a,e,.146,'Walnut',7)
    if j>=7 or j==3:
        u=Vector((-4.84,1.51,.86))*(-1 if j==8 else 1)
        l=Vector((.24,1.18,.36))
        for g in range(6):
            f=g*.2
            mid=e+u*f+Vector((0,0,1.14*sin(pi*f)))
            row=[mid+l*q*(sin(pi*f)+.006)-Vector((0,0,.22*abs(q)))for q in [-1,0,1]]
            if g:
                for i in range(2):face([prev[i],row[i],row[i+1],prev[i+1]],'Jade',True)
            prev=row
jar(1328.,-1528.,78.29,5.95,26.,'Celadon','Walnut')
start('VanityInsert')
# The active cupboard tops extend into the bowl up to 78 cm. Return a spun liner above them with drain ferrule.
def bowl():
    layers=[(29.78,19.02,84.96),(29.34,18.81,85.18),(28.65,17.99,85.28),(27.41,16.9,84.82),(25.67,15.57,82.68),(23.13,13.24,80.98),(18.35,10.41,79.87),(11.4,6.19,79.14),(5.6,3.4,78.91),(2.43,2.43,78.76)]
    for i,(a,b,z) in enumerate(layers):
        p=[(565.27+b*cos(t*pi/32.),-1905.+a*sin(t*pi/32.),z)for t in range(64)]
        if i:
            for j in range(64):face([last[j-1],last[j],p[j],p[j-1]],'Chalk',True)
        last=p
    face(last,'Nickel')
bowl()
cylinder(565.27,-1905,78.39,2.51,.54,'Graphite',28)
loop((565.27,-1905.,79.),(0,0,1),2.55,.204,'Chrome')
cylinder(565.27,-1905.,78.94,1.76,.26,'Nickel',32)
# Safety overflow.
spindle((541.88,-1905,84.52),(0,0,1),[(0,2.51),(.35,2.62),(.87,2.24)],'Nickel',30)
emit(base/'FinalSource','CloseDetails.blend')
pack('Final','CloseDetails_LOD0')
