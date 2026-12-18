# Surrounding ornaments retained from the approved base illustration.
from surface import *
def trim():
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
