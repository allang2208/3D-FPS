"""R3 shared game prop. Local illustration coordinates, decorative exteriors only."""
import surface as S
from surface import *
S.parts={name:0 for name in ['01_Seat','02_Spines','03_Frame','04_Inlay','05_Cheek','06_Heel','07_Edges','08_Bridge']}
S.palette['jet']=((36,39,43),.424,1,'metal')
S.palette['cut']=((19,20,22),.54,0,'poly')
S.palette['void']=((9,10,11),.73,0,'poly')
S.palette['frame']=((51,55,59),.37,1,'metal')
S.palette['tube']=((44,47,49),.308,1,'metal')
S.palette['edge']=((81,85,89),.31,1,'metal')
S.palette['satin']=((64,68,71),.32,1,'metal')
S.palette['flute']=((29,31,34),.48,1,'metal')
S.palette['polymer']=((44,46,49),.54,0,'poly')
S.palette['handle']=((49,47,45),.53,0,'poly')
S.palette['rubber']=((28,29,30),.718,0,'rubber')
S.palette['orange']=((191,95,32),.41,0,'poly')
S.palette['mesh']=((38,40,42),.607,0,'rubber')
S.palette['pearl']=((186,184,169),.465,0,'poly')
S.names=list(S.palette)
def ring(s,x,y,d,h,r,opening,m,b=.13,dens=1.):
    panel(s,circ(x,y,r,12).difference(circ(x,y,opening,12)),d,h,m,b,side='jet',density=dens)
def bolt(s,x,y,z,r=2.):
    # Captive fastener and recessed hex medallion with a rounded outer edge.
    def pin(a,b,w,mat,n=32):
        cyl(s*(z+a),s*(z+b),r*w,mat,x,y,min(.11,r*.057),'z',n,1.05)
    pin(-.32,.065,1.17,'cut')
    pin(.015,.145,1.025,'edge')
    pin(.06,.225,.93,'jet')
    pin(.13,.297,.79,'satin')
    hexagon=pol([(x+.373*r*cos(j*pi/3+.26),y+.373*r*sin(j*pi/3+.26)) for j in range(6)])
    panel(s,circ(x,y,.78*r,9).difference(hexagon),z+.268,z+.52,'frame',.096,rim='satin',side='jet')
    pin(.286,.321,.38,'void',6)
def strip(s,points,width,d,depth,mat,**kw):
    panel(s,path(points,width),d,d+depth,mat,min(depth*.35,.112),**kw)
def sleeve(seq,m,y=28.5,n=64):
    spin(seq,y,0,'x',n,'jet',m,texture=1.12)
def form(shape,dep,mat,b,**kw):
    round_form(shape,-dep,dep,mat,b,**kw)
def inset(s,shape,d0,d1,m,r,**kw):
    curved_plate(s,shape,d0,d1,m,r,**kw)
def slot(s,x,y,w,h,z,m,r=.4):
    panel(s,rect(x,y,x+w,y+h,r),z,z+.18,m,.066,density=1.2)
start('01_Seat','01 • Graphite saddle')
# Preserve the R3.1 host overlap. Gentle shoulders take the place of square blocks.
seat=cubic_loop((5.5,9.2),[(5.5,8.1,6.2,7.5,7.2,7.5),(14.76,7.5),(17.68,7.5,18.1,8.08,19.1,10.2),
 (20.9,15.8),(21.4,22.8),(21.4,37.4),(18.42,44.72),(17.5,48.25,15.78,49.5,12.5,49.5),(7.1,49.5),(5.99,49.5,5.5,48.73,5.5,47.95)])
form(seat,16.12,'frame',1.46,depth=3.10,rim='satin')
form(rect(6.72,8.64,8.18,48.12,.5),16.36,'jet',.29)
for s in (-1,1):
    inset(s,pol([(9.18,12.1),(16.4,12.1),(19.1,18.6),(19.1,37.6),(15.45,45.87),(9.18,45.87)],1.44),15.1,16.52,'jet',.60,rim='tube')
    bolt(s,13.82,18.45,16.57,2.44);bolt(s,13.82,38.03,16.57,2.44)
    for i in range(3):strip(s,[(11.8,25.5+i*2.67),(16.62,24.0+i*2.67)],.82,16.48,.22,'cut',rim='tube')
sleeve([(18.8,11.93),(20.1,12.88),(22.91,12.88),(23.42,12.44),(24.1,12.44),(24.63,12.75),(26.05,12.75),(26.37,12.51),(26.38,11.74),(27.18,11.74),(27.31,12.31),(28.3,12.31),(29.1,11.2)],
       ['jet','tube','satin','flute','satin','frame','edge','jet','cut','tube','satin','frame'])
done()
start('02_Spines','02 • Twin rails')
sleeve([(23,10.42),(29.15,11.28),(35.61,11.28),(36.,11.05),(37.31,11.05),(37.72,11.25),(140.7,11.25),(141.21,11.15),(151.,11.15),(152.5,11.8),(162.,11.8)],['tube','tube','edge','jet','satin','tube','satin','tube','jet','frame'])
sleeve([(29.,11.36),(29.17,11.67),(30.42,11.67),(30.69,11.36)],['jet','satin','jet'])
sleeve([(55.4,3.78),(55.91,4.62),(57.8,5.68),(59.42,5.92),(61.17,5.92),(61.54,5.72),(62.21,5.72),(62.54,5.96),(64.3,5.96),(64.73,5.65),(145.2,5.65),(146.3,6.2),(155.9,6.2)],['jet','tube','frame','frame','satin','jet','satin','tube','edge','satin','frame','tube'],46.)
for x in (69.2,77.31,85.42,93.53,101.64,109.75,117.86,125.97,134.08):
 sleeve([(x,5.64),(x+.07,5.69),(x+.56,5.69),(x+.62,5.64)],['tube','jet','tube'],46.,40)
sleeve([(143.7,5.64),(144.7,6.38),(148,6.38),(148.4,6.13),(149.85,6.13),(150.23,6.61),(156,6.61)],['tube','frame','satin','jet','edge','frame'],46.)
sleeve([(144.66,11.1),(145.66,11.69),(148.32,11.69),(148.43,11.44),(149.56,11.44),(149.92,12.18),(157.22,12.18)],['frame','frame','satin','jet','satin','frame'])
for s in (-1,1):
 for n in range(11):
    x=39.45+n*3.3
    strip(s,[(x,28.03),(x,28.83+(n%5==0)*1.13)],.28,11.02,.298,'satin',density=.82)
 strip(s,[(72.0,28.4),(75.53,28.4)],.53,11.12,.21,'orange')
done()

start('03_Frame','03 • Twin aperture shell')
# Both apertures are open through the mesh, with independent rolled inner rims.
outline=cubic_loop((153.02,20.2),[(153.02,16.72,155.2,15.62,159,15.62),(218.,15.62),(221.42,15.62,223.12,17.82,223.12,20.26),
 (223.12,114.5),(223.12,118.,221.73,119.26,218.,119.26),(154.92,116.31),(151.38,116.21,150.44,114.96,150.44,112.86),(150.44,106.98),
 (150.44,102.91,152.,102.19,154.91,101.36),(171.76,96.72),(177.22,95.23,179.21,91.76,179.21,85.52),
 (179.21,58.14),(179.21,54.99,177.3,53.36,174.54,53.1),(156.86,51.85),(153.87,51.65,153.02,50.03,153.02,47.54)])
window=cubic_loop((188.2,58.31),[(188.2,55.06,189.16,53.71,192.38,53.71),(208.66,53.71),(211.4,53.71,212.18,55.22,212.18,58.11),(212.89,84.96),(212.89,88.81,211.4,90.66,207.78,90.66),(194.34,90.48),(190.73,90.48,188.2,88.36,188.2,84.73)])
heel=cubic_loop((163.29,110.36),[(160.35,110.23,159.93,107.47,162.96,106.51),(189.24,98.47),(192.3,97.52,195.42,97.43,198.23,97.43),(209.7,97.43),(212.33,97.43,213.27,98.94,213.27,101.64),(213.46,108.35),(213.53,111.04,212.77,112.54,210.15,112.47)])
heelHole=circ(155.6,111.56,2.37,10)
shape=outline.difference(sh.union_all([window,heel,heelHole]))
form(shape,11.88,'frame',1.19,side='jet',rim='satin',depth=2.27,segments=8,density=1.22)
for s in [-1,1]:
 for cutout in (window,heel):
    collar=cutout.buffer(2.92).difference(cutout.buffer(1.42))
    inset(s,collar,11.46,12.21,'tube',.355,side='flute',rim='satin',segments=4,density=1.3)
 ring(s,155.6,111.56,11.25,12.36,3.63,2.37,'tube',.21)
 ring(s,155.6,111.56,12.28,12.57,3.12,2.37,'satin',.09)
 strip(s,[(183.74,59.94),(183.74,83.03),(183.12,87.33)],1.16,11.67,.44,'flute',rim='tube')
 for i in range(6):
    strip(s,[(215.95,62.55+3*i),(217.69,61.7+3*i)],.77,11.7,.42,'flute',rim='tube')
 for x in [166,193,204]:
    strip(s,[(x,112.39+(x-166)*.043),(x+6.20,112.67+(x-166)*.043)],.66,11.68,.363,'flute')
done()

start('04_Inlay','04 • Recessed side panels')
for s in (-1,1):
 # Swept front and back fillets, retained three short diagonal lands.
 collar=pol([(154.12,18.04),(164.82,18.04),(168.87,39.4),(168.87,48.01),(166.56,50.51),(154.12,50.09)],1.38)
 inset(s,collar,10.76,13.13,'jet',.73,depth=.93,rim='tube')
 cap=pol([(155.08,19.14),(163.41,19.14),(166.98,39.33),(166.98,47.3),(165.25,49.01),(155.08,48.75)],1.14)
 inset(s,cap,12.73,13.86,'frame',.54,rim='satin')
 bolt(s,161.33,24.49,13.86,2.42);bolt(s,160.04,43.84,13.86,2.42)
 for i in range(4):strip(s,[(157.8,31.1+i*1.85),(162.8+i*.3,31.1+i*1.85)],.8,13.68,.365,'jet',rim='tube')
 for i in range(3):
    x=166.72+i*4.36
    strip(s,[(x,21.91),(x+4.22,42.41)],3.48,11.39,.78,'flute',rim='jet')
    inset(s,pol([(x-1,20.53),(x+1.1,20.53),(x+5.81,42.33),(x+3.42,42.33)],.8),11.81,13.23,'frame',.55,rim='satin',segments=4)
 panelShape=pol([(178.37,21.16),(210.8,21.16),(213.27,23.95),(213.27,37.43),(209.1,42.21),(183.37,42.21)],1.98)
 inset(s,panelShape,11.45,12.55,'tube',.47,side='jet',rim='satin')
 inset(s,panelShape.buffer(-.83,join_style='mitre'),12.18,12.67,'cut',.20,rim='jet')
 inset(s,panelShape.buffer(-1.71,join_style='mitre'),12.37,12.92,'jet',.25,depth=.21,rim='frame')
 bolt(s,206.98,30.91,12.92,2.68)
 # A narrow indexed strip and a flush serial field.
 strip(s,[(184.01,33.94),(200.56,33.94)],.29,12.84,.17,'satin')
 slot(s,184.36,35.17,5.42,.91,12.83,'orange')
 for j in range(6):slot(s,191.18+j*1.62,35.17,.68,.91,12.83,'satin',.13)
 strip(s,[(178.31,47.52),(212.28,47.52)],2.1,11.72,.48,'jet',rim='satin')
 strip(s,[(178.63,47.72),(212.13,47.72)],.75,12.12,.24,'cut')
 for x,y,r in [(217.88,20.44,1.43),(216.75,48.21,1.72),(183.2,94.,1.41),(216.98,114.82,1.58)]:
    bolt(s,x,y,11.88,r)
done()
start('05_Cheek','05 • Sculpted cheek panel')
shell=cubic_loop((87.66,16.06),[(89.19,12.13),(90.38,10.15,92.08,9.95,94.43,9.86),(170.65,8.58),(175.93,8.49,178.76,9.12,181.64,11.43),(184.1,13.46),(185.22,14.62,185.74,16.34,183.72,17.06),(155.42,18.82),(91.32,19.74),(87.82,19.65,86.81,18.11,87.66,16.06)])
form(shell,11.92,'polymer',1.46,rim='polymer',depth=2.99,segments=8,density=1.23)
pad=cubic_loop((91.3,11.33),[(93.03,9.04,95.61,8.61,99.97,8.55),(167.3,7.8),(173.,7.78,176.11,8.46,178.85,10.57),
 (177.38,11.39),(93.8,12.77),(91.81,12.77,90.56,12.64,91.3,11.33)])
form(pad,10.12,'mesh',1.22,depth=3.32,segments=7,density=1.33)
# Fine transverse contact breaks, sitting in the raised centre of the insert.
for j in range(14):
 x=100.59+j*4.93; y=8.55-(x-100.)*.0111
 stripTop=path([(x,-6.43),(x-1.09,0.),(x,6.43)],.86)
 extr('',stripTop,y-.22,y+.42,'rubber',.17,mode=lambda a,b,c:(a,c,b),density=1.17)
for s in [-1,1]:
 strip(s,[(94.72,16.51),(140.37,15.78),(164.45,15.07)],.65,11.77,.285,'void',rim='jet')
 for j in (0,1,6,7,8,9):
    x=101.52+j*6.16
    strip(s,[(x,13.83-j*.084),(x+2.67,13.79-j*.084)],.44,11.79,.19,'mesh')
 bolt(s,92.84,15.13,11.96,1.38)
 bolt(s,172.1,13.95,11.96,1.48)
done()

start('06_Heel','06 • Heel carriage')
spine=cubic_loop((218.36,18.37),[(218.4,15.87,220.3,15.42,222.51,15.42),(230.2,15.42),(233.68,15.42,235.46,16.74,236.96,20.24),(238.36,24.52),
 (238.36,109.34),(236.27,114.66),(234.16,118.71,232.08,119.2,229.48,119.2),(222.07,119.2),(219.19,119.2,218.36,118.41,218.36,115.81)])
form(spine,13.13,'jet',1.66,rim='frame',depth=2.97)
for s in [-1,1]:
 inset(s,rect(219.0,16.91,232.91,117.86,3.71),12.21,13.91,'tube',.79,rim='frame',depth=.88)
 slit=pol([(221.3,23.12),(224.51,19.76),(230.43,19.76),(230.43,112.79),(227.79,115.04),(221.3,115.04)],1.29)
 inset(s,slit,13.17,14.14,'jet',.34,rim='satin')
 for y in [26.43,104.6]:bolt(s,225.92,y,14.19,2.22)
 for k in range(7):
    y=42.1+k*6.91
    strip(s,[(223.27,y+1.43),(228.28,y-.23)],2.99,13.98,.44,'void',rim='tube')
    strip(s,[(223.78,y+1.30),(227.83,y-.05)],1.26,14.34,.17,'flute')
 strip(s,[(224.75,33.1),(227.33,33.1)],.88,14.09,.26,'orange')
 strip(s,[(224.75,97.71),(227.33,97.71)],.88,14.09,.26,'orange')
done()

start('07_Edges','07 • Moulded heel and tread')
rubber=cubic_loop((236.8,20.61),[(236.8,17.64,238.11,16.07,241.53,18.16),(246.62,23.14),(247.79,24.89,248.06,27.0,248.11,31.09),(248.11,103.26),(247.98,108.1,247.46,109.9,245.82,111.58),(241.37,116.42),(239.1,118.93,236.74,118.07,236.8,114.86)])
form(rubber,13.63,'rubber',2.,depth=3.31,segments=9,density=1.36)
for s in (-1,1):
 strip(s,[(239.83,25.77),(239.83,108.52)],.87,13.43,.39,'cut')
 for i in range(14):
    y=29.88+i*5.67
    strip(s,[(242.19,y-1),(245.49,y+.24)],1.21,13.46,.48,'mesh',rim='rubber')
for j in range(16):
 y=26.94+j*5.34
 # Endface chevrons are modelled, including their rolled sides.
 grip=pol([(-10.42,y-.96),(-8.97,y-1.72),(-1.12,y+.21),(1.12,y+.21),(8.97,y-1.72),(10.42,y-.96),
           (10.42,y+.69),(1.,y+2.69),(-1.,y+2.69),(-10.42,y+.69)],.67)
 round_form(grip,246.94,249.21,'mesh',.51,side='rubber',rim='mesh',depth=.66,density=1.19,segments=4,mode=lambda x,y,z:(z,y,x))
done()
start('08_Bridge','08 • Mantle and badge')
# A sculpted dark bridge links the two skins visually. A very small reflective
# orange enamel index ties it to the gun's side markings. No moving mechanism.
mantle=cubic_loop((122.46,24.28),[(124.12,20.41,127.02,19.51,131.5,19.51),
 (149.26,19.51),(152.28,19.51,153.41,21.82,153.41,24.61),
 (153.41,46.7),(153.41,52.13,151.11,53.41,147.93,53.41),
 (139.41,53.41),(135.06,53.41,133.21,51.96,132.9,48.39),
 (132.51,43.32),(132.1,40.89,130.68,39.42,127.01,38.04),
 (124.92,37.19),(121.04,35.11,120.71,29.22,122.46,24.28)])
form(mantle,10.22,'jet',1.74,depth=2.61,rim='frame',segments=6,density=1.16)
for s in (-1,1):
    outer=pol([(125.6,21.5),(150.51,21.5),(150.51,48.4),(146.77,51.66),(138.42,51.66),
               (135.71,48.94),(135.03,40.02),(126.68,35.42),(123.,30.11)],1.68)
    inset(s,outer,8.09,11.77,'tube',.88,rim='satin',depth=1.12,segments=5)
    inset(s,outer.buffer(-1.01,join_style='mitre'),11.11,12.22,'jet',.44,rim='frame',segments=4)
    inset(s,pol([(126.4,24.13),(144.14,24.13),(146.66,25.9),(146.66,30.38),(143.87,33.01),(130.79,33.01),(125.72,29.43)],1.52),12.06,12.7,'cut',.26,segments=4)
    for k in range(6):
        x=130.+k*2.36
        strip(s,[(x,25.97),(x+1.34,31.02)],1.30,12.45,1.16,'frame',rim='satin')
    bolt(s,142.09,44.74,12.15,3.06)
    strip(s,[(138.21,37.26),(145.58,37.26)],1.6,12.12,.36,'cut',rim='frame')
    strip(s,[(139.04,37.26),(142.96,37.26)],.77,12.33,.24,'orange')
    # Rounded tracer recesses along the lower gallery.
    for k in range(3):
        x=169.+6.43*k
        strip(s,[(x,100.94-.29*(x-169)),(x+4.05,99.76-.29*(x-169))],.99,11.78,.41,'flute',rim='tube')
    # Double edge on the raised cheek.
    strip(s,[(112.21,13.7),(126.29,13.44)],.36,11.86,.15,'cut')
    strip(s,[(128.07,13.44),(131.46,13.39)],.39,11.86,.16,'satin')
done()
finish()
