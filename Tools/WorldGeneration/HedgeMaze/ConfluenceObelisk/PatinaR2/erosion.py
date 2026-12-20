"""A shared displacement field for the two lips of a stone joint; units in cm.
Called with the mesh recipe namespace before AO. No global move of mounting anchors."""
from math import hypot
def sat(x):return max(0.,min(1.,x))
def smooth(x):return sat(x)**2*(3.-2.*sat(x))
def nick(a,b,irregularity):
    # A broken bevel on one side, a shorter opposing plane on the other.
    r=max(abs(a)*.89,abs(b)*.91,abs(a*.61+b*.81),abs(b*.72-a*.57))
    return sat((1-r+irregularity*.082)*2.37)*(1.-.44*abs(b)-.22*a)
def grit(x,y,z):
    return .56*sin(x*1.41-y*.59+z*.91)+.28*cos(x*.26+y*2.01-z*1.52)+.14*sin(x*3.6+z*2.13)
# Impact centres on the exposed plinth. Keep rear and front damage deliberately different.
fractures=[
    (-138.,50.4,11.5,5.,3.8),(-122.,48.8,6.,4.2,2.25),(-107.,7.1,13.2,5.5,2.8),
    (-97.,52.8,10.,4.6,3.65),(-83.,61.6,5.85,4.8,1.77),(-76.,12.,8.5,3.2,1.73),
    (-72.,4.4,9.2,3.3,1.95),(-51.,45.6,9.2,5.4,3.53),(-32.,9.5,15.,6.,2.87),
    (-16.,49.7,8.5,4.,2.5),(16.,60.,12.,6.2,2.1),(38.,53.,7.,3.4,2.2),
    (59.,7.,9.7,5.4,2.6),(74.,51.,12.,4.9,1.92),(118.,47.,7.2,4.,2.95),
    (165.,6.,14.,5.9,3.47),(191.,51.,11.,6.3,3.0)]
fractures=[(radians(a),z,w,h,depth) for a,z,w,h,depth in fractures]
def stone_scar(x,y,z,k):
    r=hypot(x,y)
    g=grit(x,y,z)
    if z<65. and r>106. and k in (4,5,8):
        a=atan2(y,x)
        guide=(a+pi/8)%(pi/4)-pi/8
        R=r*cos(guide)
        wound=0.
        for phi,level,w,h,d in fractures:
            if abs(z-level)>1.64*h:continue
            run=((a-phi+pi)%tau-pi)*r
            if abs(run)>w*2:continue
            wound+=d*nick((run+(z-level)*.54)/w,(z-level)/h,g)
        # Inset and soften the exposed nosing without opening the seams of the shell.
        out=smooth((R-(118.6 if z>53.6 else 122.2 if z>42. else 119.))/4.2)
        recess=out*(wound*(.82+.15*g)+.13+.12*g)
        lift=-min(1.63,.38*recess)*smooth((z-4.1)/2.0)*(.66+.28*g)
        if k==5:
            wear=0.
            for deg,z0 in [(-106.,30.),(-73.,22.),(-47.,37.),(25.,15.),(117.,33.),(184.,26.)]:
                q=((a-radians(deg)+pi)%tau-pi)*r
                wear+=nick(q/6.7,(z-z0)/5.15,g)
            recess=.92*wear*smooth((R-118.)/1.7)+.052*g
            lift=0.
        return (-recess*x/r,-recess*y/r,lift,sat(abs(recess)/2.9))
    if k in (1,2,3) and z>66.9 and z<579.:
        # Common field for the arch jamb, inner return and adjoining facade.
        sx=1 if x>=0 else -1;sy=1 if y>=0 else -1
        gap=depth(z)-abs(y)
        window=abs(x)-opening(z)
        face=smooth((8.7-gap)/6.85)
        spall=0.
        if 145.<z<480. and -3.<window<16.:
            for s,h,height,width0,amp in [(-1,173.,9.,6.6,2.75),(-1,271.,5.,4.,1.35),(1,199.,7.,5.1,1.54),
                (1,296.,10.,5.,1.75),(-1,431.,5.7,4.4,1.8),(1,413.,6.,4.,1.39)]:
                dz=z-h-(25.7 if y>0 else 0.)
                if sx==s and abs(dz)<height*1.7:
                    spall+=amp*nick((window+.18*dz)/width0,dz/height,g)
        dx=sx*spall*smooth((8.-window)/7.)*face*.74
        dy=-sy*face*spall*.94
        # Compressed exposed tips on the raised lower sill.
        if 137.8<z<145.8 and gap<4. and abs(x)<34.:
            loss=max(0.,nick((x+16.)/7.,(z-143.5)/2.0,g))+max(0.,nick((x-24.)/4.,(z-144.)/1.37,g))
            dy-=sy*loss*.82
            return dx,dy,-loss*.67,sat(loss)
        corner=smooth(1.-abs(abs(x)-lip(z))/6.1)
        notch=nick((z-105.-sx*14.)/8.,(abs(x)-lip(z))/5.7,g)
        dy-=sy*face*corner*(.26+.19*g+.92*notch)
        # Subtle pecking only on the lower reach, leaving the machined bronze undisturbed.
        heavy=face*smooth((171.-z)/95.)*smooth((z-69.)/12.)
        dy-=sy*.087*g*heavy
        return dx,dy,0.,sat(spall*.38+abs(dy)*.20)
    return (0.,0.,0.,0.)
def cut_metal(x,y,z,k):
    if k!=24:return 0.,0.,0.,0.
    phi=atan2(z-432.,x)
    r=hypot(z-432.,x)
    side=1 if r>164. else -1
    grain=grit(x,y,z)
    cut=0.
    for deg,r0,scale,w in [(103.2,167.8,.86,2.3),(118.,159.8,.61,1.94),(148.6,167.8,.73,2.56),
        (167.3,167.4,1.13,2.67),(-143.,160.,.77,2.13),(-33.,167.9,.68,2.57),
        (-16.,160.,.65,2.14),(12.,167.9,.83,2.16),(37.8,160.,1.48,3.48)]:
        s=(phi-radians(deg))*164.
        if abs(s)<5.6:cut+=scale*nick(s/w,(r-r0)/2.35,grain)
    # Old hammer marks and small losses where the bronze ribbon broke.
    tip=min(abs(phi-radians(99.25)),abs(phi-radians(40.5)))*164.
    along=smooth(1.-tip/2.6)*(.52*grain+.85*sin(3.01*r))
    erosion=-side*(cut+.046*grain)
    return (erosion*cos(phi)-along*sin(phi),.029*grain,erosion*sin(phi)+along*cos(phi),sat(abs(along)*.8+cut))
loss=[]
for chart in charts:
    k=chart['k']
    for idx in range(chart['p'],chart['p']+chart['n']):
        x,y,z=xyz[idx]
        a,b,c,dmg=stone_scar(x,y,z,k) if k<10 else cut_metal(x,y,z,k)
        xyz[idx]=[x+a,y+b,z+c]
        loss.append(dmg)
        if dmg>.13:
            params[idx][2]=mix(params[idx][2],.86,dmg*.68)
