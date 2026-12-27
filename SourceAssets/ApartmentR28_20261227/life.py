"""Low-polygon moving station groups. Route per vertex; all pedestrians in one section."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
import forms
rand=random.Random(519)
def commuter(a,b,along,layer,scale,attire,backpack,hood):
    dx=b[0]-a[0];dy=b[1]-a[1]
    x=a[0]+dx*along;y=a[1]+dy*along
    z=GROUND+.158
    heading=atan2(dy,dx)
    def p(i,j,k):return turn((x,y,z),i*scale,j*scale,k*scale,heading)
    def poly(v,role):
        face([p(*c[:3]) for c in v],role,None,[(dx,dy,along,layer+.5+c[3]*.398)for c in v])
    def tapered(profile,role,steps=5):
        previous=None
        for i,j,k,w,d,v in profile:
            row=[(i+w*cos(l*2*pi/steps),j+d*sin(l*2*pi/steps),k,v)for l in range(steps)]
            if previous:
                for m in range(steps):poly([previous[m-1],previous[m],row[m],row[m-1]],role)
            previous=row
        poly(previous,role)
    incl=rand.uniform(-.023,.056)
    longcoat=attire in ['clay','cream','indigo']
    tapered([(0,0,.642 if longcoat else .877,.171,.216,0),(.018,0,1.161,.153,.198,0),(.04,0,1.382,.189,.258,0),(.05,0,1.476,.134,.142,0)],attire,7)
    tapered([(.045,0,1.433,.098,.097,0),(.082+incl,0,1.619,.141,.119,0),(.072,0,1.732,.093,.089,0)],attire if hood else 'coal',6)
    if not hood:tapered([(.183+incl,0,1.489,.047,.084,0),(.19+incl,0,1.603,.06,.091,0)],'reed',4)
    if backpack:tapered([(-.184,0,1.009,.102,.162,0),(-.179,0,1.374,.093,.167,0),(-.162,0,1.442,.059,.133,0)],'graphite',5)
    legs=rand.choice(['coal','graphite','indigo','umber'])
    for s in (-1.,1.):
        tapered([(0,s*.107,.122,.055,.064,s),(.042,s*.108,.527,.094,.079,.39*s),(0,s*.107,.94,.114,.112,0)],legs,5)
        tapered([(.06,s*.105,.0,.139,.069,s),(.047,s*.105,.139,.118,.07,s)],'coal',4)
        tapered([(.076,s*.293,.846,.068,.066,-.765*s),(-.018,s*.267,1.09,.081,.072,-.41*s),(.03,s*.216,1.376,.093,.083,0)],attire,5)
def lane(x1,x2,offset,person,classic):
    a=frame(x1,offset);b=frame(x2,offset)
    commuter(a,b,person,classic,rand.uniform(.89,1.081),rand.choice(['coat','coat','indigo','jade','cream','red','clay','sky','storm','graphite']),rand.random()<.55,rand.random()<.41)
begin('Walkers',frame(8.,3.),'Walk')
for j,(a,b) in enumerate([(-157,-95),(-95,-34),(-34,40),(40,105),(105,177)]):
    count=[3,6,9,6,3][j]
    for i in range(count):
        t=.07+.86*(i+rand.uniform(.15,.8))/count
        direction=i%2
        if direction:lane(b,a,2.21+.38*rand.random(),t,2+j*11+i)
        else:lane(a,b,3.46+.43*rand.random(),t,2+j*11+i)
        if (i+j)%5==1 and direction==0:lane(a,b,4.36,t+.005,2+j*11+i)
export('Life',43200.,False)
save_assembly('Life','PromenadePeople.blend')
