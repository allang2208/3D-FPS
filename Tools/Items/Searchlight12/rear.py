group("10    •    尾舱散热器    |    Rear casting",head)
def rear(u,v,y):
    return C+loc(B,u,v,y)
turn("Back  /  压铸圆盖",C,B,[(0,140),(147,140),(153,141),(157.5,143.3),(159.5,145.74),
  (160,150.2),(159.3,152.73),(156.6,154.45),(148,155),(0,155)],cast,216,.52)
tor("Back  /  合壳密封",at(147.34),B,159.86,1.39,black,224)
tor("Back  /  抛边",at(153.7),B,157.45,.88,edge,224)
cyl("Back  /  筋底",at(155),B,154.1,2.62,hard,.78,208)
for s in (-1,1):
    for i in range(-4,5):
        u=i*17
        h=sqrt(151**2-u**2)-107
        pad("Back  /  上下散热鳍",rear(u,s*(107+h*.5),161.3),B,5.32,h,1.9,11.63,cast,.96)
    for i in range(-5,6):
        v=i*16.32+1.2
        length=sqrt(151.2**2-v*v)-105
        pad("Back  /  横向散热鳍",rear(s*(105+length/2),v,161.7),B,length,5.35,1.82,12.65,cast,.87)
# A waisted outline is continuous through the four enlarged corner pads.
half=[(0,118.5),(97.4,118.5),(109,113.8),(125.8,94.6),(125.8,84),(114,65),
      (114,-79.3),(124.5,-97),(121.8,-110.7),(100,-130.55),(91,-131.7),(80,-127.1),(0,-127.1)]
perimeter=soften(half+[(-x,z) for x,z in reversed(half[1:-1])],8.4,8)
def resized(poly,scale):
    return [V((u*scale,v*scale)) for u,v in poly]
prism("Rear  /  一体压框底座",at(160),B,resized(perimeter,1.018),21,black,1.34)
prism("Rear  /  异形面框",at(169.3),B,perimeter,13.7,cast,1.64)
pipe("Rear  /  压框外包边",[rear(p.x,p.y,175.54) for p in resized(perimeter,.986)],.97,edge,True)
for s in (-1,1):
    for u,v in [(108*s,91.55),(100*s,-110.2)]:
        a=rear(u,v,176.45)
        cyl("Rear  /  沉孔",a,B,10.22,2.02,black,.45,68)
        washer("Rear  /  护圈",a+Y*1.06,B,6.7,9.4,1.24,nickel,.36,64)
        socket("Rear  /  四角内六方",a+Y*2.35,B,7.08,steel)
# The upper blades terminate in a single inset with a thick rubber seam.
pad("Rear  /  上部沉台",rear(0,48.8,176.32),B,191,105.5,13,2.24,black,.86)
frame("Rear  /  格栅胶框",rear(0,49,177.7),B,191,105.5,13,3.5,3.51,hard,.71)
for sign in (-1,1):
    pad("Back  /  End cheek",rear(sign*85.23,48.7,180.65),B,13.9,98.5,5.35,8.71,cast,1.32)
for i in range(-6,7):
    u=i*12.93
    h=98.4-4.4*(abs(i)/6)**2
    pad("Back  /  Raised vane %02d"%(7+i),rear(u,48.71,181.3),B,6.02,h,1.8,10.35,cast,1.07)
    if i!=6:
        pad("Back  /  Narrow vane %02d"%(7+i),rear(u+6.45,49.2,179.26),B,2.34,h-.61,1.01,6.73,hard,.53)
# Side clamps on the seam of the rear casting.
for s,f in ((1,R),(-1,L)):
    for z in (322,455):
        a=V((s*127,161,z))
        pad("Latch  /  固定板",a,f,33,21,3.7,13.6,hard,.89)
        pad("Latch  /  活舌",a+X*s*7.3+Y*4,f,26.3,14.1,2.4,6.52,cast,.7)
        for dz in (-6.3,6.3):
            cyl("Latch  /  销轴",a+X*s*10.52+Y*13+Z*dz,f,2.7,8.72,nickel,.52,40)
        path=soften([(155,-7.8),(182,-7.8),(185,-4.5),(185,4.5),(182,7.8),(155,7.8)],2,5,False)
        pipe("Latch  /  弹性卡丝",[(s*139,p.x,z+p.y) for p in path],1.79,nickel)
group("11    •    开关及防尘盖    |    I/O",head)
service=soften([(-96,-6.75),(96,-6.75),(96,-88),(79,-110.6),(-79,-110.6),(-96,-88)],10,8)
prism("I/O  /  斜角凹底",at(176.5),B,service,1.92,abs_m,.7)
pipe("I/O  /  下舱密封",[rear(p.x,p.y,177.21) for p in service],1.65,black,True)
pipe("I/O  /  内倒角",[rear(p.x*.984,p.y*.972-1.68,177.3) for p in service],.66,edge,True)
def lettering(text,p,size,angle):
    data=bpy.data.curves.new("Legend  |  "+text,'FONT')
    data.body=text
    data.align_x='CENTER';data.align_y='CENTER'
    data.size=size*mm;data.extrude=.064*mm;data.bevel_depth=.028*mm;data.bevel_resolution=2
    return attach("Legend  |  "+text,data,p,enamel,rot('X',angle)@M(B).transposed())
for idx,u in enumerate((-60.6,-4.75)):
    centre=rear(u,-59.35,178)
    pad("Rocker  /  绝缘口",centre,B,54.23,69.8,3.43,4.26,black,1.27)
    frame("Rocker  /  安装边框",centre+Y*3.24,B,51.4,66.92,3.93,4.67,7.1,hard,.9)
    pad("Rocker  /  凹槽",centre+Y*2.25,B,43.77,60,4.3,3.8,rubber,.77)
    # Radiused rectangular paddle and separate inset touch surface.
    angle=-6.5
    f=tuple(rot('X',angle)@a for a in B)
    pivot=centre+Y*6.15+Z*.92
    pad("Rocker  /  翘板",pivot,f,36.2,48.9,3.71,8.92,abs_m,1.62)
    pad("Rocker  /  触面",pivot+f[2]*4.12,f,33.85,41.86,2.8,1.51,cast,.71)
    def sym(a,b):return pivot+loc(f,a,b,4.98)
    if idx==0:
        pipe("Power  /  I",[sym(0,8.7),sym(0,17.5)],.57,enamel)
        pipe("Power  /  Ring",[sym(4.13*sin(t),-8.88+4.13*cos(t)) for t in [radians(19+322*i/44) for i in range(45)]],.48,enamel)
        pipe("Power  /  Stem",[sym(0,-9.8),sym(0,-3.46)],.5,enamel)
    else:
        lettering("MOD",sym(0,13.1),8.75,angle)
        lettering("MOOS",sym(0,-9.1),8.09,angle)
# Boot, integral pull tab, hinge and raised branched device symbol.
u,v=61,-57
a=rear(u,v,177.55)
turn("Boot  /  防尘盖底座",a,B,[(0,0),(31.15,0),(32.27,.88),(32.27,4.05),(31,5.75),
  (28.53,6.56),(0,6.56)],hard,112,.49)
pad("Boot  /  拉耳",a+Y*5.26-Z*29.54,B,20.45,31.6,9.41,6.8,rubber,1.47)
pad("Boot  /  铰耳",a+Y*5.81+Z*27.6,B,16.89,22.6,3.31,8.53,rubber,1.16)
for j in (-1,1):
    pad("Boot  /  固定耳",a+X*10.6*j+Y*3.7+Z*34,B,5.84,10.78,2.43,7.59,hard,.8)
cyl("Boot  /  横销",a+Y*7.72+Z*37.1,R,2.05,25.6,nickel,.34,36)
cyl("Boot  /  软胶面盖",a+Y*7.7,B,26.43,6.53,rubber,1.4,112)
tor("Boot  /  盖缘",a+Y*10.5,B,24.92,.66,abs_m,108)
def stamp(x,z):
    return a+loc(B,x,z,10.98)
sweep("Boot  /  USB 浮印",[[stamp(-13,0),stamp(13,0)],
 [stamp(-8,0),stamp(-3,5.7),stamp(4,5.7)],
 [stamp(-4,0),stamp(2,-5.6),stamp(7.8,-5.6)]],.86,abs_m)
cyl("Boot  /  Seal dot",stamp(-13,0),B,2.14,1.47,abs_m,.31,36)
cyl("Boot  /  Seal dot",stamp(4,5.7),B,1.61,1.47,abs_m,.28,32)
pad("Boot  /  Seal square",stamp(7.8,-5.6),B,3.19,3.19,.49,1.4,abs_m,.28)
prism("Boot  /  Seal tip",stamp(13,0),B,[(-2,2.7),(-2,-2.7),(3.48,0)],1.56,abs_m,.25)
