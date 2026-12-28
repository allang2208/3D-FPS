from body import *
# Tapered relief over a local surface. The sides of each stroke sink into its base.
class Field:
    def __init__(self,yfunc,bone,title,sign):
        self.y,self.bone,self.title,self.sign=yfunc,bone,title,sign
    def place(self,p,lift):
        x,z=p.T
        return np.column_stack([x,self.sign*(np.array([self.y(a,b) for a,b in p])+lift),z])
    def stroke(self,cp,w,m=SILVER,h=None,lift=0,leaf=False,n=11,end=.065):
        if h is None:h=min(.7,w*.64)
        p=bez(cp,n);t=np.linspace(0,1,n)
        if leaf:
            amp=(np.sin(t*pi)**.72*(1.22-.43*t))*(1-end)+end
        else:amp=.94+.06*np.sin(t*pi)
        along=unit(np.gradient(p,axis=0))
        ortho=np.stack([-along[:,1],along[:,0]],1)
        # Double chamfer, folded leaf with an off-centre vein.
        cross=[(-.74,-.52),(-1.,-.14),(-.98,.18),(-.76,.49),(-.17,.86),(.015,1),(.12,.68),(.68,.43),(.94,.20),(1.,-.08),(.72,-.52)]
        if not leaf:cross=[(-.76,-.62),(-1.,-.24),(-1.,.20),(-.82,.63),(-.45,.94),(.45,.94),(.82,.63),(1.,.20),(1.,-.24),(.76,-.62)]
        ribs=[]
        for u,y in cross:
            q=p+ortho*(amp*w*u)[:,None]
            ribs.append(self.place(q,lift+h*(amp**.65)*y))
        add(self.title,self.bone,m,2,np.stack(ribs,axis=1),1.12 if m==GOLD else 1.)
    def dot(self,x,z,r,m=GOLD,lift=.4):
        y=self.sign*(self.y(x,z)+lift)
        loft(self.title,self.bone,m,2,[(y+self.sign*u*r,z,x,r*v,r*v) for u,v in
             [(-.55,.43),(-.05,.97),(.1,1),(.39,.87),(.64,.53),(.72,.15)]],12,1,axis=1)
    def sprig(self,cp,r,side=1,count=5):
        # Acanthus leaflets alternate in size along a curved spine.
        spine=bez(cp,101)
        self.stroke(cp,.28*r,SILVER,.30*r,lift=.08,n=18)
        for j,t in enumerate(np.linspace(.10,.82,count)):
            k=int(t*100);d=unit(spine[k+1]-spine[k-1]);normal=side*np.array([-d[1],d[0]])
            sc=(.84+.28*sin(t*pi))*r
            a=spine[k];b=a+d*(3.8*sc)+normal*(.7*sc);c=a+d*(4.6*sc)+normal*(4.3*sc)
            tip=a+d*(8.05*sc)+normal*(3.9*sc)
            self.stroke([a,b,c,tip],1.41*sc,SILVER,.89*sc,.10,True,10)
            self.stroke([a,b,c,tip],.139*sc,SATIN,.19*sc,.45*sc,True,8)
        self.stroke([spine[64],spine[84],spine[-1]],1.1*r,SILVER,.86*r,.1,True)
def pheasant(f):
    f.title='32 • Gold | Long tail'
    def feather(cp,w,height,base,n=12):
        f.stroke(cp,w,GOLD,height,base,True,n)
    # Swept tail with a paired outer plume
    for j in range(5):
        feather([(615,37.9),(622,36.8-j*.44),(634-j,34.9-j*1.65),(644-j*2.3,34-j*1.62)],.92-j*.058,.58,.74+j*.10,14)
    # Near/far primary feathers
    f.title='33 • Gold | Wings'
    for j in range(6):
        feather([(602+j*.49,41),(602-j*.12,47),(602+j*1.1,51),(603+j*1.53,58.25-j*.38)],1.11,.86,.47+.07*j)
    # Breast and neck
    f.title='34 • Gold | Pheasant'
    feather([(590.7,43.4),(598,43.9),(600.6,35),(619.9,37.4)],4.0,1.42,.57,20)
    feather([(590.2,43.1),(595,45.2),(599,40.3),(603.6,39.7)],2.17,1.28,.54)
    f.dot(591,43.55,2.65,GOLD,.4)
    feather([(585.4,42.33),(588.27,44.6),(590.73,43.45)],.79,.61,.46)
    f.dot(590.58,44.25,.65,OXIDE,2.15)
    f.dot(590.46,44.41,.18,SILVER,2.57)
    for k in range(8):
        x=594.6+k*1.22;z=43.5-min(k*.8,4.4)
        feather([(x,z),(x+1.2,z-2.27),(x+3.65,z-3)],.46,.26,1.65,7)
    for k in range(2):
        feather([(606+k*4,36),(607+k*4,34),(611+k*4,31)],.45,.45,.32,7)
    f.title='33 • Gold | Wings'
    for k in range(10):
        ang=(k/9)*1.24+.18
        a=np.array([604+k*.43,39.8])
        tip=np.array([606+17*sin(ang),40+18*cos(ang)])
        feather([a,a+[3.8,4.8],tip+[-3.5,-3.35],tip],1.54-k*.035,1.13,1.05+.082*k)
    for k in range(8):
        tip=[609.6+9.8*sin(.2+k*.17),41.4+10.2*cos(.2+k*.17)]
        feather([(605+k*.47,39.45),(608.9,42.4),tip],1.17,.77,2.0+.038*k,9)
    feather([(601,40.2),(606,40.3),(611,38.3),(619,37.8)],1.34,.63,2.06,11)
def make_ornaments():
    for s in [1,-1]:
        a=Field(lambda x,z:18.71,GM,'30 • Silver | Cartouche',s)
        paths=[[(560.5,43),(560.6,64),(559.6,61.65),(579,61.65)],
              [(579,61.65),(597,61.65),(618,61.8),(636,61.1)],
              [(636,61.1),(656,60.05),(658.85,46.8),(658.85,42.3)],
              [(658.85,42.3),(658.85,31.4),(650.6,24.0),(635.7,23.92)],
              [(635.7,23.92),(607,23.6),(590.9,23.6),(573,23.63)],
              [(573,23.63),(559,23.7),(560.6,23.85),(560.5,43)]]
        for cp in paths:
            a.stroke(cp,.99,SILVER,.79,.03,False,16)
            inner=[(608+(x-608)*.975,42.7+(z-42.7)*.915) for x,z in cp]
            a.stroke(inner,.215,GOLD,.31,.035,False,14)
        a.title='31 • Silver | Chased foliage'
        for ctrl,r,h,k in [
          ([(565,31),(561,53),(581,62),(580,49)],.99,1,4),
          ([(564,33),(571,45),(577,47),(586,51)],.93,1,4),
          ([(573,56),(586,61),(593,57),(600,52)],.89,-1,4),
          ([(574,28),(580,28),(585,38),(580,39)],.81,1,3),
          ([(583,31),(588,24),(598,26),(604,30)],.79,1,4),
          ([(586,28),(592,37),(594,30),(595,32)],.61,1,3),
          ([(620,56),(634,61),(646,53),(650,49)],.86,-1,5),
          ([(625,48),(634,50),(637,43),(646,45)],.83,1,4),
          ([(650,51),(663,33),(638,26),(646,39)],.81,-1,4),
          ([(646,28),(634,24),(625,26),(620,29)],.70,-1,4)]:
            a.sprig(ctrl,r,h,k)
        for x,z,r in [(578,49,2.7),(591,54,2.0),(583,35,1.9),(631,48,2.6),(648,37,2.7),(624,30,1.8)]:
            t=np.linspace(0,pi*2.05,20);l=np.linspace(r,.34,len(t))
            a.stroke(list(zip(x+np.cos(t)*l,z+np.sin(t)*l)),.44,SILVER,.47,.3,False,20)
            a.dot(x,z,.49,GOLD,.27)
        for x,z,r,pol in [(570,51,3.9,-1),(579,52,4.4,1),(592,51,4.1,-1),(586,32,3.6,1),(604,28,2,-1),(623,32,3.1,1),(636,42,4.2,-1),(647,42,4.3,1),(631,53,3.4,-1),(571,39,2.8,1)]:
            theta=np.linspace(.16,pi*2.45,22)
            for dr in (0,.58):
                radius=np.linspace(r,.44,22)+dr
                a.stroke(list(zip(x+radius*np.cos(theta),z+pol*radius*np.sin(theta))),.22 if not dr else .134,SATIN if not dr else SILVER,.19,.05,False,24)
        for x in range(578,638,2): a.dot(x,24.73,.25,SILVER,.05)
        pheasant(a)
        # Butt ornament follows the actual sloping cross sections.
        def sy(x,z):
            t=x
            for _ in range(4):
                b,c,w=stock(t)
                t=x+.095*(z-(b+c)*.5)*np.clip((t-917)/58,0,1)
            return side_y(stock,t,z,.647)-.055
        h=Field(sy,ST,'35 • Silver | Heel leaves',s)
        h.stroke([(964,22),(973,17),(970,-46),(978,-72)],.87,GOLD,.79,.1,False,30)
        h.sprig([(971,16),(971,25),(947,27),(923,26)],1.63,1,5)
        h.sprig([(969,19),(970,3),(961,-3),(972,-20)],1.85,-1,5)
        h.sprig([(968,19),(948,18),(954,1),(966,9)],1.03,1,5)
        h.sprig([(971,-28),(969,-14),(949,-18),(960,-32)],1.23,-1,5)
        h.sprig([(975,-41),(955,-63),(942,-48),(953,-41)],1.28,-1,5)
        h.sprig([(975,-6),(976,-38),(964,-49),(939,-54)],2.26,-1,6)
        h.sprig([(979,-56),(975,-63),(969,-67),(948,-62)],1.36,-1,4)
        h.sprig([(753,31),(774,20),(781,44),(804,39)],1.25,-1,6)
        h.stroke([(745,30),(780,14),(779,44),(815,38)],.63,GOLD,.58,.12,False,22)
        h.sprig([(637,62),(650,68),(669,59),(682,56)],1.06,-1,5)
        h=Field(lambda x,z:side_y(fore,x,z,.50)-.07,HG,'36 • Silver | Forend leaves',s)
        h.sprig([(337,46),(343,61),(361,63),(386,62)],1.45,-1,5)
        h.sprig([(339,46),(342,33),(358,26),(373,25.5)],1.35,1,5)
        h.sprig([(551,28),(543,43),(534,51),(514,57)],1.36,1,5)
        h.sprig([(549,43),(546,60),(536,62),(505,61)],1.12,1,5)
        h.stroke([(370,62),(404,62),(489,62),(523,62)],.51,GOLD,.45,.06,False,25)
        h.stroke([(372,24),(405,23),(492,24),(550,26)],.42,GOLD,.43,.08,False,25)
if __name__=='__main__':
    make()
    make_ornaments()
    pack()
    from refine import refine
    for p in parts:refine(p)
    export()
