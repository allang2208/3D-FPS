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
 panel(s,q,19.34,24,'pewter',.79,side='shade',rim='silver')
 plate(s,[(822.9,265.2),(839.76,265.2),(849.7,282.5),(866.2,286.48),(860.5,297.52),(831,297.52)],23.51,24.7,'silver',.41,1,rim='bright')
 plate(s,[(830.62,298.6),(860.65,298.6),(854.89,311.9),(830.2,311.9)],23.55,24.43,'shade',.22,.62)
 plate(s,[(830.4,311.6),(855.84,311.6),(852.77,319.76),(844.15,321.3),(834.76,324.97),(828.16,330.65),(818,350.1),(811.8,350.1)],23.1,24.36,'pewter',.38,.6)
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
panel(1,rect(630.5,285.2,690.,316.41,2.65),21.6,24.25,'ink',.58)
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
panel(-1,rect(742.9,295.1,816.43,308.45,5.1),26.9,27.86,'twill',.42)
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

# Interleaved armour. An eight-surface closed angular shell, a dark lip,
# and a separately selectable luminous layer at each opening.
def band(left,right,mat,upper=True,rim=0.,mult=1,shift=0):
 # Sections are nested, with matched points around the deck and lower keel.
 S.I={}
 def rimpoints(x):
  return [(u+shift,305.95+(v-305.95)*mult,w*mult) for u,v,w in x]
 A=rimpoints(left);B=rimpoints(right)
 def wall(j):
  z=(j+1)%len(A)
  p=[A[j],A[z],B[z],B[j]]
  o=np.array(p);u=o[3]-o[0];u/=np.linalg.norm(u)
  r=np.cross(o[1]-o[0],u);r/=np.linalg.norm(r);v=np.cross(u,r)
  q=(o-o[0])@np.stack((u,v),axis=1)
  face(p,q,chart(1.18),mat[j] if isinstance(mat,list) else mat)
 if mult==1:
  def slope(p,delta):
   return [(x+delta,306+(y-306)*.984,z*.984) for x,y,z in p]
  oldA,oldB=A,B
  for j in range(len(A)):wall(j)
  oldmat=mat
  A,B=slope(oldA,-.33),oldA
  mat='polished'
  for j in range(len(A)):wall(j)
  A,B=oldB,slope(oldB,.33)
  mat='pewter'
  for j in range(len(A)):wall(j)
  A,B=slope(oldA,-.33),slope(oldB,.33)
  mat=oldmat
 else:
  for j in range(len(A)):wall(j)
 yz=[(x[1],x[2]) for x in A]
 for seg in (A,B):
  # The two cheeks are concave in profile, while their YZ cross section is convex.
  mid=np.mean(seg,axis=0);idx=chart(.75)
  for j in range(len(A)):
   q=[mid,seg[j],seg[(j+1)%len(A)]]
   face(q,[(v[1],v[2]) for v in q],idx,'cut' if mult<1 else 'shade')
def ring(x,kind='front'):
 # Polygonal wrap, electric inlay sits below the silver edges.
 off={'front':(34,32,2,0,0,30,31),'back':(55,55,29,29,29,54,54),'core':(36,33,3,3,3,32,32)}[kind]
 aa=[(x+off[k],y,z) for k,(y,z) in enumerate([(275.23,10.8),(276.72,14.5),(299.27,32.1),(303.8,32.58),(311.2,32.21),(337.51,15.8),(338.56,10.8)])]
 return aa+[(xx,y,-z) for xx,y,z in aa[::-1]]
separate('10_INNER','10  /  Black spine')
cyl(146,592,9.3,'tube',305.25,0,.7,'x',64)
cyl(197,575.7,18.24,'carbon',305.94,0,.61,'x',64)
block(212,283,576,326,15.4,'jet',.93,2.11)
block(273.44,275.31,587,285.9,12.46,'ink',.7,.51)
for s in (-1,1):
 plate(s,[(278,297),(304,280),(549,280),(577,293),(579,317),(555,331),(311,331),(275,314)],9.5,13.1,'darkCF',.71)
for k in range(7):
 x=274.3+k*34.45
 band(ring(x),ring(x,'back'),'ink',mult=.874,shift=2)
done()
for number in range(7):
 x=274.3+number*34.45
 separate('11_SHROUD',f'11.{number+1}  /  Argent lamella')
 mat=['polished','silver','pewter','pewter','shade','frame','jet','frame','shade','pewter','pewter','silver','polished','jet']
 band(ring(x),ring(x,'back'),mat)
 for s in (1,-1):
  # Tapered, engraved slivers in the top bevel as on the concept.
  def flush(u,v,d):return u,v,s*(32.1+(v-299.27)*.7805+d)
  extr('',pol([(x+23.,294.55),(x+38.72,291.53),(x+37.74,292.89),(x+22.2,295.1)],.065),.02,.185,'cut',.04,mode=flush,density=1.29)

 done()
 # Each inset wraps the top edge; brighter at the centre plane.
 x+=.1
 separate('12_LIGHTS',f'12.{number+1}  /  Amber light cell')
 A=ring(x,'back');B=ring(x+34.45)
 def lerp(t):return [tuple(np.array(a)*(1-t)+np.array(b)*t) for a,b in zip(A,B)]
 band(lerp(-.66),lerp(1.53),'coal',mult=.899)
 band(lerp(-.16),lerp(1.12),['heatLow','heatLow','orange','heat','heatLow','heatLow','cut','heatLow','heatLow','heat','orange','heatLow','heatLow','cut'],mult=.919)
 band(lerp(.138),lerp(.917),['ember','heatLow','heat','goldlit','heatLow','heatLow','cut','heatLow','heatLow','goldlit','heat','heatLow','ember','cut'],mult=.925)
 for s in [-1,1]:
  panel(s,rect(x+29.17,301.25,x+34.35,310.72,2.52),29.5,30.24,'heat',.24,rim='heat')
  panel(s,rect(x+29.22,303.44,x+34.49,308.54,1.86),30.22,30.56,'goldlit',.11)
  thin(s,[(x+29.55,305.96),(x+34,305.96)],.92,30.54,'fire',.084)
 done()

separate('11_SHROUD','11.8  /  Return flange')
# Tail of the silver armour turns into a recessed V and frames two inset bolts.
for s in (-1,1):
 plate(s,[(515.9,299.8),(548.4,275.5),(587.91,275.5),(588.3,280.3),(577.8,289.9),(566.6,293.7),(566.6,318.74),(578.4,323.7),(578.4,336.6),(547.1,336.6),(516,312.)],9.33,12.6,'jet',.51,1.04)
 def blade(x,y,k):return x,y,s*(k-max(0.,299.3-y)*.707-max(0.,y-311.55)*.68)
 extr('',pol([(516.11,299.43),(548.46,275.3),(588,275.24),(588,280.2),(575.65,293.6),(545.57,303.3),(545.55,309.35),(567.4,317.4),(577.44,326.45),(577.44,337.66),(547.7,337.65),(516.11,311.3)],.45),26.1,32.11,'pewter',.35,mode=blade)
 extr('',pol([(516,299.2),(548.47,275.2),(587.88,275.2),(587.88,280.3),(575.57,293.3),(555.75,299.29)],.24),32.,32.69,'silver',.13,mode=blade,rim='bright')
 extr('',pol([(516.12,311.51),(550,311.61),(567.66,317.61),(577.05,326.6),(577.05,337.51),(548.33,337.51)],.28),31.93,32.53,'shade',.2,mode=blade)
 plate(s,[(544.33,303.05),(568.6,295.16),(569,317.74),(544.5,309.72)],12.,19.17,'jet',.32,.79,side='cut',rim='tube')
 for x,y,a,dep in [(563.,284.6,.615,22.32),(562.8,327.12,-.596,21.92)]:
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
 ident=1 if up else -1
 def xyz(x,y,z):return x,305.97+(y-305.97)*ident,z
 # Paired knife-edge crescents. The silver wing folds into the top surface.
 profile=[(181.58,278.98,12.56),(204.63,303.08,25.42),(263.19,294.32,28.86),(296.14,278.63,29.71),(324.15,279.28,26.3),(330.15,273.91,20.27),(317.34,269.83,12.68),(296.7,269.42,14.71),(236.72,275.03,21.18),(209.1,277.12,15.41)]
 if not up:
  profile=[(x,y-(.68 if x>260 else .25),z) for x,y,z in profile]
 edges=[(0,1,9),(1,2,9),(2,8,9),(2,3,8),(3,7,8),(3,6,7),(3,4,6),(4,5,6)]
 skin=['pewter','silver','bright','silver','pewter','bright','pewter','silver'] if up else ['shade','pewter','shade','shade','pewter','shade','pewter','frame']
 S.I={}
 for s in (1,-1):
  chartid=chart(1.18)
  for j,idx in enumerate(edges):
   vec=[xyz(profile[k][0],profile[k][1],s*profile[k][2]) for k in idx]
   face(vec,[q[:2] for q in vec],chartid,skin[j])
 for j,V in enumerate(profile):
  U=profile[(j+1)%len(profile)]
  L=math.dist(V[:2],U[:2])
  face([xyz(*V),xyz(*U),xyz(U[0],U[1],-U[2]),xyz(V[0],V[1],-V[2])],[(0,V[2]),(L,U[2]),(L,-U[2]),(0,-V[2])],chart(1.13),('pewter' if up else 'shade') if j>=5 else 'jet')
 # Inlaid hairline decoration cut along the changing planes.
 for s in (-1,1):
  for pair in [(2,8),(3,4),(1,2)]:
   a,b=[np.array(xyz(profile[k][0],profile[k][1],s*profile[k][2])) for k in pair]
   along=b-a; length=np.linalg.norm(along); along/=length
   lateral=np.cross(along,[0,0,s]);lateral/=np.linalg.norm(lateral);N=np.cross(lateral,along)
   def seamaxis(u,v,w):return a+along*u+lateral*v+N*(w+.09)
   spin([(0,.105),(length,.125)],axis=seamaxis,n=8,mat='jet',texture=1.1)
   if pair==(2,8):spin([(length*.48,.21),(length*.83,.51),(length*.99,.34)],axis=seamaxis,n=12,mat='ink')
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


# Fan-shaped rubber grip with true grooves on both faces.
separate('20_GRIP','20.1  /  Palm shell')
grip=pol([(777.12,352.11),(784.44,350.15),(826.13,349.77),(826.8,364.21),(831.,377.21),(878.43,454.7),(879.62,458.51),(821.1,481.3),(815.34,478.15),(818.18,467.9),(789.18,392.91),(777.54,382.47)],2.19)
extr('',grip,-15.55,15.55,'rubber2',2.61,'rubberC','handle',density=1.3)
for s in [1,-1]:
 plate(s,[(779,352.53),(823.1,351),(825.6,367.15),(831,378),(800.58,386),(781.1,381.6)],14.88,16.59,'shell',.97,2.9,side='ink')
 # Swept palm transition.
 plate(s,[(785,380),(818.2,369.73),(830.52,378.4),(804.17,390.39),(792.38,387.86)],15.6,16.69,'rubber2',.16,1.3)
 inset=pol([(799.6,391.25),(822.1,382.17),(860.73,448.4),(828.31,461.42)],4.66)
 panel(s,inset,15.13,16.28,'cut',.38,rim='filletX' if False else 'frame')
 panel(s,inset.buffer(-1.47),16.15,16.93,'handle',.32,rim='rubberC')
 for i in range(24):
  u=757.+i*5.4
  stripe=path([(u,373),(u+58.4,471)],1.57).intersection(inset.buffer(-2.57))
  if stripe.area>.45:panel(s,stripe,16.84,17.24,'rubberC',.171,side='rubber2',density=.94)
 foot=pol([(818,470.94),(873.4,449.6),(879.16,457.66),(820.2,481.66),(815.64,479.82)],1.17)
 panel(s,foot,14.33,17.12,'ink',.65,rim='rubber2')
 plate(s,[(838.52,469.33),(859.17,460.76),(865.23,464.88),(839.75,474.41)],16.8,17.54,'void',.27,1.3)
 thin(s,[(841.74,471.23),(861.09,463.42)],2.67,17.56,'line',.32)
 for i in range(19):
  x=793.+i*1.38;y=392.9+i*3.7
  tooth=path([(x-.71,y+.81),(x+6.94,y-1.67)],1.61).intersection(grip.buffer(-1.98))
  if tooth.area>.24:panel(s,tooth,14.73,15.94,'ink',.22,rim='rubber2')
  x=830.12+i*2.34;y=382.7+i*3.71
  tooth=path([(x-5.29,y+2.5),(x+2.8,y-.86)],1.93).intersection(grip.buffer(-2.28))
  if tooth.area>.24:panel(s,tooth,14.8,16.02,'rubberC',.24,rim='rubber2')
for i in range(17):
 x=793.32+i*1.49;y=394.13+i*3.98
 cyl(-12.41,12.41,1.19,'ink',x-.34,y,.3,'z',16,.8)
 x=830.11+i*2.49;y=383.11+i*4.04
 cyl(-12.43,12.43,1.52,'rubber2',x+.37,y,.34,'z',16,.83)
done()
# Rear furniture
separate('23_BEAM','23  /  Weave beam')
beam=pol([(849.16,338.47),(861.16,286.05),(1031.6,286.05),(1041.87,300),(1013.44,321.05),(930,322.19),(887.46,338.14)],1.77)
extr('',beam,-17.12,17.12,'twill',3.41,'darkCF','twill')
for s in (-1,1):
 plate(s,[(865,286.5),(1034.1,286.5),(1026.71,297.62),(859.24,297.62)],14.1,17.41,'pearlCF',1.36,1.11,rim='twill')
 plate(s,[(934.01,299.3),(1029.9,299.3),(1012.2,309.4),(928,309.4),(880,332.58),(859,332.53),(856,337.64),(852.16,337.64),(858.48,321.75),(900.82,321.75)],16.21,17.45,'darkCF',.34,1.1)
 thin(s,[(963,299.5),(1018,299.5)],.46,17.06,'coal')
 thin(s,[(968,304.98),(1014,304.98)],.37,17.19,'frame')
 tag('ARGENT   /   191     •     CG-07',992.04,303.04,45,s,3.24,17.17)
done()
separate('24_STOCKCAP','24  /  Rear seat')
socket=pol([(807.97,350.76),(822,323.5),(833.65,311.74),(834.73,290.65),(824.53,265.03),(840.67,265.03),(851.12,282.05),(865.23,285.42),(887.62,285.4),(870.74,338.73),(850.6,338.41),(838.21,341.16),(829.95,350.48)],1.48)
extr('',socket,-18.11,18.11,'jet',1.08,'jet','frame')
for s in [1,-1]:
 plate(s,[(854.2,322.5),(878.2,322.5),(870.48,338.6),(853.15,338.7)],17.57,19.84,'ink',.44,.68)
 thin(s,[(888.,286),(870.65,338.44)],.85,18.32,'tube',.24)
 plate(s,[(813.47,350.44),(827.48,322.89),(853.94,321.22),(853.51,338.67),(842.7,339.55),(831.36,344.29),(826.82,350.43)],17.54,21.51,'pewter',1.29,1.14,rim='shade')
block(830.4,265.26,841.7,286.1,18.67,'silver',.97,.73)
topscrew(834.35,.0,265.,3.27)
done()
separate('21_STOCK','21.1  /  Triangular negative space')
outside=pol([(879.19,338.67),(881.17,331.28),(926.38,306.93),(1014.4,306.93),(1020.9,305.61),(1033.18,283.6),(1061.,283.6),(1062.82,300.42),(1041.11,414.66),(1023.5,414.42),(1016.3,401.98),(908.77,341.15),(902.79,339.51)],1.95)
relief=pol([(923.26,333.1),(949.95,317.64),(1040.56,317.8),(1052.4,328.3),(1044.56,391.99),(1029.2,398.19),(1023.06,396.21)],6.)
void=pol([(938.22,334.16),(953.6,324.84),(1033.3,324.84),(1043.2,332.65),(1036.46,386.82),(1026.48,390.43),(1019.71,386.6)],5.7)
frame=outside.difference(relief).difference(circ(1044,308,6.1,16))
extr('',frame,-20.14,20.14,'pewter',1.44,'shade','silver',density=1.16)
extr('',relief.buffer(1.1).difference(void),-18.12,18.12,'ink',1.11,'rubberC','jet',density=1.06)
for s in [-1,1]:
 plate(s,[(882.37,332.06),(928,307.69),(1016.42,307.69),(1022.54,300.57),(1033.25,300.57),(1034.1,306.55),(1036.13,311.02),(931.55,311.4),(896.29,331.62)],19.1,20.62,'silver',.37,1.13,rim='bright')
 plate(s,[(887.43,334.22),(903,333.8),(913.49,335.4),(1022.96,398.04),(1026,402.34),(1018.94,402.3),(906.08,338.15),(884.,337.82)],19.2,20.5,'shade',.41,.82,rim='pewter')
 thin(s,[(922.53,340.77),(1023.54,398.23),(1031.94,398.8),(1040.84,394.37)],.67,20.12,'polished',.12)
 recess(s,1031.4,402,3.34,20.14)
 for lo,hi,r,M in [(19.56,20.83,7.26,'ink'),(20.63,21.24,6.53,'edge'),(21.1,21.64,5.24,'ink')]:
  extr('',circ(1044,308,r,14).difference(circ(1044,308,3.76,12)),s*lo,s*hi,M,.115,side='tube')
extr('',circ(1044,308,6.19,16).difference(circ(1044,308,3.69,12)),-20.1,20.1,'ink',.41,side='jet')
done()
separate('22_PAD','22  /  Graphite heel')
pad=pol([(1060.71,283.45),(1075.8,284.8),(1077.53,299.81),(1064.2,400.98),(1058.08,414.5),(1040.6,414.45),(1044.6,394.01),(1059.05,306.78)],2.14)
extr('',pad,-21.47,21.47,'rubber2',1.68,'rubberC','handle',density=1.27)
for s in [1,-1]:
 thin(s,[(1061.21,287.77),(1062.1,303.58),(1043.1,412.65)],1.26,21.19,'ink',.53)
 plate(s,[(1061.5,287.6),(1072.58,287.77),(1074.01,298.52),(1062.9,298.52)],21.1,21.7,'handle',.22,.49)
for j in range(17):
 x=1077.74-j*.797;y=302.31+j*5.75
 extr('',pol([(x-4.9,y),(x+1.12,y-.15),(x+.92,y+1.27),(x-4.62,y+2.62)],.24),-21.48,21.48,'rubberC',.25,rim='handle',density=.85)
done()
# Opaque geometry only, including the narrow apertures and all light cells.
assert not any('MAG' in ob['part'] for ob in pack)
finish()
