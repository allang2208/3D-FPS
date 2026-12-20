"""Re-use the T2 R3 carved shell profile, never the basin or water. T7 has a solid raised altar top."""
from pathlib import Path
path=Path(__file__).resolve().parents[1]/'BriarCloister/FontR3/font.py'
base=path.read_text(encoding='utf8').split('# Underwater opus sectile')[0]
base=base.replace("SM_BC3_","SM_BW_").replace("M_BC3_","M_BW_").replace('(-6.,90.)','(-6.,112.)').replace('*139.+Z*z','*216.+Z*z')
base=base.replace('p.z*.01,1.-shade[v]',"p.z*.01+(.36 if kind=='Scree' else 0.),1.-shade[v]")
exec(compile(base,str(path),'exec'))
# Faceted courses with a bedded, projecting rim and an inset top slab supporting the talons.
lathe([(117.1,77.,.21),(120.1,83.6,.43),(120.1,87.5,.35),(119.67,88.8,.6),
 (118.4,89.6,.91),(113,89.6,.75),(112.3,89.94,.48),(110.7,90.14,.94),(99,90.14,.57)],1)
# A row of tiny worn dentils underneath each projecting cap.
for k in range(8):
 n=radial(k*pi/4);a=Z.cross(n)
 for t in range(-6,7):
  pos=n*(131.1*C)+a*(t*7.44)+Z*71.9
  relief(pos,n,a,Z,[(-2.1,-2.1),(2.1,-2.1),(2.42,1.82),(-2.42,1.82)],[(1.,-.71,.35),(.94,1.3,.55),(.80,1.66,.84)],2)
for p in verts:
 p.x*=1.546;p.y*=1.546;p.z*=1.25
# Weathered narrow fragments and chips gathering at the foot of the piers.
def chip(c,r):
 angle=rng.uniform(0,tau);h=r*rng.uniform(.29,.84);s=rng.uniform(.46,.89)
 count=rng.randint(5,9)
 dirs=[radial(angle+tau*(j+rng.uniform(-.23,.23))/count)*rng.uniform(.75,1.17) for j in range(count)]
 for i,(radius,z) in enumerate(((.77,-.35),(1.,.17),(.69,.75),(.39,1.))):
  row=loop([c+V((q.x*radius*r,q.y*radius*r*s,h*(z+.155*q.y-.21*q.x+rng.uniform(-.08,.08)))) for q in dirs])
  if i:join(last,row,0,[.23,.32,.58,.89][i])
  else:face(row[::-1],0,.23)
  last=row
 face(last,0,.66)
for k in range(22):
 a=rng.uniform(0,tau)
 for j in range(rng.randint(3,12)):
  d=a+rng.gauss(0,.094)
  chip(radial(d)*(199.8/cos((d+pi/8)%(pi/4)-pi/8)+rng.expovariate(.074)),rng.uniform(1.1,6.8))
export('Plinth',True)
reset()
for i in range(178):
 a=rng.uniform(0,tau);rr=rng.uniform(24,167)
 c=V((cos(a)*rr*.8-6,sin(a)*rr*.94-12,0))
 chip(c,rng.uniform(3,16)*max(.19,1.3-rr/138))
for i in range(29):
 c=V((rng.uniform(-48,47),rng.uniform(-113,22),0))
 chip(c,rng.uniform(12,25))
for i in range(64):
 c=V((rng.uniform(-171,-25),rng.uniform(-360,-123),0))
 chip(c,rng.uniform(1.2,7.8))
export('Scree')
bpy.data.objects['SM_BW_Scree'].location=V((0,-550,0))
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Altar.blend'))
