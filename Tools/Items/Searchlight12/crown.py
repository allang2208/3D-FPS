group("12    •    后置提手    |    Handle",head)
for s in (-1,1):
    # Cast saddle is cut to a shallow arc over the aft fin stack.
    prof=[(80,119),(93,105),(116,86),(126,67),(133,63),(141,72),(141,118),(138,124),(80,124)]
    pts=soften([(s*u,v) for u,v in prof],3.15)
    prism("Handle  /  跨肋耳座",at(110),F,pts,59,hard,1.58)
    pad("Handle  /  橡胶隔垫",(s*117,110,490.3),U,47.65,79,5.47,5.77,rubber,.87)
    pad("Handle  /  压板",(s*118,110,494.5),U,46,77,4.1,6.98,edge,1.33)
    for yy in (80.9,139.1):
        socket("Handle lock",(s*123,yy,498.1),U,4.68,nickel)
    box("Handle  /  根套",(s*133.3,110,498.55),(16.64,41.9,11.6),cast,2.33)
fillet_bar("Handle  /  折弯扁带",[(-133.4,485),(-133.4,565),(133.4,565),(133.4,485)],31,11.95,31.74,110,edge,2.16)
# The rubber overmould has four concave finger scallops and rounded ends.
shape=[(-86,579),(-90,577.7),(-91.5,574.23),(-91.5,553.34),(-89.15,549.35),(-85.6,548)]
for i in range(4):
    for j in range(25):
        t=j/24
        shape.append((-76+i*38+38*t,548.1+5.83*(sin(t*pi))**2))
shape.extend([(85.6,548),(89.15,549.35),(91.5,553.34),(91.5,574.23),(90,577.7),(86,579)])
# Shared endpoints belong to a single edge.
shape=[v for i,v in enumerate(shape) if i==0 or v!=shape[i-1]]
prism("Grip  /  四指槽软胶提把",(0,110,0),F,shape,46,rubber,2.6)
for s in (-1,1):
    pad("Grip  /  端箍",(87.96*s,110,563.6),R,45.91,30.75,6,4.31,abs_m,1.12)
    pad("Grip  /  端面",(90.32*s,110,563.6),R,42.8,27.71,5.6,1.15,hard,.51)
    pipe("Grip  /  接合线",[(-85,110+s*22.86,572.6),(85,110+s*22.86,572.6)],.35,abs_m)
group("13    •    顶部光学筒    |    Optical tube",head)
# Transverse saddle sits on the two uppermost long fins.
prism("Top  /  梯形支柱",(0,0,0),R,soften([(-42,526),(1,526),(1,565),(10,572),(-52,572),(-42,565)],1.92),28.1,cast,1.21)
box("Top  /  座板",(0,-20.72,576.78),(35.36,80.26,10.55),hard,1.34)
box("Top  /  上压板",(0,-20.72,584),(30.46,80.18,6.72),edge,.91)
box("Top  /  铸座",(0,-20.72,596.47),(35.26,80.32,18.63),cast,1.65)
for s in (-1,1):
    f=R if s==1 else L
    for yy in (-49.6,7.2):
        socket("Top bracket",(17.98*s,yy,595.69),f,5.88,edge)
    box("Top  /  饰线",(s*17.88,-20.72,581.1),(1.12,72.51,1.24),knurl,.36)
optic=V((0,0,614.1))
def eye(y):return optic+Y*y
turn("Optical unit  /  筒壳",optic,B,[(0,-96),(11,-96),(13,-91),(13,-82),
 (12.16,-79.2),(12.16,-65),(11.4,-63),(11.4,-20),(13,-18.6),(13,28.5),
 (11,29.8),(9.25,30),(9.25,49),(0,49)],hard,96,.52)
turn("Objective  /  前遮光罩",optic,F,[(10,79),(14.2,79),(15.6,80.63),(15.6,82),
 (16.58,82.83),(16.58,100.5),(15.9,102.16),(14.99,102.6),(12.18,102.6),
 (11.84,101.54),(11.84,96.5),(10.04,95.1)],cast,112,.39)
tor("Objective  /  外边",eye(-101.92),F,15.88,.5,knurl)
tor("Objective  /  内圈",eye(-96.77),F,10.82,.56,nickel)
turn("Objective  /  弧面镀膜",optic,F,[(0,95.65),(10.8,95.65),(10.95,96.32),
  (10.19,97.12),(8,97.92),(5.8,98.51),(3.18,98.91),(0,99.1)],smoke,96,0,True)
washer("Objective  /  压盖",eye(-70.98),F,10,14.17,20.36,cast,.85)
for q in (-81,-79,-62.55,29,42):
    tor("Tube  /  合模圈",eye(q),B,13.95 if q<-65 else (12.17 if q<30 else 9.3),.56,knurl,72)
turn("Eyecup  /  后橡胶眼罩",optic,B,[(7,38),(10,38),(10.36,41.3),(9.51,43.16),(9.51,47.65),
 (11.42,50.62),(14.1,53.91),(14.1,55.6),(13.18,56.11),(10.5,56.11),(7,51.31)],rubber,96,.4)
cyl("Eyecup  /  后镜面",eye(49.36),B,8.4,2.04,smoke,.74)
flutes("Eyecup  /  滚纹",eye(35.9),B,9.22,11.29,40,1.12,knurl)
for yy,r,h in ((-8.55,6.52,7.58),(16.27,10.6,9.28)):
    cyl("Top  /  旋钮座",(0,yy,627),U,r*.79,9.25,hard,.49,56)
    cyl("Top  /  旋钮",(0,yy,639.15-h/2),U,r,h,abs_m,.71,60)
    flutes("Top  /  旋钮滚花",(0,yy,639.15-h/2),U,r-.15,h-.43,36,.65,knurl)
    cyl("Top  /  薄盖",(0,yy,639.21),U,r*.81,.84,cast,.24,60)
cyl("Side  /  微调座",(14.8,-9.3,614.6),R,6.86,16,hard,.5,64)
cyl("Side  /  微调盘",(21.1,-9.3,614.6),R,8.42,9.9,cast,.65,72)
flutes("Side  /  滚纹",(21.1,-9.3,614.6),R,8.32,8.65,38,.59,hard)
