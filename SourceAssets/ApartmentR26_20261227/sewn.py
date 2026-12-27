"""Fitted hallway objects from the R24 mount survey. Body, seams and all joints are true 3D."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jeweller import *
from welt import stitch
compact=__name__=='compact'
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
    blue=tone=='Indigo'
    material='RainBlue' if blue else 'CopperRain'
    phase=.42 if blue else 2.61
    turn_angle=1.05 if blue else -.958
    strap=h-(18.21 if blue else 15.71)
    # Warp and weft follow the individual gore. Each rib rotates into the wrap at the strap.
    def tuck(i,t,g,offset=0.):
        a0=theta+pi*.25*i
        a=a0+.798*t+.066*sin(pi*t)+turn_angle*(.68*g+.27*g*g+.046*sin(14.*g+phase)+.12*exp(-((g-.74)/.12)**2))+.067*sin(7*g+phase+i*2.1)*sin(pi*t)
        rem=max(0.,(g-.912)/.088)
        u=sin(t*pi)
        foldtop=1.28+.94*(.5+.5*cos(a*3.+phase))+(.576+.756*sin(i*1.33+phase))*u
        at=8+(h-8)*g-rem*rem*foldtop
        # Bias the keeper around the shaft instead of drawing a horizontal ring through the cloth.
        yk=at-strap-.49*cos(a+phase)
        compressed=exp(-((yk/3.14)**2))
        root=1.52+2.27*min(g*1.75,1.)+.183*sin(7.43*g+i*1.919)
        swell=.557*exp(-((yk-5.93)/4.65)**2)+.68*exp(-((yk+4.23)/5.15)**2)+.21*cos(i*.77+g*3.)
        edge=.984-.17*rem
        ridge=t+.099*sin(6.6*g+i*.701+phase)+.049*sin(13*g+i)
        roll=.432*sin(2*pi*ridge-.56)+.29*cos(4*pi*ridge+g*2.33)+.141*sin(6*pi*ridge+phase)
        trench=-.78*exp(-((ridge-.776)/.122)**2)
        # Folds fan out from the tie; their amplitude drops inside the strap and at the hub.
        pull=cos(1.86*yk+.79*i+4.2*t+.75*sin(5*t))*exp(-((abs(yk)-3.28)/4.27)**2)
        peak=.143*sin(16*g+2.27*i+3.98*t)+.075*sin(29*g+6.01*t+i*1.27)
        dr=edge*(root+swell+.329*cos(a*3.1+phase)+(.56+.25*g)*(roll+trench)+peak+.264*pull+.071*sin(33*g+6.11*t+phase))
        # Match both lips of the neighbouring tuck along the buried seam.
        seam=edge*(1.55+2.25*min(1.,g*1.75)+.19*sin(a*3.+g*4.)+.41*cos(8.*g+phase)+.33*exp(-((yk-5.9)/3.71)**2))
        w=exp(-(min(t,1.-t)/.121)**2)
        dr=dr*(1.-w)+w*seam
        dr=(1.-compressed)*dr+compressed*(3.24+.078*sin(6*pi*t+phase))
        if abs(yk)<1.79:dr=min(dr,3.559)
        dr+=offset
        return p(dr*cos(a),dr*sin(a),at)
    vs=[0.,.22,.39,.498,.562,.591,.61,.64,.665,.69,.71,.731,.75,.77,.79,.81,.83,.85,.87,.893,.918,.94,.96,.976,.989,1.]
    us=[0.,.061,.16,.271,.37,.462,.565,.669,.741,.809,.887,.947,1.]
    for i in range(8):
        grid=[[tuck(i,t,g) for t in us]for g in vs]
        for j in range(len(vs)-1):
            for k in range(len(us)-1):
                ij=[(j,k),(j,k+1),(j+1,k+1),(j+1,k)]
                face([grid[b][c]for b,c in ij],material,True,[(.076*us[c]+.077*i,((h-8)*vs[b]+.57*i)*.01) for b,c in ij])
        # Slightly irregular turned hems; a separate internal return closes the dark valley.
        sweep([tuck(i,.946,g,.026)for g in vs if g>=.39],.082,'EdgeTape',4 if compact else 5)
        sweep([tuck(i,t,1,.012)for t in us],.119,'Trim',4 if compact else 5)
        for t,t1 in zip(us,us[1:]):
            face([tuck(i,t,1),tuck(i,t1,1),tuck(i,t1,1,-.67),tuck(i,t,1,-.67)],material,True)
        for j in range(9):
            g=.808+j*.019
            q=tuck(i,.88,g,.086);e=tuck(i,.88,g+.01,.086)
            if compact:stitch(q,e,q-p(0,0,(q-p(0,0,0)).dot(axis)),.092)
            else:beam(q,e,.061,.055,'Stitch',0)
        end=tuck(i,.94,1)
        pin(end,end+axis*.91,.128,'NickelWorn',8)
        root=p(.89*cos(theta+i*.785+turn_angle),.89*sin(theta+i*.785+turn_angle),h-.58)
        sweep([end,end.lerp(root,.43)+axis*.39,root],.134,'GraphiteGrip',6)
        # Sewn ridge on the opposite side of the tucked valley. Leave the stretch below the tie free.
        sweep([tuck(i,.135,g,.041)for g in vs if .81<=g],.054,'Trim',4)
        head=tuck(i,.954,.985,.02)
        pin(head,head+axis*.71,.182,'Bronze',10)
    # A closed, crimped underlayer at the ends prevents holes when inspected from above.
    spindle(p(0,0,h-7.2),axis,[(0,.6),(.27,2.29),(3.1,3.15),(5.1,2.54),(6.3,2.12),(7.11,1.42),(7.54,1.21)],material,32,lambda i,t:1.+.094*sin(8*t+phase))
    spindle(p(0,0,8),axis,[(0,.72),(6,1.55),(20,2.41),(strap-12,2.36),(h-13,2.47)],material,20)
    # The seam runs around a biased band. The short free end lifts away from the roll.
    def keep(a,r,z):return p(r*cos(a),r*sin(a),strap+.49*cos(a+phase)+z)
    for block in (False,True):
        n=12 if block else 36
        def q(j,k):
            f=j/n;a=pi-.53+1.54*f if block else 2*pi*f
            r=(4.006+.39*max(0.,(f-.62)*2.6)**2 if block else 3.88)+(.06 if abs(k)<1.4 else -.038)
            return keep(a,r,k-.19*f*block)
        for j in range(n):
            for l,h0 in [(-1.69,-1.55),(-1.55,1.55),(1.55,1.69)]:
                face([q(j,l),q(j+1,l),q(j+1,h0),q(j,h0)],'Saddle' if not blue else 'Leather',True)
        for j in range(n):
            for topedge in [-1.421,1.421]:
                a=q(j,topedge);b=a.lerp(q(j+1,topedge),.59)
                if compact:stitch(a,b,a-p(0,0,(a-p(0,0,0)).dot(axis)),.097)
                else:beam(a,b,.083,.079,'Stitch',0)
    # A doubled leather tab, stitching and a shallow annular stamping around the fastening.
    for t in [-.24,.24]:
        for j in range(3):
            f=-1.22+.897*j
            beam(keep(pi+t,4.08,f),keep(pi+t,4.079,f+.413),.067,.08,'Bone',0)
    origin=p(-4.01,0,strap+.49*cos(pi+phase))
    spindle(origin,-dx,[(0,1.03),(.18,1.14),(.28,1.01),(.35,.89)],'NickelWorn',20)
    spindle(origin-dx*.32,-dx,[(0,.819),(.15,.837),(.28,.657),(.33,.432)],'Bronze',20)
    loop(origin-dx*.54,dx,.498,.058,'Onyx',20,5)
    spindle(origin-dx*.606,-dx,[(0,.326),(.08,.311),(.117,.278)],'Champagne',14)
    # The last sixteen centimetres of the handle form a continuous oval crook, not mitred bars.
    spindle(p(0,0,top-10.),axis,[(0,1.15),(.63,1.29),(1.,1.21),(2.42,1.21),(2.69,1.43)],'Black',18)
    spindle(p(0,0,top-8.),axis,[(0,1.34),(.12,1.43),(.69,1.45),(.82,1.34)],'Bronze',26)
    line=[p(0,0,top-7.16),p(0,0,top-5.),p(0,0,top)]
    for j in range(1,29):
        a=pi*j/28.
        line.append(p(.45*(1-cos(a)),4.45*(1-cos(a)),top+4.8*sin(a)))
    line.extend([p(.9,8.9,top-1.68),p(.82,8.83,top-3.49),p(.76,8.73,top-4.17)])
    sweep(line,[1.32+.138*sin(pi*i/(len(line)-1.)) for i in range(len(line))],'Walnut' if tone=='Indigo' else 'Leather',18,up=(1,0,0))
    spindle(line[-1],-axis,[(-.06,1.31),(.13,1.36),(.38,1.33),(.56,1.03),(.62,.25)],'Bronze',21)
    for g in [0,1.8,3.6]:loop(p(0,0,top-6.4+g),axis,1.39,.057,'Bronze',20,5)
    # Handle backing follows a stitched line of the crook with shallow overlapping half-hitches.
    if not blue:
        for i in range(2,len(line)-4,2):
            a=(i-2)*pi/28.
            v=axis*cos(a)+dy*sin(a)
            loop(line[i],v,1.447,.044,'Saddle',15,4)
        for step in range(2,24):
            q0=step/29.*pi
            def knot(q):
                return p(-.917+.23*(1.-cos(q)),4.45*(1-cos(q))-.7*cos(q),top+5.52*sin(q))
            beam(knot(q0),knot(q0+.055),.075,.074,'Seam',0)
    else:
        for depth in [-.3, .06]:
            loop(p(0,0,top-3.52+depth),axis,1.333,.065,'NickelWorn',24,5)
    tether=[p(-.53-1.87*sin(pi*i/17),-.3+1.77*sin(2*pi*i/17),top-9.2-11.3*sin(pi*i/17))for i in range(18)]
    sweep(tether,.108,'Saddle',6)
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
        loop((x,y,z),(0,0,1),r0,.43,m,48,6 if compact else 8)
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
    for i in range(6):
        a=2*pi*i/6.
        for z0 in [7.7,44.61]:
            hexhead((x+13.31*cos(a),y+13.31*sin(a),z0),(cos(a),sin(a),0),.212)
    canopy(2075.04,-1902.05,5.85,94.,'Indigo',-.029,-.031,.1)
    canopy(2082.,-1895.8,5.85,87.,'Rust',.019,.036,1.3)

if compact:
    start('CaneFinish');vessel()
else:
    start('CaneFinish');vessel()
    emit(base/'TailorSource','FoldedGores.blend')
    pack('Tailor','HemAndStrap')
