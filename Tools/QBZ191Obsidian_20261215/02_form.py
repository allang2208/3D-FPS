from surface import *

# Body skins in View3 illustration coordinates. WPN_root space from the live
# RearGrip scene is applied in the Blender stage, including the original pivots.
start('01_BODY','01 • graphite monocoque')
q=pol([(660,297),(908,297),(913,291),(971,291),(983,311),(1001,326),(997,368),(978,377),(953,389),(909,403),(803,402),(792,396),(677,396),(660,383)],2.5)
extr('',q,-21,21,'plane',3.5,'ti')
# Close the shared contact silhouette when switching to the original stock.
extr('',pol([(966,326),(1005.8,326),(1005.8,366),(997,373),(966,373)],1.2),-17.6,17.6,'blued',1.16)

# stepped metal skin across the high left and right planes
Q=pol([(662,295),(948,295),(965,310),(972,331),(956,351),(840,351),(826,342),(661,342)],2.2)
vents=[rect(x,300,x+52,311,5.4) for x in [669,727,785,843]]
for s in [-1,1]:
 panel(s,Q,20.2,22.35,'cut',.93)
 skin=cuts(Q,vents)
 if s==-1:skin=skin.difference(rect(681,316,778,345,10))
 panel(s,skin,22,28,'upper',1.65,rim='edge',side='plane')
 for x in [669,727,785,843]:
  panel(s,rect(x-.01,300,x+52,311,5.42),22.1,22.68,'void',.25)
  panel(s,rect(x+2,301,x+50,309.2,4),22.5,22.92,'jet',.15)
 panel(s,pol([(661,315),(914,315),(935,324),(934,331),(663,331)]) .difference(rect(679,313,778,338,6)) if s<0 else pol([(664,315),(909,315),(929,326),(925,332),(662,332)]),27,28.26,'upper',.44)
 # layered cap of the receiver
 panel(s,pol([(928,290),(973,290),(983,311),(992,320),(991,348),(945,348),(930,329)],1.5),21,28.6,'satin',2.5)
 panel(s,pol([(947,294),(972,294),(978,309),(991,318),(991,331),(962,331),(947,315)],1),28.2,29.35,'frame',.51)
 panel(s,pol([(961,297),(970,297),(977,313),(986,318),(971,318),(961,311)],.68),29.1,29.6,'cut',.18)
 for j in range(4):
  panel(s,path([(963+j*1.36,305+j*2.95),(968+j*1.18,305+j*2.95),(972+j*2.66,308+j*2.95)],1.06),29.42,30.05,'plane',.18)
 panel(s,rect(942,297,944,308,.64),28.44,29.2,'orange',.23)
 # lower taper and bevel around rear grip
 panel(s,pol([(659,338),(816,338),(832,350),(964,350),(988,359),(979,377),(961,380),(947,400),(905,401),(893,410),(808,409),(797,397),(677,396),(661,388)],2.4),17.5,25.35,'lower',1.7,side='frame')
 panel(s,pol([(661,345),(794,345),(810,356),(796,385),(676,385),(663,377)],2.0),25,27.15,'ti',1.25)
 panel(s,pol([(663,378),(795,378),(811,395),(811,408),(802,408),(792,396),(672,396),(663,389)],1.2),25.05,27.6,'satin',.82)
 panel(s,path([(674,389),(793,389),(799,396)],1.45),27.36,27.9,'jet',.2)
 panel(s,pol([(820,365),(875,365),(886,385),(899,385),(895,398),(811,398)],1.45),24,25.78,'plane',.5)
 for x,y,r,depth in [(676,378,6.1,27.4),(773,380,2.25,27.4),(796,394,2.6,27.5),(865,385,2.7,25.7),(928,359,2.4,25.7),(881,381,2.3,25.8)]:
  stud(s,x,y,depth,r)
 panel(s,pol([(809,370),(815,370),(820,374),(808,374)]),25.7,26.18,'jet',.13)
 panel(s,rect(802,389,805,394,.5),27.56,28.05,'jet',.15)
 panel(s,pol([(930,367),(939,367),(934.5,373)]),25.25,26.1,'orange',.25)
 panel(s,rect(884,314,886,320,.32),27.94,28.57,'ember',.15)
 tag('OBSIDIΔN  /  Q19     07',871,325,51,s,4.6,28.65)
# exposed left channel and charcoal insert
s=1
panel(1,rect(678,364,771,386,6),26.94,27.78,'frame',.34)
panel(1,rect(680,366,769,384,4.7),27.6,27.97,'plane',.15)
tag('OBSIDIAN    /    CARBON SERIES',724,372,72,1,4.7,28.33)
tag('01   86   /   GRAPHITE',716,379,55,1,3.6,28.34)
panel(s,rect(777,335,936,350,7.4),27.72,28.65,'blued',.36)
panel(s,rect(780,337,933,348.4,5.2),28.45,28.93,'cut',.2)
panel(s,rect(791,337.7,930.9,347.8,5),28.7,29.24,'carbon',.24)
panel(s,pol([(662,322),(701,322),(722,331),(722,355),(712,359),(662,359)]),27.15,28.78,'satin',.64)
panel(s,pol([(665,351),(700,351),(709,359),(668,359)]),28.2,29.27,'frame',.42)
panel(s,rect(691,337,693.3,348,.56),28.53,29.19,'orange',.23)
tag('VAULT   /   191',708,345,23,1,2.75,29.4)
panel(s,pol([(725,322),(782,322),(793,331),(793,341),(786,347),(756,347),(747,357),(722,357),(722,330)],1.85),28.1,31,'ti',1.5,rim='satin')
panel(s,pol([(726,342),(746,342),(744,354),(726,354)]),30.9,31.53,'jet',.18)
for x in (742,772): stud(s,x,331,31,4.6)
panel(s,pol([(752,345),(765,342),(807,342),(815,357),(798,357),(791,354),(751,354)],2),28.96,30.22,'jet',.65)
for i in range(2):
 x=667+i*6
 panel(s,pol([(x,340),(x+3.6,342),(x,344)]),28.72,29.38,'orange' if not i else 'frame',.21)
# opposite face. Solid inset graphic mimics the illustrated recess.
s=-1
panel(s,rect(679,315,779,349,9),20.8,24,'cut',1.4)
panel(s,rect(683,319,775,344,7),23.9,25.3,'void',.45)
panel(s,rect(783,337,922,350,6.3),27.91,28.99,'cut',.36)
panel(s,rect(785,339.5,921,348,4),28.85,29.5,'jet',.28)
panel(s,pol([(673,351),(777,351),(797,356),(807,399),(798,399),(791,389),(674,389),(665,381)],2.45),26.92,28.38,'satin',.68)
panel(s,pol([(683,365),(775,365),(791,386),(692,386),(684,380)],2),28.15,28.81,'frame',.33)
tag('Q191   OBSIDIAN   /   SERIES  01',738,374,87,-1,4.65,29.22)
tag('OBSIDIAN     SERIES   /   A',748,380,57,-1,3.35,29.24)
panel(s,rect(712,351.7,778,352.9,.4),28.3,28.89,'jet',.16)
for x,y,r in [(675,376,6.25),(793,396,2.1),(890,381,2.9),(740,313,2.48)]:stud(s,x,y,25.64 if x==890 else 27.95 if x==740 else 28.5,r)
panel(s,rect(741,354,744,359,.35),28.16,28.92,'orange',.22)
panel(s,rect(750,355,785,356,.25),28.16,28.86,'edge',.18)
panel(s,pol([(777,316),(795,316),(809,332),(805,345),(786,349),(777,344)]),27.4,30.5,'plane',1.52)
panel(s,pol([(805,332),(814,335),(807,346),(784,346),(785,341)]),30.4,31.6,'jet',.26)
def accent(a,r,t):
 return 954.+(a-23)*1.17+r,318+t,-a
spin([(22,4.25),(44,4.72),(44.6,5.75),(49.2,5.75),(50.2,5.2)],axis=accent,mat='blued',n=28)
# central bridge; slim selector and tactile hardware
for s in [-1,1]:
 panel(s,rect(896,370,939,388,7.9),25.08,26.8,'blued',.6)
 cyl(s*26.5,s*29.6,9.0,'jet',909,379,.83,'z',36)
 cyl(s*29.45,s*30.41,6.75,'frame',909,379,.36,'z',36)
 panel(s,pol([(903,377),(909,374),(919,376),(939,375),(942,378),(938,381),(918,382),(909,385),(903,382)],1.2),29.9,33.42,'frame',1.13,rim='satin')
 panel(s,rect(918,377,937,379,.7),33.24,33.6,'cut',.14)
 stud(s,909,379,33.48,2.9)
for x in (820,825,830,835):
 panel(1,rect(x,345,x+1.5,351,.55),28.87,29.8,'cut',.16)
done()
start('01_BODY','02 • right recessed satin inlay','WPN_bolt')
panel(-1,rect(686,324,775,342.8,6.4),23.45,26.5,'satin',1.4)
panel(-1,rect(688,332.5,773.5,337.3,2.4),26.4,26.86,'edge',.18)
panel(-1,rect(689,337.5,773,342,1.7),26.4,26.92,'frame',.16)
panel(-1,rect(687,324,731,335,4),26.25,27.15,'ti',.45)
done()
start('01_BODY','03 • stepped slider ornament','WPN_ChargingHandle')
panel(1,pol([(799,342),(808,339),(815,343),(817,353),(812,368),(806,387),(801,386),(800,375),(802,362),(795,353)],2.4),29.1,35.47,'blued',1.1)
panel(1,rect(796,340,819,361,7),34.8,40.2,'frame',1.25)
for i in range(5):
 panel(1,rect(800,343+i*3.55,815,344.75+i*3.55,.65),39.8,41.0,'satin',.3)
panel(1,rect(803.8,361,807,380,1.5),35.4,36.1,'ti',.17)
panel(-1,rect(688,341,789,350,4.4),27.8,30.25,'ti',.92)
stud(-1,699,343,30.12,7.2)
cyl(-49.5,-28.1,5.1,'jet',691,338,.57,'z',32)
cyl(-61,-48.5,6.65,'ti',691,338,.7,'z',36)
cyl(-62.1,-60.6,5.7,'frame',691,338,.32,'z',32)
for k in range(6):cyl(-50.-k*1.83,-49.45-k*1.83,6.89,'frame',691,338,.14,'z',36)
done()
start('01_BODY','04 • open guard')
q=pol([(797,399),(811,444),(825,451),(884,451),(897,444),(899,399),(890,386),(804,386)],3)
q=q.difference(pol([(807,407),(818,439),(826,444),(881,444),(889,439),(891,409)],4))
extr('',q,-10,10,'lower',1.42,rim='satin')
extr('',pol([(798,393),(809,394),(820,443),(816,443)],1),-13,13,'plane',.78)
extr('',pol([(800,404),(804,408),(824,463),(821,465),(809,440)],.95),-4,4,'frame',.45)
for side in (1,-1):
 panel(side,path([(810,430),(821,460)],.9),3.89,4.37,'satin',.16)
for s in [-1,1]:
 for j in range(2):panel(s,rect(812-j*1.8,427-j*7,815.9-j*1.8,431.2-j*7,.9),12.91,13.29,'jet',.17)
done()
start('01_BODY','05 • display lever','WPN_Trigger')
extr('',pol([(853,398),(866,399),(868,406),(868,414),(866,424),(861,433),(858,438),(856,438),(859,426),(858,418),(855,414)],1.1),-4.6,4.6,'blued',1.05,rim='ti')
done()

# Sides of the open weave. The lower return follows the lower edge of the reference.
start('02_SHROUD','11 • forged carbon open frame')
upper=pol([(345,316),(351,307),(364,289),(661,290),(661,317),(653,322),(557,322),(547,327),(491,327),(483,323),(415,323),(403,331),(349,331)],2.0)
us=[pol([(418,303),(426,299),(462,299),(471,305),(467,311),(458,314),(431,314),(423,311)],2.5),
    pol([(479,302),(485,299),(519,299),(526,304),(518,309),(490,311)],2.05),
    pol([(536,305),(543,299),(572,299),(584,306),(580,312),(568,314),(542,314)],2.7)]
lower=pol([(342,379),(351,365),(360,362),(404,362),(417,355),(484,355),(493,351),(544,351),(562,359),(629,359),(644,351),(661,351),(661,380),(653,383),(346,382)],2)
ls=[pol([(417,371),(428,365),(471,365),(477,368),(466,377),(425,377)],2.7),
    pol([(489,365),(496,362),(547,362),(553,369),(546,374),(494,374)],2.4),
    pol([(561,371),(577,366),(608,367),(614,373),(609,379),(562,379)],2.15),
    pol([(378,372),(382,368),(404,368),(408,373),(403,377),(378,377)],2)]
for s in [1,-1]:
 panel(s,cuts(upper,us),10.1,30.55,'carbon',1.75,rim='ti',side='jet',density=1.16)
 panel(s,cuts(lower,ls),10.5,29,'carbon',1.47,rim='frame',side='jet',density=1.08)
 panel(s,pol([(557,323),(652,322),(660,315),(660,362),(575,362),(543,357),(548,352),(624,351),(635,342),(630,331),(550,331)],1.1),12,27.45,'jet',.71)
 panel(s,pol([(578,325),(643,324),(655,317),(659,319),(659,344),(640,342),(628,331),(570,331)],1.3),19,29.4,'frame',.83)
 panel(s,pol([(344,316),(352,313),(365,304),(377,322),(404,327),(406,332),(348,332)]),20,28.35,'blued',.82)
 for x,y,r in [(368,313,5.7),(409,313,5.25),(608,313,5.2),(636,313,5.4),(620,374,3.17),(641,375,4.76)]:
  stud(s,x,y,30.51 if y==313 else 29.02,r)
 for x in (366,410):
  panel(s,rect(x-3.9,321,x+4.1,364,1),16.3,20.95,'orange',.71,rim='ember')
  panel(s,rect(x-4.6,330,x+4.65,356,1),19.4,21.95,'blued',.49)
  panel(s,rect(x-4.25,329,x+4.4,331,.55),20,21.5,'frame',.32)
  panel(s,rect(x-4.25,354,x+4.4,356,.55),20,21.5,'frame',.32)
 panel(s,rect(635,321,657,361,5.5),16.4,29.23,'carbon',1.34)
 panel(s,rect(641,332,656,351,5),29,29.74,'frame',.27)
 for x in (642,651):stud(s,x,341.6,29.36,3.12)
 # orange underside accents visible in the low top view
 for x in [365,410]:
  panel(s,rect(x-2,378,x+4,381,.34),28.6,29.65,'ember',.27)
 # undercut bright thin casting ridge
 panel(s,path([(357,380),(395,380),(411,379)],.9),28.88,29.27,'frame',.16)
# chamfered dark reveals on the upper face
for d in (-22.55,22.55):
 for x in (423.,477.,531.):
  outline=pol([(x,d-5.7),(x+34,d-5.7),(x+43,d),(x+33,d+5.7),(x+4,d+5.7),(x-3,d)],.99)
  extr('',outline,-291.05,-289.25,'blued',.72,mode='top')
  extr('',outline.buffer(-1.3),-289.44,-288.9,'void',.22,mode='top')
for x in (380,395,618,632,646):
 for z in (-24.5,24.5):topscrew(x,z,290.1,2.88)
# H-shaped lattice centering the existing game accessory axes
for x in [359,395,604,640]:
 block(x,311,x+10,325,17,'blued',1.12,1.8)
 block(x,362,x+12,380,17,'jet',1.16,1.8)
extr('',cuts(rect(361,-17,661,17,2),[rect(x,-8.9,x+34,8.9,5) for x in (416,469,522,575)]),-302,-296,'blued',.84,mode='top')
# Low profile lower pad, underside kept level for the game grip family.
extr('',cuts(rect(346,-16.2,660,16.2,4),[rect(x,-6.3,x+22,6.3,2) for x in (372,410,543,583,621)]),-382.3,-375,'jet',1.22,mode='top')
for x in np.arange(434,533,14.75):
 block(x,378,x+8,382.4,15.6,'frame',.52,1.1)
done()

start('02_SHROUD','12 • smoke black spiral shell')
# An ornamental wave cut into the surface by a continuous radial profile.
def helix(start,end,r,turns,direction=-1):
 def fn(a,rad,q):
  t=(a-start)/(end-start);fade=min(1.,max(0.,t*18),max(0.,(1-t)*18))
  j=(q/tau*6+direction*turns*t)%1
  g=math.exp(-((j-.50)/.197)**2)
  return rad-r*.225*fade*g
 ring=[(start+(end-start)*i/89,r) for i in range(90)]
 spin(ring,n=144,mat='tube',texture=1.14,distort=fn)
helix(149,302,13.12,3.78)
helix(414,615,15.75,3.45)
for a,b,r,m in [(115,125.68,12.6,'jet'),(125,137,13,'ti'),(137,151,12.3,'frame'),(296,309,12.54,'frame'),(306,318,15,'blued'),
                 (317,332,14.3,'tube'),(328,355,15.7,'blued'),(353,418,14.95,'jet'),(612,624,15.7,'blued'),(623,646,16.6,'tube'),(644,664,19.65,'blued')]:
 cyl(a,b,r,m,be=.82,n=64)
for x,r in [(119,13),(122,14),(136,14.6),(139,13.3),(147,12.9),(296,13),(307,15.2),(315,15.5),(319,14.95),(327,16.3),(621,16),(644,17.1)]:
 cyl(x,x+1.48,r,'satin',be=.29,n=56)
for x in (366,410):
 cyl(x-4.25,x+4.25,17.36,'ember',n=48)
cyl(125,134,15.15,'frame',be=.74,n=8)
cyl(303,312,14.6,'frame',be=.8,n=10)
block(294.9,324,306.6,371.4,13,'frame',1.32,1.46)
block(295,358,307,363,13.45,'jet',.57,.88)
for s in (-1,1):
 stud(s,314.7,336,14.26,2.79)
# Reinforce the small side silhouettes and the underside ridge.
for sign in (1,-1):
 panel(sign,rect(318.2,304.8,334.1,327.6,2.1),3.85,7.83,'blued',1.1)
 panel(sign,rect(319.4,306,336,312,1.5),7.36,8.84,'frame',.55)
 stud(sign,322.5,318,7.68,2.95)
# small graphic loop visible before the crown
extr('',circ(314.2,306.6,7.5,14).difference(circ(314.2,306.6,5.95,14)),-2.0,2.0,'ti',.42)
block(311,313,317.1,331,3.5,'blued',.88,1.3)
cyl(313,335,5.2,'frame',314,0,.46,'y')
cyl(313,315,5.75,'satin',314,0,.53,'y')
cyl(329,333,6.6,'jet',314,0,.45,'y')
done()
start('03_CROWN','20 • twin-window dark crown')
# Sculpted blind windows. Continuous closed skin over a dark backing.
def recess(a,q):
 v=abs(((q+pi*.25)%(pi*.5))-pi*.25)*16
 u=min(abs(a-72.25),abs(a-96.4))
 return min(0.,max(u-4.9,v-6.25))+math.hypot(max(0.,u-4.9),max(0.,v-6.25))-3.3
def tip_shape(a,r,q):
 f=min(1.,max(0.,(.6-recess(a,q))/1.7))
 return r-6.5*f*f*(3-2*f)
X=[52.,53.5,55.6,57.5]+list(np.linspace(59,111,143))+[113.6,115.,116.3,117.3]
from surface import MA
m0=len(MA)
steps=208
spin([(a,14.25 if i in [0,len(X)-1] else 15.8 if i in [1,len(X)-2] else 16) for i,a in enumerate(X)],mat='frame',n=steps,distort=tip_shape)
for i in range(len(X)-1):
 for j in range(steps):
  dd=recess((X[i]+X[i+1])/2,(j+.5)*tau/steps)
  key='void' if dd<-.94 else 'jet' if dd<-.27 else 'frame'
  k=m0+2*(i*steps+j)
  MA[k:k+2]=[names.index(key)]*2
cyl(51.75,52.26,13.1,'jet',be=.2)
cyl(51.63,51.92,9.67,'void',be=.1)
cyl(54,56.14,16.24,'ti',be=.45)
cyl(116,119.23,14.67,'jet',be=.55)
done()
start('08_SIGHTS','30 • uninterrupted spine')
# Angled silhouette shoulders leading to the original folding pivots.
extr('',pol([(363,296),(373,280),(383,275),(396,275),(405,283),(410,289),(394,296)],1.52),-13.7,13.7,'frame',1.03)
for sign in (1,-1):
 panel(sign,pol([(365,290),(376,281),(389,281),(387,295),(368,295)],1.17),12,17.93,'frame',.71)
 panel(sign,pol([(371,286),(382,286),(377,293)],.78),17.71,18.38,'cut',.24)
 panel(sign,rect(375,287,378.6,288.24,.4),18.31,18.75,'ti',.21)
extr('',pol([(911,294),(925,282),(939,276),(944,282),(944,293)]),-13.8,13.8,'blued',.93)
# A small reduction at each end exposes the matching factory folding seats.
extr('',pol([(415,295),(424,291),(915,291),(927,297),(923,302),(423,302)],.84),-15.6,15.6,'frame',.7)
for i,x in enumerate(np.arange(424.7,916,14.63)):
 q=pol([(x,295.8),(x,289.8),(x+1.1,288.8),(x+8.2,288.8),(x+9.15,289.8),(x+9.15,295.8)],.42)
 if 0<i<=9:
  for s in (1,-1):panel(s,q,5.1,15.3,'blued',.52,side='plane',rim='satin',density=.87)
 else:extr('',q,-15.3,15.3,'blued',.52,side='plane',rim='satin',density=.87)
for x in (444,488,532):
 extr('',rect(x-1,-5.2,x+37,5.2,1.53),-296,-290.05,'jet',.76,mode='top')
 extr('',rect(x,-4.76,x+36,4.76,1.23),-290.25,-289.31,'void',.2,mode='top')
for x in (394.5,943.6):
 extr('',pol([(x-17.3,297),(x-15,287),(x-10,282),(x+7,282),(x+17,289),(x+20,297)],1.37),-17.5,17.5,'frame',1.51)
 for s in (-1,1):
  panel(s,rect(x-11,278,x+11,298,2),15.5,19.4,'blued',1.3)
  stud(s,x,286.1,19.6,6.25)
 for z in (-12,12):topscrew(x+6,z,282.9,2.4)
done()
for x,front in [(394.5,True),(943.6,False)]:
 start('08_SIGHTS','31 • front profile' if front else '32 • rear profile','WPN_FrontSight' if front else 'WPN_RearSight')
 extr('',pol([(x-9,284),(x-5,276),(x-5,269),(x+5,269),(x+5,276),(x+9,284)],1),-10,10,'blued',.83)
 # slim dark ring forms
 r=15.3 if front else 12.
 z=250.55 if front else 252.5
 o=circ(0,z,r,16).difference(circ(0,z,r-3.5,16))
 if not front:o=o.difference(box(-5.5,z-r-2,5.5,z-6.5))
 extr('',o,x-2.82,x+2.82,'blued',.51,rim='satin',mode='end')
 cyl(z+(r-2),278,4.5 if front else 3.35,'frame',x,0,.67,'y',32)
 if front:
  cyl(242,268,1.45,'jet',x,0,.54,'y',24)
  cyl(242,246,1.58,'satin',x,0,.15,'y',20)
 else:
  extr('',circ(0,z,4.3,12).difference(circ(0,z,2.65,12)),x-3.2,x+3.2,'ti',.29,mode='end')
  for s in [-1,1]:
   panel(s,pol([(4,z+1),(4,z-1),(13,z-2),(13,z+2)]),0,1,'jet',.25,mode=lambda a,b,d:(x+d,b,a*s))
  cyl(263,272,5.35,'blued',x,0,.55,'y',32)
 done()

start('05_GRIP','50 • swept dual density grip')
grip=pol([(895,397),(906,391),(946,386),(955,380),(979,380),(979,390),(971,396),(966,407),(966,419),(975,435),(1006,481),(1028,531),(1027,536),(957,564),(950,560),(952,549),(946,531),(928,483),(914,455),(905,447),(897,447),(892,440)],3.1)
extr('',grip,-17.8,17.8,'handle',4.03,side='mesh',rim='handle',density=1.26)
for s in (1,-1):
 panel(s,pol([(904,401),(950,401),(948,405),(911,405),(908,409),(908,442),(910,446),(904,446)],1.5),16.5,18.24,'orange',.54)
 panel(s,pol([(910,404),(950,404),(950,415),(934,421),(928,435),(932,449),(916,444),(911,439)],2.12),17.6,18.44,'handle',.4)
 panel(s,path([(964,441),(991,478),(1015,523)],7.6),16.9,18.4,'rubber',.58)
 panel(s,path([(925,468),(941,503),(954,538)],5.4),16.5,18.45,'rubber',.46)
 inset=pol([(933,451),(956,440),(963,446),(1007,524),(1004,530),(969,544),(964,537),(945,487)],5.3)
 panel(s,inset.buffer(2.1,join_style='round',quad_segs=3),16.9,19.18,'jet',.82)
 panel(s,inset,18.99,19.73,'carbon',.32)
 for i in range(18):
  v=i/17; x=964+48*v;y=446+76*v
  panel(s,path([(x+1.7,y-1),(x+6.3,y-3.2)],1.28),17.91,18.73,'jet',.22,density=.82)
 panel(s,pol([(958,547),(1019,522),(1020,527),(961,551)],1.1),17.3,18.1,'jet',.27)
 panel(s,pol([(982,545),(1005,535),(1007,540),(983,550)],1),17.63,18.35,'orange',.29)
 stud(s,961,555,17.83,2.65)
extr('',pol([(951,554),(1026,524),(1029,533),(1024,539),(956,565),(951,561)],2),-18.35,18.35,'rubber',1.5)
for s in [1,-1]:panel(s,pol([(981,546),(1006,535),(1008,540),(982,551)],.82),18.23,18.82,'orange',.23)
done()
start('06_STOCK','60 • saddle and paired dark struts')
o=pol([(975,316),(1045,319),(1053,329),(1050,377),(1041,384),(986,382),(973,391)],2)
extr('',o,-21.5,21.5,'frame',2.2)
for s in (1,-1):
 panel(s,pol([(984,321),(1019,321),(1010,341),(1002,352),(960,352),(972,342)],1),20.3,24.62,'ti',1.35)
 panel(s,pol([(958,350),(1005,350),(1001,365),(997,373),(965,374),(946,385),(936,384),(949,372)],2.6),19.5,25.6,'blued',1.02)
 panel(s,rect(953,362,1022,371,3),24.25,28.73,'jet',1.1)
 panel(s,rect(958,362.6,1011,367,2),28.46,29.18,'ti',.34)
 panel(s,pol([(1022,320),(1046,320),(1052,330),(1051,370),(1044,380),(1001,380),(1001,363)],1.56),21,26,'satin',2.04,rim='upper',side='frame')
 panel(s,rect(1034,346,1043,360,2),25.8,26.83,'cut',.35)
 for j in range(3):panel(s,rect(1035.5,348+j*3,1041.5,349.6+j*3,.49),26.72,27.02,'orange',.09)
 panel(s,rect(1009,377,1041,389,3),12.1,16.59,'ember',1.5)
 panel(s,rect(1016,379,1035,386,2.9),16.34,17.22,'blued',.32)
cyl(1048,1251,15.6,'tube',339,be=1.6,n=64)
cyl(1044,1064,16.45,'blued',339,be=.82)
cyl(1234,1257,16.8,'jet',339,be=.92)
for s in (-1,1):
 cyl(1041,1222,4.6,'tube',367,s*29.7,.63,n=36)
 panel(s,pol([(1025,355),(1046,355),(1051,359),(1051,372),(1048,376),(1027,376)],1.5),19.6,30.38,'frame',1.4)
 panel(s,pol([(1198,358),(1205,353),(1222,353),(1232,361),(1232,374),(1202,377)],2.4),18.15,30.7,'blued',1.)
 panel(s,rect(1202,358,1211,364,.9),30.42,31.11,'orange',.29)
 stud(s,1222,366,30.68,3.16)
 for x in [1044,1082,1206]:cyl(x,x+5,5.27,'ti',367,s*29.7,.43,n=36)
for z in (-14.,14.):
 extr('',rect(1031,z-1.8,1038,z+1.8,.51),-321,-319.45,'ember',.29,mode='top')
# Two actual cutouts in the broadside shoulder silhouette
o=pol([(1208,318),(1248,319),(1263,334),(1272,346),(1276,383),(1267,445),(1263,476),(1259,483),(1239,483),(1235,478),(1222,425),(1213,398),(1205,382),(1199,362)],3.1)
h1=pol([(1219,386),(1253,387),(1250,401),(1235,415),(1227,410)],4.55)
h2=pol([(1236,428),(1251,413),(1253,418),(1247,465),(1241,467)],2.77)
extr('',cuts(o,[h1,h2]),-18.3,18.3,'frame',1.82,side='jet',rim='plane')
for s in [1,-1]:
 panel(s,cuts(o.buffer(-1.45),[h1.buffer(1.16),h2.buffer(1.16)]),17.8,20.4,'blued',1.01,side='frame',rim='ti')
 panel(s,pol([(1190,336),(1202,324),(1223,322),(1218,344),(1216,363),(1223,379),(1200,378)],2.4),12,20.6,'jet',1.29)
 panel(s,pol([(1194,332),(1207,328),(1214,328),(1208,351),(1194,355)],2.1),19.7,21.47,'cut',.83)
 panel(s,rect(1198,335,1210,340,.9),21.3,21.92,'orange',.3)
 for rad,p0,p1,m in [(11.2,18.4,21.67,'frame'),(9.5,21.52,22.56,'satin'),(8.73,22.42,23.5,'jet'),(6.63,23.45,23.88,'void')]:
  cyl(p0*s,p1*s,rad,m,1257,366.5,.47,'z',48)
 stud(s,1218,366,20.44,3.24)
 pad=pol([(1255,316),(1274,317),(1286,328),(1289,349),(1288,456),(1284,476),(1277,482),(1259,482)],5)
 panel(s,pad,19.4,22.1,'rubber',1.27)
 panel(s,rect(1267,330,1270,471,1.38),22,22.58,'mesh',.21)
extr('',pol([(1252,316),(1273,315),(1286,325),(1288,338),(1288,458),(1285,476),(1277,482),(1252,482)],4),-21.5,21.5,'rubber',2.65)
for i in range(21):
 y=333+6.55*i
 block(1285,y,1290.3,y+3.5,19.4,'rubber',.53,1.03)
done()
start('07_CHEEK','70 • forged carbon cheek panel')
extr('',pol([(1084,309),(1230,309),(1236,315),(1236,337),(1224,346),(1203,346),(1191,336),(1103,336),(1089,325)],3.25),-20.85,20.85,'carbon',3.52,side='carbon',rim='carbon',density=1.19)
for s in (-1,1):
 panel(s,pol([(1086,311),(1231,311),(1234,316),(1234,328),(1210,328),(1193,335),(1109,335),(1092,326)],3.2),19.5,22.22,'carbon',1.25,density=1.2)
 panel(s,pol([(1105,334),(1179,334),(1186,339),(1111,339)]),16.4,19.5,'jet',.9)
done()

# The smoke-tinted display stack uses stylised copper fins behind an optical
# skin. All of the visible details follow the magazine's existing animation group.
start('04_MAG','40 • smoked polymer shell','WPN_SOCKET_Magazine')
def bez(ps,t):return (1-t)**3*np.array(ps[0])+3*t*(1-t)**2*np.array(ps[1])+3*t*t*(1-t)*np.array(ps[2])+t**3*np.array(ps[3])
def uv_mag(u,t):
 left=bez([(686,374),(672,457),(651,528),(600,595.5)],t)
 right=bez([(785,374),(794,461),(744,562),(681,650.5)],t)
 return left*(1-u)+right*u
def mp(u0,u1,t0,t1,steps=16):
 return pol([tuple(uv_mag(u0,t)) for t in np.linspace(t0,t1,steps)]+[tuple(uv_mag(u1,t)) for t in np.linspace(t1,t0,steps)])
q=mp(0,1,0,1,32)
for s in [-1,1]:
 # Semi-transparent 4K window with a raised perimeter and moulded ribs
 panel(s,q,18.74,19.77,'transparent',.34,density=1.23)
 for u0,u1,t0,t1 in [(.024,.063,.055,.981),(.938,.979,.055,.981),(.062,.939,.055,.075),(.062,.939,.957,.981)]:
  panel(s,mp(u0,u1,t0,t1,22 if t1-t0>.5 else 2),19.41,20.12,'rim',.29)
 for u,width in [(.08,.011),(.115,.009),(.881,.011),(.92,.008)]:
  panel(s,mp(u,u+width,.09,.93),19.62,20.22,'rim',.21)
 for t in [.14,.16,.775,.803,.868,.898,.916]:
  panel(s,mp(.046,.951,t,t+.0065,3),19.54,20.35,'rim',.24)
 for t in np.arange(.786,.927,.018):
  panel(s,mp(.14,.85,t,t+.0031,2),19.53,20,'rim',.16)
 for i in range(4):
  panel(s,mp(.166+.134*i,.183+.134*i,.827,.861,2),19.87,20.5,'rim',.17)
 panel(s,mp(.02,.99,.064,.111,3),19.66,20.54,'rim',.39)
for u0,u1 in [(0,.04),(.966,1)]:
 extr('',mp(u0,u1,.0,1,27),-19.55,19.55,'rim',.84,side='rim')
extr('',mp(.032,.97,0,1),-4.39,4.39,'trough',1.46)
extr('',mp(.022,.978,.762,1),-15.12,15.12,'mesh',1.4)
extr('',mp(-.04,1.035,.948,1.016,4),-22,22,'blued',1.78,side='handle')
for s in (-1,1):
 panel(s,mp(-.01,1,.958,1.002,3),21.77,22.56,'frame',.33)
 panel(s,mp(.06,.83,.963,.997,3),22.4,22.9,'jet',.22)
 panel(s,mp(.91,.98,.97,.993,2),22.65,23.15,'orange',.22)
for i,t in enumerate(np.linspace(.117,.724,11)):
 a=uv_mag(.067,t);b=uv_mag(.946,t+.012)
 unit=(b-a)/np.linalg.norm(b-a)
 def form(ph,y,z):
  h=a*(1-ph/100)+b*(ph/100)
  return h[0]-unit[1]*y,h[1]+unit[0]*y,z
 for s in (-1,1):
  def curve(p,y,z):return form(p,y*.91,z*.91+s*10.88)
  spin([(1,1.4),(7,3.45),(17,4.32),(20,5.3),(24,6.81),(94,7.43),(95,6.1),(97,6.12),(98,7.5),(100,7.4)],axis=curve,n=32,mat='gilt',sides=['copper','copper','copper','trough','gilt','gilt','trough','gilt','gilt'],texture=.8)
done()
finish()
