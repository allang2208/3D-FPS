"""Argent. Nonfunctional game-model skins in image coordinates (x, y down, depth).
All surfaces are authored here, not projected from the supplied artwork."""
from surface import *
import surface as S
from shapely.affinity import scale as scalePoly
S.parts=parts={
'01_RECEIVER':0,'02_TRIM':0,'03_LEFT':0,'04_RIGHT':0,'05_GUARD':0,'06_TRIGGER':0,
'07_HANDLE':0,'08_CATCH':0,'09_BOLT':0,
'10_INNER':1,'11_SHROUD':1,'12_LIGHTS':1,'13_PROW':1,'14_TIP':1,'15_RAIL':1,
'16_FRONT':0,'17_REAR':0,'18_TRAY':1,
'20_GRIP':2,'21_STOCK':2,'22_PAD':2,'23_BEAM':2,'24_STOCKCAP':2}
def swatch(n,c,r,m,kind='alloy'):
    S.palette[n]=(c,r,m,kind);S.names.append(n)
swatch('silver',(165,165,161),.354,.88)
swatch('pewter',(113,111,105),.38,.83)
swatch('bright',(207,206,199),.281,.86)
swatch('shade',(91,87,81),.405,.85)
swatch('twill',(47,48,52),.324,.23,'weave')
swatch('pearlCF',(51,52,53),.36,.22,'weave')
swatch('darkCF',(32,33,35),.367,.155,'weave')
swatch('shell',(48,48,49),.39,.765)
swatch('ink',(25,25,25),.46,.45)
swatch('rubber2',(44,44,44),.52,.04,'grip')
swatch('matte',(54,54,54),.417,.68)
swatch('coal',(20,19,19),.343,.705)
swatch('opal',(209,208,191),.41,.24)
swatch('heat',(245,82,6),.24,.38,'light')
swatch('goldlit',(255,164,23),.22,.38,'light')
swatch('fire',(255,208,70),.26,.33,'light')
swatch('line',(215,112,34),.3,.73,'light')
S.palette['ember']=((65,28,15),.34,.51,'oxide')
swatch('heatLow',(51,28,17),.361,.66,'anodized')
swatch('rubberC',(25,25,26),.50,.045,'grip')
swatch('polished',(143,139,131),.23,.924)
def thin(s,ls,w,z,mat='cut',th=.15):
    panel(s,path(ls,w),z,z+th,mat,min(.045,w*.14),density=1.28)
def plate(s,points,d,z,mat,b=.4,r=.45,**kw):
    panel(s,pol(points,r),d,z,mat,b,**kw)
def recess(s,x,y,r,d,lit=False):
    def c(lo,hi,R,mat,n=32):
        cyl(s*(d+lo),s*(d+hi),R,mat,x,y,.124,'z',n,.91)
    c(-.46,.08,r*1.17,'ink');c(-.05,.31,r,'frame')
    c(.22,.43,r*.83,'tube')
    c(.37,.56,r*.59,'coal')
    c(.48,.62,r*.37,'line' if lit else 'void',6)
    thin(s,[(x-r*.46,y+r*.42),(x-r*.14,y+r*.60),(x+r*.27,y+r*.555)],.19,d+.565,'satin',.09)
def separate(n,k,bone='WPN_root'):
    start(n,k,bone)
from scipy.interpolate import CubicSpline, PchipInterpolator
# Sculpt in the concept's image frame. Surfaces below are only for the rendered game prop.
def cubic_loop(begin,segments):
    p=np.array(begin,dtype=float);pts=[p]
    for curve in segments:
        if len(curve)==2:
            p=np.array(curve,dtype=float);pts.append(p);continue
        u,v,q=np.reshape(curve,(3,2))
        n=min(22,max(8,int(np.linalg.norm(q-p)*.46)))
        for a in np.linspace(0,1,n+1)[1:]:
            b=1.-a;pts.append(b**3*p+3*a*b*b*u+3*a*a*b*v+a**3*q)
        p=q
    return sh.set_precision(Polygon(pts).buffer(0),.0005)
def round_form(shape,z0,z1,mat,radius,side=None,rim=None,depth=None,density=1.,segments=7,mode=None):
    # Continuous quarter-round rails at both rims of a curved planar panel.
    # Inner and outer loops remain separate on the open frame.
    if z0>z1:z0,z1=z1,z0
    shape=sh.set_precision(shape,.001)
    if shape.geom_type!='Polygon':
        for part in sh.get_parts(shape):
            if part.area>.01:round_form(part,z0,z1,mat,radius,side,rim,depth,density,segments,mode)
        return
    if shape.is_empty:return
    S.I={}
    b=radius
    for _ in range(20):
        rings=[shape]
        for j in range(1,segments+1):
            a=.5*pi*j/segments
            poly=shape.buffer(-b*(1-cos(a)),join_style='mitre',mitre_limit=3)
            if poly.is_empty or poly.geom_type!='Polygon' or len(poly.interiors)!=len(shape.interiors):break
            rings.append(poly)
        if len(rings)==segments+1:break
        b*=.84
    if len(rings)!=segments+1 or b<.006:
        extr('',shape,z0,z1,mat,min(.12,radius),side,rim,density=density,mode=mode or 'side')
        return
    dz=min((depth if depth is not None else b),.463*(z1-z0))
    def xf(x,y,z):return (x,y,z) if mode is None else mode(x,y,z)
    for z,dr in ((z1,1),(z0,-1)):
        ci=chart(density if z*dr>0 else density*.7)
        for j,outer in enumerate(rings):
            inner=rings[j+1] if j<segments else None
            area=outer.difference(inner) if inner else outer
            def level(step):return z-dr*dz*(1.-sin(.5*pi*step/segments))
            heights={}
            for step,part in [(j,outer),(j+1,inner)]:
                if part is not None:
                    for bd in [part.exterior,*part.interiors]:
                        for x,y in bd.coords:heights[x,y]=level(step)
            for tri in sh.get_parts(sh.constrained_delaunay_triangles(area)):
                pts=list(tri.exterior.coords)[:3]
                face([xf(x,y,heights[x,y]) for x,y in pts],pts,ci,rim if rim and j<segments*.61 else mat)
    for bd in [shape.exterior,*shape.interiors]:
        points=list(bd.coords);u=0.;ci=chart(.87*density)
        for p,q in zip(points,points[1:]):
            length=math.dist(p,q)
            if u+length>286. and u>0:u=0.;ci=chart(.87*density)
            a=z0+dz;b=z1-dz
            face([xf(*p,a),xf(*q,a),xf(*q,b),xf(*p,b)],[(u,0),(u+length,0),(u+length,b-a),(u,b-a)],ci,side or mat)
            u+=length
def curved_plate(s,shape,lo,hi,mat,radius,**kw):
    round_form(shape,lo*s,hi*s,mat,radius,**kw)

def skin_grid(loops,mats,endmat,scale=1.,projection=(1,2),capmat=None):
    # Arc-length UV along a family of smooth, closed contours of equal sample count.
    S.I={}
    a=np.asarray(loops,dtype='d');N=a.shape[1]
    distances=np.linalg.norm(a-np.roll(a,-1,axis=1),axis=2).mean(axis=0)
    vdist=np.linalg.norm(np.diff(a,axis=0),axis=2).mean(axis=1)
    v=np.r_[0.,vdist.cumsum()]
    u=np.r_[0.,distances.cumsum()]
    c=chart(scale)
    for j in range(N):
        k=(j+1)%N
        for i in range(len(a)-1):
            im=mats(i,j) if callable(mats) else mats
            face([a[i,j],a[i,k],a[i+1,k],a[i+1,j]],[(u[j],v[i]),(u[j+1],v[i]),(u[j+1],v[i+1]),(u[j],v[i+1])],c,im)
    for edge in (0,-1):
        center=a[edge].mean(0);ci=chart(scale*.73)
        for j in range(N):
            q=[center,a[edge,j],a[edge,(j+1)%N]]
            face(q,[(p[projection[0]],p[projection[1]]) for p in q],ci,endmat if edge==0 or not capmat else capmat)

# Receiver silhouette, solid game panels with distinct left/right dress.
separate('01_RECEIVER','01  /  Core')
outline=[(576,271),(791,271),(802,264),(836,264),(842,269),(852,282),(869,286),(857,322),(848,324),(837,329),(828,342),(825,351),(778,351),(761,352),(717,352),(706,357),(693,357),(686,347),(590,347),(577,338)]
extr('',pol(outline,1.42),-19.8,19.8,'shell',1.42,'shell','frame')
block(575.2,271.5,800,299.4,21,'jet',.96,.67)
for s in [1,-1]:
 # Window arch and lower dark belly
 plate(s,[(577,312),(695,314),(702,321),(715,321),(726,307),(835,308),(829,322),(822,337),(790,351),(713,351),(705,356),(694,356),(687,345),(587,345),(577,336)],19.65,21.13,'ink',.52,1.3)
 plate(s,[(711,349.8),(724.2,320.7),(728,318),(830,318),(820,339),(816,349.8)],20.82,22.8,'shell',.54,1.5,rim='frame')
 plate(s,[(580,319),(683,319),(703,348),(694,354),(686,344),(589,344),(578,338)],20.94,22,'jet',.4,1.3)
 plate(s,[(583,323),(679.5,323),(689,341.8),(588,341.8),(581,337)],21.98,23.3,'matte',.54,.99,rim='frame')
 plate(s,[(588,342.25),(688,342.25),(689,345.8),(590,345.8)],21.,23.1,'shade',.35,.32)
 block(599,346.3,683,348.7,17.4,'ink',.41,.5) if s==1 else None
 # Upper brow
 plate(s,[(576,272),(794,272),(808,261),(819,261),(819,291),(576,291)],19.,22.7,'shell',.5,.6,rim='frame')
 plate(s,[(580,288),(800.7,288),(815.4,311),(723,311),(710,320),(688,319),(580,312)],21.5,22.41,'twill',.31,.89)
 plate(s,[(717,315),(724,306),(823.8,306),(823,320.3),(729,320.3),(715.3,347),(710,350),(705,348)],21.71,22.67,'darkCF',.35,.85)
 plate(s,[(578.7,286.7),(792,286.7),(792,299.1),(577,299.1)],22.12,23.7,'pearlCF',.43,.31,side='ink',rim='matte')
 thin(s,[(579,286.05),(793,286.05)],.36,22.69,'satin')
 thin(s,[(731.8,320.96),(813,320.96)],.41,22.75,'ink')
 panel(s,rect(726.3,277.7,786.4,284.0,2.92),22.4,23.23,'ink',.42,rim='frame')
 panel(s,rect(727.6,278.55,783.7,282.81,1.82),23.19,23.44,'void',.06)
 for j in range(14):
    panel(s,rect(741.25+j*2.7,279.29,743.45+j*2.7,281.63,.36),23.4,23.53,'line' if j>2 else 'heatLow',.036)
 panel(s,rect(730,279.3,737.4,281.52,.42),23.44,23.65,'tube',.08)
 recess(s,586,333.2,6.68,23.22)
 thin(s,[(713,349.28),(773,349.28)],.5,22.86,'frame')
 thin(s,[(785,323.81),(811.6,323.81)],.34,22.77,'ink')
 for k in range(5):
  thin(s,[(746+2.02*k,333.65),(746+2.02*k,334.45)],.42,22.74,'frame')
 for j,(x,y) in enumerate([(750,339.2),(766.3,339.2),(766.3,329.4),(778.2,326.8),(803.6,329.5)]):
    recess(s,x,y,1.35 if j<=1 else .93,22.7)
 for x in (813.8,817.65):
    cyl(s*22.65,s*23.16,1.25,'goldlit',x,326.64,.12,'z',24,1.13)
 cyl(s*22.33,s*22.96,1.46,'goldlit',787.9,302.53,.23,'z',22)
done()
separate('02_TRIM','02  /  Tail yoke')
for s in [1,-1]:
 q=pol([(822,264.24),(838.8,264.24),(842.8,266.5),(850.9,281),(855.8,283.9),(871.1,284.43),(854.2,321.91),(838.2,322.97),(829.5,328.7),(812.8,350.22),(809.9,350.22),(824.6,319.8),(834.44,305.4),(834.44,289.3)],1.12)
 curved_plate(s,q,19.24,24.,'pewter',1.39,depth=2.17,side='shade',rim='silver')
 plate(s,[(822.9,265.2),(839.76,265.2),(849.7,282.5),(866.2,286.48),(860.5,297.52),(831,297.52)],23.51,24.7,'silver',.41,1,rim='bright')
 plate(s,[(830.62,298.6),(860.65,298.6),(854.89,311.9),(830.2,311.9)],23.55,24.43,'shade',.22,.62)
 curved_plate(s,cubic_loop((830.4,311.6),[(856.,311.6),(853.6,322.13),(840.51,323.23,833.53,329.87,825.3,350.53),(811.22,350.53)]),19.77,24.56,'pewter',1.91,depth=2.18,rim='shade')
 for x,y in [(835.5,277.4),(844.3,304.2)]:recess(s,x,y,3.91,24.7)
 plate(s,[(786.9,267),(805,255),(814,254.4),(824.6,266.8),(834.4,293.4),(834.4,310.75),(799.43,310.75),(792.8,287)],22.5,25.3,'frame',.57,1.24,rim='satin',side='jet')
 plate(s,[(791,266),(805,256.2),(813,256.2),(820.7,266.84),(828.4,287.1),(801,287.1),(797,272.2)],25.1,25.85,'jet',.41,.8)
 panel(s,rect(798,287.55,830.4,309.85,.94),24.8,26.3,'twill',.54)
 for k in range(3):
    panel(s,rect(806.8,298.4+k*3.8,830,300.5+k*3.8,.73),26.13,26.54,'frame' if k==2 else 'ink',.11)
 for y in (274.9,279.3):
    plate(s,[(808,y),(818,y),(819,y+2.4),(809,y+2.4)],25.74,26.22,'void',.1)
 thin(s,[(793,263.37),(793,285.2),(799.4,303.11),(805.32,318.3)],.85,26.4,'ink')
done()
separate('03_LEFT','03  /  Near control panel')
curved_plate(1,rect(630.5,285.2,690.,316.41,3.13),21.6,24.25,'ink',1.14,depth=1.07)
plate(1,[(632,294),(636,286),(684,286),(689,293.4),(689,314.4),(632,314.4)],24.,26.2,'matte',.71,1.6,rim='satin')
panel(1,rect(632,292.2,688.8,293.16,.25),26.2,26.5,'ink',.04)
panel(1,rect(636,305.4,686.8,313.4,.66),26.15,26.41,'shell',.09)
for x in (644.3,671.1):recess(1,x,297.45,3.1,26.16)
tag('Q191    /    SILVER ARC    /    SECTION  07   •   ARGENT',652,280.23,110,1,3.94,22.72)
tag('QZ   |   ARGENT   SERIES',629,330.1,58,1,4.2,23.27)
tag('TITANIUM   /   CF   •   EMBER',633,336.15,66,1,4.3,23.27)
# Thin selector paddle on the near side.
cyl(22.5,24,8.3,'cut',783.6,333.66,.33,'z',44)
panel(1,pol([(780,328.3),(788,330.05),(806.3,330.53),(806.3,336.4),(786.3,336.8),(781,338.7)],1.18),23.9,26,'frame',.68)
cyl(25.6,27.31,6.71,'matte',783.5,333.5,.35,'z',40)
thin(1,[(781.1,331.2),(785.5,335.1)],.83,27.32,'ink')
for i in range(7):thin(1,[(794.21+1.58*i,331.4),(794.21+1.58*i,335.4)],.28,26.07,'tube')
done()

separate('04_RIGHT','04  /  Far inset')
s=-1
panel(s,rect(595.1,283.6,704.5,338.7,6.7),21.9,23.96,'jet',.62,rim='satin')
panel(s,rect(596.68,285.4,702.9,312.55,5.22),23.4,24.75,'void',.62,rim='edge')
plate(s,[(596,310.4),(703,310.4),(703,329.5),(697.2,333.25),(596,333.25)],23.76,25.21,'frame',.43,2.34,rim='satin')
for x in (598.2,655.9):
 panel(s,rect(x,311.9,x+44.16,328.6,3.75),25.15,25.96,'ink',.27,rim='flute')
 panel(s,rect(x+1.52,313.56,x+42.62,327.3,2.5),25.85,26.19,'matte',.18,rim='shade')
for x in (592,597,603,681,695,700):
 cyl(x,x+4.19,3.38,'ti',308.3,-27,.35,'x',26)
cyl(588,709,1.95,'steel' if 'steel' in S.names else 'edge',308.3,-28.3,.21,'x',36)
for x in (586.4,704.1):cyl(x,x+4.44,2.8,'ti',308.3,-28.3,.3,'x',36)
panel(s,rect(642.48,312.,652.55,329.9,2.56),25,27.11,'satin',.3)
thin(-1,[(647.1,316),(647.1,323.2)],2.93,27.1,'ink')
recess(-1,697.8,342,3.9,23.44)
panel(-1,rect(690,330,702.9,349,3.4),21.2,23.4,'frame',.67,rim='satin')
panel(-1,rect(706.6,322,728.6,334,4.84),22.9,24.62,'ink',.58,rim='edge')
panel(-1,rect(709.3,324.5,726,332.31,3.28),24.4,25.1,'frame',.36)
recess(-1,782.6,332.15,6.85,22.72)
tag('CARBON  SERIES    191      /     Q-07',638.22,279.91,81,-1,3.56,22.7)
done()
start('09_BOLT','09  /  Satin window insert','WPN_bolt')
cyl(599,699,6.08,'ti',296.68,-24.17,.76,'x',52)
cyl(643,655.82,7.3,'satin',297.86,-23.9,.5,'x',44)
for x in [663,671.2,681.6]:recess(-1,x,296.67,1.32,30.23)
thin(-1,[(663.,298.44),(693,298.44)],1.7,30.25,'cut')
panel(-1,rect(600,292,640,300,2.88),28.64,30.3,'frame',.44)
done()
start('07_HANDLE','07  /  Offset graphite trim','WPN_ChargingHandle')
plate(-1,[(707.3,283.82),(720.2,284),(728.44,293.69),(728,310.6),(718.68,311.49),(708.2,304.4)],22.31,30.2,'jet',.74,1.59)
panel(-1,rect(725,293,830.9,309.9,5.49),22.3,26.85,'darkCF',.59)
panel(-1,rect(732.2,295.1,825.8,308.06,5.2),26.3,27.26,'void',.41)
curved_plate(-1,rect(742.9,295.1,816.43,308.45,5.85),23.98,27.86,'twill',1.88,depth=1.69)
# The swept external thumb pad is visible in the supplied deck view.
spin([(0,5.4),(1.12,6.2),(7.2,6.2),(8.2,5.55),(29.8,6.6),(37.78,7.6),(38.58,7.83),(42.05,7.83),(43.13,6.95)],
 axis=lambda x,y,z:(778.6+.916*x-.402*z,300.9+y,-25.1-.402*x-.916*z),mat='tube',n=48,sides=['ink','jet','frame','twill','twill','edge','frame','matte'])
for k in (7,33.3,36,38.7):
 spin([(k,6.75 if k<29 else 7.84),(k+.55,6.94 if k<29 else 8.1),(k+.97,6.88 if k<29 else 7.96)],axis=lambda x,y,z:(778.6+.916*x-.402*z,300.9+y,-25.1-.402*x-.916*z),mat='frame')
done()
start('08_CATCH','08  /  Ribbed key','WPN_BoltCatch')
panel(1,rect(693.48,301.7,710,340.5,6),22,24,'ink',.71)
panel(1,rect(695.69,304.62,707.5,319.86,4.82),23.95,27.52,'ti',.48)
for i in range(5):thin(1,[(696.5,308.+i*2.1),(706.93,308.+i*2.1)],.65,27.52,'ink',.31)
panel(1,rect(699,316,704,336.83,1.39),24,26.75,'satin',.31)
for x in (689.02,705.6):panel(1,rect(x,321.05,x+9.54,330.9,1.49),22.46,26.1,'frame',.55,rim='ti')
done()
start('05_GUARD','05  /  Lower frame')
guard=pol([(682,342),(715,347),(779,347),(786,358),(784.8,388),(774.8,388.3),(750.2,393.3),(714.6,388.6),(707.5,385.55),(696,356),(688,355.8)],1.81)
hole=pol([(704,358),(714,351),(761,351),(770.3,355.3),(771.6,381.5),(752.3,389.3),(741.1,389.75),(717.3,386.1),(711.94,382.62)],4.)
extr('',guard.difference(hole),-11.4,11.4,'shell',.91,'ink','frame')
extr('',pol([(686.64,348),(692.8,348.3),(710.1,400.1),(706.6,400.69),(701.82,390.1)],.47),-5.4,5.4,'jet',.38,rim='frame')
for s in [-1,1]:
 thin(s,[(696.7,370),(702.24,370)],.96,5.34,'pewter')
 thin(s,[(703.65,388.3),(707.32,388.3)],.58,5.35,'frame')
done()
start('06_TRIGGER','06  /  Curved display tab','WPN_Trigger')
extr('',pol([(738.88,347),(754.27,347),(753.4,357.2),(751.1,368.9),(747.15,377.15),(741.13,383.08),(743.73,374.05),(744,364.4),(742.2,355)],.74),-4.11,4.11,'jet',.65,'frame','ti')
for s in [-1,1]:thin(s,[(749.6,353.8),(749.6,361.9),(747.3,372.2),(743.34,380.78)],.66,4.1,'satin')
done()

# Rolled decorative lamellae, with a broad brushing plane and a soft leading elbow.
# Each amber insert is still an independent, separately selectable mesh.
def ring(x,kind='front'):
    # Guide stations picked from the top and side illustrations.
    guide=np.array([
      [275.17,0.,34.21,55.94],[275.20,9.65,34.18,55.89],
      [275.55,13.07,33.54,55.54],[276.8,16.01,31.64,54.13],
      [281.7,20.94,25.12,48.62],[289.02,27.36,15.35,40.13],
      [294.4,30.64,8.23,33.84],[297.88,32.32,4.13,30.98],
      [301.4,33.36,1.64,29.19],[305.67,33.76,.61,28.68],
      [309.56,33.61,1.31,29.06],[313.68,32.82,4.04,31.21],
      [317.6,31.31,7.85,35.41],[324.5,27.66,15.54,42.14],
      [333.94,20.34,26.84,50.65],[337.01,16.06,30.43,53.57],
      [338.22,11.01,31.31,54.24],[338.45,0.,31.38,54.29]])
    t=np.r_[0,np.linalg.norm(np.diff(guide[:,:2],axis=0),axis=1).cumsum()]
    ab=np.vstack([guide,np.column_stack([guide[-2:0:-1,0],-guide[-2:0:-1,1],guide[-2:0:-1,2:]]),guide[:1]])
    ts=np.r_[t,2*t[-1]-t[-2::-1]]
    curve=CubicSpline(ts,ab,bc_type='periodic')
    val=curve(np.arange(128)*2.*t[-1]/128.)
    col=2 if kind=='front' else 3
    return np.column_stack((x+val[:,col],val[:,:2]))
def band(left,right,mat,upper=True,rim=0.,mult=1,shift=0):
    centre=np.array([0.,306.5,0.])
    def rail(edge,f,delta):
        q=centre+(np.asarray(edge)-centre)*[1.,mult*f,mult*f]
        q[:,0]+=shift+delta
        return q
    main=mult==1
    radius=1.76 if main else .31
    rounds=8 if main else 3
    def rounded(edge,sign,b):
        return [rail(edge,1.-b*(1.-sin(theta))/30.,sign*b*cos(theta)) for theta in np.linspace(0.,.5*pi,rounds+1)]
    rims=rounded(left,-1,radius)+rounded(right,1,radius)[::-1]
    def palette(i,j):
        Y,Z=left[j][1:]
        if main:
            if i in (0,1,2*rounds-1,2*rounds):return 'shade'
            if i in (3,4,2*rounds-3,2*rounds-4):return 'polished'
            if abs(Z)<11:return 'jet'
            if Y<298.9:return 'silver'
            if Y<311.1:return 'pewter'
            return 'shade'
        if isinstance(mat,str):return mat
        if abs(Z)<12:return 'ink'
        if 301.8<Y<310.6:return 'goldlit' if mult>.92 else 'heat'
        if 299.1<Y<313.:return 'heat'
        return 'heatLow'
    # Segment unwrap uses arc coordinates rather than a stack of planar slices.
    # Keep the chevron shear in UV to respect the horizontal brushing direction.
    S.I={}
    loops=np.asarray(rims); N=len(left);M=len(rims)
    sr=rail(left,1,0); st=rail(right,1,0)
    arclen=np.linalg.norm(np.roll(sr[:,1:],-1,axis=0)-sr[:,1:],axis=1)
    u=np.r_[0.,arclen.cumsum()]
    c=chart(1.32 if main else .95)
    v=np.r_[0,np.linalg.norm(np.diff(loops[:rounds+1],axis=0),axis=2).mean(1).cumsum()]
    def xy(i,j):
        idx=j%N
        if i<=rounds:x=sr[idx,0]+v[i]-v[-1]
        else:x=st[idx,0]+v[-1]-v[M-1-i]
        return u[j],x
    for i in range(M-1):
        for j in range(N):
            c1=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
            face([loops[r,k%N] for r,k in c1],[xy(r,k) for r,k in c1],c,palette(i,j))
    for edge in (0,-1):
        center=loops[edge].mean(0);ci=chart(.65 if main else .49)
        for j in range(N):
            pts=[center,loops[edge,j],loops[edge,(j+1)%N]]
            face(pts,[(p[1],p[2]) for p in pts],ci,'cut' if not main else 'frame')

def score_blade(x,s):
    from scipy.interpolate import PchipInterpolator
    contour=ring(x)[:65,1:]
    profile=PchipInterpolator(contour[13:44,0],contour[13:44,1])
    def project(u,v,d):return u,v,s*(float(profile(v))+d)
    extr('',pol([(x+20.24,295.03),(x+39.24,291.38),(x+37.36,292.63),(x+20.29,295.52)],.083),-.24,.114,'cut',.045,mode=project,density=1.15)

separate('10_INNER','10  /  Black spine')
cyl(146,592,9.3,'tube',305.25,0,.7,'x',64)
cyl(197,575.7,18.24,'carbon',305.94,0,.61,'x',64)
block(212,283,576,326,15.4,'jet',.93,2.11)
block(273.44,275.31,587,285.9,12.46,'ink',.7,.51)
for s in (-1,1):
 plate(s,[(278,297),(304,280),(549,280),(577,293),(579,317),(555,331),(311,331),(275,314)],9.5,13.1,'darkCF',.71)
for k in range(7):
 x=274.3+k*34.45
 band(ring(x),ring(x,'back'),'ink',mult=.847,shift=2)
done()
for number in range(7):
 x=274.3+number*34.45
 separate('11_SHROUD',f'11.{number+1}  /  Argent lamella')
 mat=['polished','silver','pewter','pewter','shade','frame','jet','frame','shade','pewter','pewter','silver','polished','jet']
 band(ring(x),ring(x,'back'),mat)
 for s in (1,-1):
  score_blade(x,s)
 done()
 # Each inset wraps the top edge; brighter at the centre plane.
 x+=.1
 separate('12_LIGHTS',f'12.{number+1}  /  Amber light cell')
 A=ring(x,'back');B=ring(x+34.45)
 def lerp(t):return [tuple(np.array(a)*(1-t)+np.array(b)*t) for a,b in zip(A,B)]
 band(lerp(-.66),lerp(1.53),'coal',mult=.885)
 band(lerp(-.16),lerp(1.12),['heatLow','heatLow','orange','heat','heatLow','heatLow','cut','heatLow','heatLow','heat','orange','heatLow','heatLow','cut'],mult=.902)
 band(lerp(.138),lerp(.917),['ember','heatLow','heat','goldlit','heatLow','heatLow','cut','heatLow','heatLow','goldlit','heat','heatLow','ember','cut'],mult=.911)
 for s in [-1,1]:
  panel(s,rect(x+29.17,301.25,x+34.35,310.72,2.52),29.5,30.24,'heat',.24,rim='heat')
  panel(s,rect(x+29.22,303.44,x+34.49,308.54,1.86),30.22,30.56,'goldlit',.11)
  thin(s,[(x+29.55,305.96),(x+34,305.96)],.92,30.54,'fire',.084)
 done()

separate('11_SHROUD','11.8  /  Return flange')
# Tail of the silver armour turns into a recessed V and frames two inset bolts.
for s in (-1,1):
 plate(s,[(515.9,299.8),(548.4,275.5),(587.91,275.5),(588.3,280.3),(577.8,289.9),(566.6,293.7),(566.6,318.74),(578.4,323.7),(578.4,336.6),(547.1,336.6),(516,312.)],9.33,12.6,'jet',.51,1.04)
 def blade(x,y,k):
  def ramp(t):return (t+math.sqrt(t*t+20.25))*.5
  return x,y,s*(k-ramp(299.1-y)*.711-ramp(y-311.12)*.684)
 flange=cubic_loop((516.38,304.95),[
  (516.43,300.95,519.91,298.05,523.6,295.24),(547.58,276.64),
  (550.,274.99,551.45,275.3,554.81,275.3),(585.49,275.3),(589.15,275.31,589.2,279.11,586.57,281.95),
  (575.7,293.2),(571.31,296.5,560.49,298.54,548.9,302.44),
  (545.15,303.92,545.43,308.41,549.54,309.63),(568.13,317.1),
  (576.5,320.53,578.23,329.8,577.62,334.84),(577.34,337.39,575.74,337.86,573.55,337.84),
  (551.08,337.84),(548.,337.72,546.52,336.61,544.6,334.87),
  (522.07,316.32),(516.9,311.72,516.22,310.71,516.38,304.95)])
 round_form(flange,25.86,33.08,'pewter',1.07,side='jet',rim='polished',mode=blade,density=1.23)
 upPlate=cubic_loop((518.9,299.34),[(525.4,293.69),(547.77,276.89),(549.44,275.66,551.88,275.73,554.44,275.73),(585.22,275.73),(588.66,275.73,588.17,279.49,585.66,282.1),(575.67,292.88),(572.21,295.53,564.95,296.41,555.05,299.34)])
 round_form(upPlate,32.39,33.47,'silver',.44,depth=.33,mode=blade,rim='bright')
 lowPlate=cubic_loop((520.3,312.1),[(554.48,312.1),(567.4,317.47),(575.4,321,577.4,330.73,576.7,334.44),(576.35,336.73,575.13,337.14,573.11,337.14),(550.92,337.14),(548.15,337.,546.3,335.53,544.74,334.07)])
 round_form(lowPlate,32.31,33.44,'shade',.43,depth=.35,mode=blade,rim='pewter')
 plate(s,[(544.33,303.05),(568.6,295.16),(569,317.74),(544.5,309.72)],12.,19.17,'jet',.32,.79,side='cut',rim='tube')
 for x,y,a,dep in [(563.,284.6,.606,22.71),(562.8,327.12,-.578,22.26)]:
  # Small sockets follow the slanted surface, without projected circles.
  def loc(v,u,z):return x+u,y+z*cos(a)-v*sin(a),s*(dep+z*sin(a)+v*cos(a))
  for base,top,r,M in [(-1.2,1.1,4.65,'cut'),(.99,1.42,4.12,'shade'),(1.41,1.63,3.2,'ink'),(1.56,1.87,2.48,'frame')]:
   spin([(base,r*.94),(top,r)],axis=loc,mat=M,n=28)
  spin([(1.7,1.32),(1.98,1.26)],axis=loc,mat='void',n=6)
done()

separate('13_PROW','13.0  /  Prow shadow')
# Dark diamond at the nose behind two opposed, multifaceted hard-surface fins.
extr('',pol([(192,298),(237,285),(294,274),(321,274),(300,294),(275,305),(301,319),(323,337),(282,338),(210,316),(193,310)],.76),-15.4,15.4,'coal',.7,rim='frame')
for s in (-1,1):
 plate(s,[(202,300.4),(264,292.2),(273,305.5),(266,317.8),(202,310.3)],15.18,22.17,'jet',.4,.43,rim='frame')
 plate(s,[(204,305.26),(261,300.1),(264,310.11),(204,307.16)],21.6,23.54,'shade',.32,.32)
 thin(s,[(218.7,305.9),(241.66,305.9)],1.88,23.51,'void')
 for j in range(4):thin(s,[(231+j*1.83,305.5),(231+j*1.83,306.34)],.58,23.64,'matte')
done()
def nose(up):
    data=np.load(WK/('panel'+('13.1' if up else '13.2')+'.npz'))
    points=data['p'];faces=data['f'];uv=data['uv']
    # Keep each Blender unwrap island aligned and give it the same texel budget per
    # unit of surface as the silver plates. The reference image is not a texture.
    owner=list(range(len(faces)));refs={}
    def root(i):
        while owner[i]!=i:
            owner[i]=owner[owner[i]]
            i=owner[i]
        return i
    for i,f in enumerate(faces):
        for j,k in enumerate(f):
            ix=k,tuple(uv[i,j])
            if ix in refs:owner[root(i)]=root(refs[ix])
            else:refs[ix]=i
    ids=np.array([root(i) for i in range(len(faces))])
    S.I={}
    for ident in np.unique(ids):
        idx=np.flatnonzero(ids==ident)
        vectors=points[faces[idx]]
        area3=np.linalg.norm(np.cross(vectors[:,1]-vectors[:,0],vectors[:,2]-vectors[:,0]),axis=1).sum()
        area2=np.abs(np.linalg.det(uv[idx,1:]-uv[idx,:1])).sum()
        sz=math.sqrt(area3/area2)
        ci=chart(1.22)
        for i in idx:face(points[faces[i]],uv[i]*sz,ci,S.names[data['m'][i]])
    # Recessed fine line along the central triangulation, terminating under the shoulder.
    for s in [-1,1]:
        p=np.array([262.95,294.31 if up else 318.21,28.86*s])
        q=np.array([236.72,275.03 if up else 337.57,21.18*s])
        along=q-p;length=np.linalg.norm(along);along/=length
        lateral=np.cross(along,[0,0,s]);lateral/=np.linalg.norm(lateral);N=np.cross(lateral,along)
        def seamaxis(u,v,z):return p+along*u+lateral*v+N*(z+.06)
        spin([(1.3,.11),(length*.52,.19),(length*.89,.41),(length-.52,.21)],axis=seamaxis,n=14,mat='ink')
for num,up in enumerate((True,False)):
 separate('13_PROW',f'13.{1+num}  /  '+('Upper spear' if up else 'Lower spear'))
 nose(up)
 done()

separate('14_TIP','14.1  /  Split shadow cap')
cyl(146.36,161.6,11.25,'tube',305.5,0,.71,'x',56)
for a,b,r,m in [(156.44,160.51,11.52,'edge'),(147.31,155.35,13,'tube'),(146.2,148.6,11.81,'jet'),(141.14,147.5,10.84,'frame'),(139.8,144.49,11.58,'blued'),(132,140.93,12.23,'frame')]:
 cyl(a,b,r,m,305.5,0,.46,'x',56)
for s in [1,-1]:
 def lip(x,y,z):return x,y,s*z
 panel(s,rect(92.04,301.33,130.26,309.7,3.36),6.42,11.1,'tube',.51,rim='frame')
for dr in [1,-1]:
 def shift(x,y):return (x,305.52+dr*(y-305.52))
 shape=pol([shift(x,y) for x,y in [(76.82,294.12),(78.43,293.1),(132.64,293.1),(138.23,296.86),(139.51,301.87),(79.34,301.87),(76.7,298.25)]],.48)
 stripes=[pol([shift(x,y) for x,y in [(i,294.15),(i+6.6,294.15),(i+11.84,299.15),(i+5.,299.15)]],.32) for i in (91.,101.42,111.87)]
 extr('',cuts(shape,stripes),-12.25,12.25,'frame',.62,'blued','satin')
 for q in stripes:extr('',q.buffer(.13),-10.5,10.5,'ink',.2)
 for u in (101,111,121):
  extr('',pol([(u,-10.61),(u+4.1,-10.6),(u-1.14,-4.32),(u-5.42,-4.32)],.41),-305.52+dr*12.43,-305.52+dr*12.69,'cut',.08,mode='top')
cyl(91.7,138.2,6,'ink',305.5,0,.44)
done()
separate('15_RAIL','15  /  Segmented top ridge')
extr('',pol([(333,268),(791,268),(791,275.26),(331,275.26)],.5),-13.9,13.9,'jet',.58,'frame','tube')
for i in range(35):
 x=351.93+12.61*i
 extr('',pol([(x-3.6,264),(x-3.,263.26),(x+3.15,263.26),(x+3.89,264.51),(x+3.89,268.76),(x-3.6,268.76)],.29),-11.7,11.7,'matte',.37,'frame','satin',density=.97)
thin(1,[(364,267.91),(784,267.91)],.28,13.8,'satin')
done()
separate('15_RAIL','15.1  /  Rear crown seat')
# Chamfered outline of the deck bridges the gap behind the paired lugs.
block(813.55,262.77,822.18,270,11.34,'jet',.64,.65)
for x in [348.2,360.3,805.7,814.2]:
 for side in [-1,1]:
  cyl(13.1*side,16.18*side,2.86,'tube',x,259,.23,'z',28)
done()
separate('18_TRAY','18  /  Shadow undertray')
block(314,321,570,335.49,10.25,'ink',.52,.52)
for j in range(15):block(336+14.73*j,333.4,344.37+14.73*j,338.22,10.16,'jet',.51,.51)
done()
def sight(front):
 x=354 if front else 810
 start('16_FRONT' if front else '17_REAR',('16  /  Front crown' if front else '17  /  Rear crown'),'WPN_FrontSight' if front else 'WPN_RearSight')
 base=pol([(x-18,269.91),(x-15,256.61),(x,252.8),(x+10,256.8),(x+13,270)],1.26) if front else pol([(x-21,265.34),(x-12,255),(x,251.91),(x+8,253),(x+10.8,269.77),(x-21,269.77)],.8)
 extr('',base,-15.68,15.68,'jet',.73,'frame','blued')
 for s in [1,-1]:
  recess(s,x,262 if front else 258.9,4.6,15.64)
  thin(s,[(x-13,260),(x-13,267)],.45,15.73,'satin')
 if front:
  def hoop(x,y,z):return (z,y,x)
  extr('',circ(0,241.7,14.2,14).difference(circ(0,241.7,10.81,14)),350.1,364.9,'frame',.63,'jet','ti',mode=hoop)
  block(354,239.8,357.62,257.,1.92,'frame',.34)
  block(350,252.,365,256.62,11.62,'tube',.53)
 else:
  block(806.5,241.71,813.5,256.4,6.09,'tube',.33,.41)
  extr('',circ(0,236.01,7.55,12).difference(circ(0,236.01,4.02,12)),808.21,812.45,'blued',.45,rim='satin',mode=lambda x,y,z:(z,y,x))
  block(806.7,246,813.1,247.31,6.7,'ti',.24)
 done()
sight(True);sight(False)


# A sculpted waisted shell, including the channels where the raised
# panels sit. Every rib is evaluated on the same curved surface.
separate('20_GRIP','20.1  /  Palm shell')
keys=np.array([
 [0,778,349.45,828.15,349.6,15.1,3.25],
 [3,777.43,352,827.15,351.8,15.52,3.31],
 [11,777.64,360.21,825.71,357.83,15.24,3.08],
 [20,777.5,368.1,825.94,364.91,14.14,2.67],
 [27,777.83,376.62,827.78,371.84,13.32,2.39],
 [33,780.38,382.83,830.8,377.49,13.94,2.42],
 [38,785.68,386.41,834.2,382.36,15.26,2.65],
 [44,789.57,392.87,837.3,387.94,16.52,2.82],
 [55,793.58,403.46,843.77,398.78,17.62,2.86],
 [74,800.17,422.5,854.19,415.51,18.42,2.75],
 [94,807.48,441.82,863.92,431.38,18.18,2.68],
 [110,813.99,458.04,872.39,445.86,17.56,2.82],
 [116,816.94,465.53,875.66,451.42,17.43,2.92],
 [120,817.8,470.02,877.79,455.0,17.24,2.9],
 [124,816.52,474.68,878.5,457.65,16.85,3.17],
 [126,817.47,478.06,876.1,459.07,15.11,3.08],
 [127.2,821.1,479.51,873.05,459.65,13.4,3.0]])
palmSpline=PchipInterpolator(keys[:,0],keys[:,1:])
def gripPoint(t,u,side,extra=0):
    x0,y0,x1,y1,d,exp=palmSpline(t)
    shape=max(0.,1.-abs(u*2.-1.)**exp)**(1./exp)
    # ridge of the upper transition, eased out before the inlay
    swell=1.09*math.exp(-((t-33.4-6.8*(u-.5))/4.3)**2)
    return (x0+u*(x1-x0),y0+u*(y1-y0),side*((d+swell)*shape+extra))
def superval(v,a):return np.sign(v)*np.abs(v)**a
def palm_ring(t,extra=0):
    x0,y0,x1,y1,d,e=palmSpline(t)
    q=np.arange(96)*tau/96
    u=superval(np.cos(q),2./e)
    h=superval(np.sin(q),2./e)
    swell=1.09*np.exp(-((t-33.4-3.4*u)/4.3)**2)
    return np.stack([(x1+x0)*.5+u*((x1-x0)*.5+extra),(y1+y0)*.5+u*(y1-y0)*.5,h*(d+swell+extra)],1)
tt=np.unique(np.r_[np.linspace(0,127.2,114),keys[:,0]])
def palmMat(i,j):
    value=(tt[i]+tt[i+1])*.5
    if value>119.3:return 'rubberC'
    if value<=1.3:return 'ink'
    if value<32.:return 'rubber2'
    return 'handle'
skin_grid([palm_ring(t) for t in tt],palmMat,'ink',1.34,(0,2))

def relief_patch(s,lo,hi,lower,upper,r0,r1,rad,lift,mat,edge,nd=8,nt=12,bend=0,den=1.14):
    # Recessed-looking decorative relief. Rounded footprint and rolled rectangular perimeter.
    S.I={}
    border=min(rad,.42*(hi-lo),.42*min(upper-lower,upper+r1-lower-r0))
    def coords(u,v,z):
        k=(v-lo)/(hi-lo)
        x=lower+r0*k
        w=upper+(r1*k)-x
        return gripPoint(v,(x+u*w+bend*k*(1-k)*4)/60.,s,z)
    def domain(u,v,step):
        # Shrink the ends of each row along an analytic circular corner.
        dv=min(v-lo,hi-v)
        inset=border-math.sqrt(max(.0,border**2-min(border,max(0,border-dv))**2))
        q=(v-lo)/(hi-lo)
        thick=upper-lower+(r1-r0)*q
        return (inset+step+(thick-2*(inset+step))*u)/thick
    knots=np.unique(np.round(np.r_[np.linspace(lo+border,hi-border,nt+1),lo+border*(1.-np.cos(np.linspace(0,pi/2,7))),hi-border*(1.-np.cos(np.linspace(0,pi/2,7)))],6))
    # Simpler perimeter with two flush boundaries, no floating plates at either edge.
    N=nd; M=len(knots)-1
    def sample(i,j,outer):
        t=knots[j]
        r=domain(i/N,t,0.)
        f=(t-lo)/(hi-lo)
        z=(lift+.12*sin(pi*i/N)*sin(pi*f)) if outer else lift-.67
        return coords(r,t,z),(lower+f*r0+r*(upper-lower+f*(r1-r0)),t)
    for outer in (False,True):
        idx=chart(den if outer else den*.55)
        for j in range(M):
            for i in range(N):
                vals=[sample(x,y,outer) for x,y in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]]
                face([x[0] for x in vals],[x[1] for x in vals],idx,mat if outer else edge)
    per=[(i,0) for i in range(N)]+[(N,j) for j in range(M)]+[(i,M) for i in range(N,0,-1)]+[(0,j) for j in range(M,0,-1)]
    ci=chart(den*.83);d=0
    for (i,j),(k,l) in zip(per,per[1:]+per[:1]):
        a,b=sample(i,j,True)[0],sample(k,l,True)[0]
        c,e=sample(k,l,False)[0],sample(i,j,False)[0]
        v=d+math.dist(a,b)
        face([a,b,c,e],[(d,.67),(v,.67),(v,0),(d,0)],ci,edge)
        d=v
for s in [1,-1]:
    relief_patch(s,38.8,111.3,15.1,45.8,-2.7,1.87,5.34,.24,'ink','rubberC',20,38,-1.)
    relief_patch(s,40.2,109.72,16.41,44.39,-2.51,2.1,4.28,.52,'rubber2','jet',20,38,-1.)
    # Rear soft flare and the inset amber accent.
    relief_patch(s,116.6,124.8,8.,52.6,-1.45,2.5,2.99,.37,'rubberC','ink',22,6)
    relief_patch(s,118.,124.4,20.5,47.9,.0,.0,2.65,.69,'ink','jet',12,4)
    relief_patch(s,119.65,122.87,22.73,45.67,.0,.0,1.54,1.02,'line','heatLow',14,3)
# Stamp diagonal ribs as low separate inlays. Their normals and taper follow the palm.
for s in (1,-1):
 for index in range(9):
    k=16.67+2.40*index
    relief_patch(s,44.06,106.36,k,k+1.48,4.37,4.37,.615,1.02,'rubberC','ink',3,29,-.81,1.05)
# Rounded transverse flutes crossing front and back, wrapping around the sides.
for i in range(19):
   for side in (0,1):
    station=42.6+i*3.98
    rings=[]
    for dt,height in ((-1.18,-.29),(-.93,.17),(-.53,.55),(0,.73),(.58,.55),(.99,.17),(1.19,-.29)):
        t=station+dt
        keep=(np.arange(31)+(-15 if side else 33))%96
        roll=np.sin(np.linspace(0,pi,len(keep)))**.6
        base=palm_ring(t,-.42)[keep];surf=palm_ring(t,height)[keep]
        surface=base+(surf-base)*roll[:,None]
        base=palm_ring(t,-.93)[keep[::-1]]
        rings.append(np.vstack([surface,base]))
    # perimeter caps at either end need a non-convex triangulation.
    S.I={}
    rings=np.asarray(rings);count=rings.shape[1]
    steps=np.linalg.norm(rings[3]-np.roll(rings[3],-1,axis=0),axis=1)
    uu=np.r_[0.,np.cumsum(steps)]
    ci=chart(.85)
    for l in range(len(rings)-1):
        for h in range(count):
            k=(h+1)%count
            face([rings[l,h],rings[l,k],rings[l+1,k],rings[l+1,h]],[(uu[h],l*.44),(uu[h+1],l*.44),(uu[h+1],(l+1)*.44),(uu[h],(l+1)*.44)],ci,'rubberC' if side==0 else 'rubber2')
    for edge in (0,-1):
        ci=chart(.71)
        for j in range(30):
            js=[j,j+1,count-j-2,count-j-1]
            face(rings[edge,js],[(uu[j],.62),(uu[j+1],.62),(uu[j+1],0),(uu[j],0)],ci,'ink')
done()

# Rounded carbon beam. The end silhouette and the aperture below use separate curves.
separate('23_BEAM','23  /  Weave beam')
stations=np.array([
[850.,297,333,13.4,2.53],[854.,290.3,337.25,16.7,2.42],[864,286.52,338.15,19.9,2.23],
[877,285.96,338.1,20.58,2.22],[891,285.91,335.9,20.79,2.18],
[908,285.79,328.6,20.87,2.13],[926,285.74,319.81,20.86,2.15],
[942,285.69,314.78,20.98,2.19],[970,285.58,313.45,21.05,2.2],
[1015,285.65,312.83,21.05,2.21],[1031,285.59,311.5,21.,2.22],[1040,288.21,310,19.,2.2]])
beamSpline=PchipInterpolator(stations[:,0],stations[:,1:])
def beamLoop(x):
    top,bottom,d,n=beamSpline(x)
    q=np.arange(96)*tau/96.
    y=(bottom+top)*.5+(bottom-top)*.5*superval(np.cos(q),2/n)
    # A separate continuous curved cuff replaces the rectangular tabs.
    return np.column_stack((np.full(96,x),y,d*superval(np.sin(q),2/n)))
sweep=np.unique(np.r_[np.linspace(850,1040,65),stations[:,0]])
def dress(i,j):
    if sweep[i]<861.6:return 'darkCF'
    if sweep[i]<875.1:return 'carbon'
    return 'twill'
skin_grid([beamLoop(u) for u in sweep],dress,'jet',1.42)
def beamFace(x,y):
    top,bottom,d,n=beamSpline(x)
    return d*(max(0.,1-abs((2*y-bottom-top)/(bottom-top))**n))**(1/n)
for s in (-1,1):
 def insetline(x0,x1,y0,y1,dep,mat):
    S.I={}
    loops=[]
    for x in np.linspace(x0,x1,42):
        loops.append([[x,y,s*(beamFace(x,y)+z)] for y,z in [(y0,dep-.64),(y0,dep),(y1,dep),(y1,dep-.64)]])
    skin_grid(loops,mat,'ink',1.27)
 insetline(955,1018,299.1,305.17,.24,'darkCF')
 insetline(959,1015,299.55,300.1,.44,'frame')
 tag('ARGENT    /    191     •     CG-07',991.45,302.88,45.,s,3.02,20.72)
done()
separate('24_STOCKCAP','24  /  Rear seat')
socket=cubic_loop((807.97,350.76),[
 (816.7,332.17,827.4,323.43,833.4,311.74),(834.73,290.65),(824.53,265.03),
 (837.,265.03),(843.,265.03,844.7,275.88,849.63,280.62),(853.75,284.99,861.43,285.42,865.23,285.42),
 (883.1,285.4),(886.28,285.4,888.,286.81,886.43,290.95),(872.26,335),
 (871.72,337.24,870.6,338.53,868.36,338.53),(851.1,338.41),
 (839.32,338.41,833.5,342.71,829.15,350.76)])
round_form(socket,-19.27,19.27,'jet',3.2,'coal','tube',depth=7.41,segments=8)
for s in (-1,1):
    # A single curved saddle flows into the concavity above the grip.
    seat=cubic_loop((808.81,350.96),[(827.39,318.75),(855.41,318.75),(852.67,338.16),
      (841.5,337.77,832.1,341.06,827.13,350.96)])
    curved_plate(s,seat,13.3,21.67,'pewter',2.26,depth=3.47,rim='shade')
def cuff(x,dr):
    q=np.arange(112)*tau/112
    y=311.94+superval(np.cos(q),.78)*(26.77+dr)
    d=superval(np.sin(q),.78)*(21.17+dr)
    return np.column_stack((x-.342*(y-286.1),y,d))
skin_grid([cuff(x,r) for x,r in [(866,-1.05),(866.44,-.51),(867.,-.06),(868.,.14),(869.1,.21),(884.,.21),(885.,.09),(885.84,-.21),(886.39,-.84)]],lambda i,j:'ink' if i<3 else 'jet','ink',1.09)
skin_grid([cuff(x,r) for x,r in [(882.55,.11),(882.87,.37),(883.26,.39),(883.66,.08)]],'tube','jet',.91)
block(829.53,264.96,841.7,285.88,18.,'silver',1.9,2.72)
topscrew(834.35,.0,265.,3.27)
done()

separate('21_STOCK','21.1  /  Triangular negative space')
outside=cubic_loop((879.25,338.34),[
 (879.14,334.26,880.51,331.22,884.34,329.12),(918.32,310.93),
 (923.42,308.12,928.04,306.67,933.85,306.67),(1008.86,306.67),
 (1016.24,306.67,1019.5,305.88,1023.4,300.08),(1030.69,288.01),
 (1032.31,285.45,1033.46,283.6,1037.72,283.6),(1056.38,283.6),
 (1062.7,283.6,1063.03,291.41,1062.81,300.3),(1043.11,408.21),
 (1042.48,412.44,1040.77,414.42,1036.58,414.42),(1027.46,414.42),
 (1022.13,414.46,1020.86,411.72,1019.44,407.6),(1018.7,405.27,1016.99,401.16,1012.4,398.49),
 (912.76,343.39),(906.66,339.82,902.42,338.52,895.28,338.52)])
relief=cubic_loop((928.62,336.73),[
 (922.69,333.63,923.49,330.27,928.18,327.35),(940.03,320.52),
 (944.79,317.61,949.07,317.06,955.56,317.06),(1033.89,317.06),
 (1039.62,317.06,1041.8,318.5,1046.1,322.28),(1049.21,325.37),
 (1052.22,328.35,1051.65,332.76,1051.37,337.85),(1045.34,384.4),
 (1044.79,390.35,1041.69,394.22,1035.94,395.6),(1030.37,397.16,1025.64,395.96,1021.31,393.1)])
void=cubic_loop((945.79,337.1),[
 (942.65,335.32,941.63,332.62,945.14,329.71),(950.5,326.27),
 (953.63,324.81,955.61,324.43,960.55,324.43),(1030.07,324.43),
 (1035.68,324.43,1037.45,326.42,1040.21,329.58),(1043.45,333.84,1042.88,335.3,1042.32,340.09),
 (1037.57,379.76),(1037.02,385.54,1035.78,387.33,1030.37,388.36),
 (1026.3,389.27,1023.34,388.09,1019.69,385.95)])
frame=outside.difference(relief).difference(circ(1044,308,6.12,16))
round_form(frame,-21.03,21.03,'pewter',2.61,side='shade',rim='silver',depth=5.56,density=1.26,segments=9)
round_form(relief.buffer(1.5).difference(void),-18.56,18.56,'ink',1.77,side='rubberC',rim='frame',depth=3.6,density=1.04,segments=7)
for s in [-1,1]:
    recess(s,1031.44,402.35,3.14,21.06)
    for lo,hi,r,M in [(20.12,21.44,7.4,'ink'),(21.2,21.89,6.2,'polished'),(21.81,22.02,5.16,'ink')]:
        extr('',circ(1044,308,r,16).difference(circ(1044,308,3.75,16)),s*lo,s*hi,M,.1,side='tube')
extr('',circ(1044,308,6.21,16).difference(circ(1044,308,3.72,16)),-20.7,20.7,'ink',.32,side='jet')
done()
separate('22_PAD','22  /  Graphite heel')
pad=cubic_loop((1056.8,284.04),[
 (1061.06,283.44,1068.37,282.93,1071.79,284.55),(1077.43,287.03,1078.43,294.59,1077.61,302.5),
 (1064.04,398.66),(1062.7,408.96,1060.49,414.94,1053.74,414.94),(1038.1,414.73),
 (1041.98,401.85,1044.16,390.92,1045.37,381.03),(1056.6,306.31),
 (1057.56,298.75,1058.34,291.95,1056.8,284.04)])
round_form(pad,-21.92,21.92,'rubber2',4.08,'rubberC','handle',depth=7.85,segments=11,density=1.23)
for s in [1,-1]:
    # A dark molded seam follows the rolled bumper.
    thin(s,[(1062.1,288.6),(1062.73,294.49),(1062.27,302.28),(1047.88,398.13),(1045.75,409.15)],.91,21.68,'rubberC',.34)
for j in range(18):
    x=1077.4-j*.797;y=301.64+j*5.69
    extr('',pol([(x-4.9,y),(x+1.04,y-.15),(x+1.05,y+1.53),(x-4.63,y+2.91)],.59),-17.16,17.16,'rubberC',.81,rim='handle',density=.85)
done()

# Opaque geometry only, including the narrow apertures and all light cells.
assert not any('MAG' in ob['part'] for ob in pack)
finish()
