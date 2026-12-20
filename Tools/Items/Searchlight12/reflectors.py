# A shallow tray fills only the small spaces between bowls, below the LED substrates.
optics=group("03    •    光学总成    |    12 cells",head)
cyl("Reflective floor",at(-139.1),F,149,3.8,rim,1.15,224)
centres=[V((u,v)) for v,xx in [(102,(-35,35)),(35,(-98,-35,35,98)),(-35,(-98,-35,35,98)),(-102,(-35,35))] for u in xx]
def outline(p,v):
    # A circular cup clips at adjacent bisectors and the inside of the circular can.
    a=p.dot(v)
    lim=min(46.25 if abs(p.y)>60 else 44.4, -a+sqrt(a*a+150.2**2-p.length_squared))
    for other in centres:
        d=other-p
        if d.dot(v)>1.e-4: lim=min(lim,d.length_squared/(2*d.dot(v))-.26)
    return lim
def cut_bowl(i,p):
    cup=group("03.%02d    |    LED %02d"%(i,i),head,optics)
    n=144
    vectors=[polar(t) for t in directions(n)]
    limits=[outline(p,d) for d in vectors]
    centre=C+X*p.x+Z*p.y
    def level(q):return centre-Y*q
    def ring(rad,q):
        return [level(q)+loc(F,v.x*rad(r),v.y*rad(r),0) for v,r in zip(vectors,limits)]
    # Start on the outside wall and roll back down the inside of the reflector.
    outside=[ring(lambda r:r-1.4,140.75),ring(lambda r:r-.39,179.8),
             ring(lambda r:r,182.1),ring(lambda r:r-.06,183.02),
             ring(lambda r:r-.33,183.52),ring(lambda r:r-.95,183.64),
             ring(lambda r:r-1.32,183.28)]
    inside=[]
    # Circular near the chip, changes shape towards the junctions of four reflectors.
    for k in range(28,-1,-1):
        t=k/28
        inside.append(ring(lambda r:13.8+(r-1.54-13.8)*t,143.2+39.54*(.39*t+.61*t*t)))
    obj=ringmesh("REF %02d  /  Truncated dish"%i,outside+inside+[ring(lambda r:13.8,140.75)],silver,31,True,0,level(161))
    obj.data.materials.append(rim)
    for k in range(2*n,7*n):
        obj.data.polygons[k].material_index=1
    pipe("REF %02d  /  Turned seam"%i,ring(lambda r:r-.59,183.49),.37,rim,True,2)
    turn("Emitter seat",centre,F,[(0,140),(14,140),(14,143.5),(13,144.5),(11,144.5),(10.6,143.9),(0,143.9)],ceramic,72,.19)
    tor("Fine dark seal",level(144.25),F,12.5,.58,nickel,72)
    washer("Chip frame",level(144.45),F,10.4,12.1,.72,silver,.14,72)
    cyl("LED %02d  /  Phosphor"%i,level(144.56),F,10.4,1.22,led,.58,72)
    pad("COB %02d  /  Ceramic die"%i,level(145.23),F,11.4,11.4,1.1,.4,ceramic,.13)
    for u in (-3.42,0,3.42):
        for v in (-3.42,0,3.42):
            pad("Die contact",level(145.5)+X*u+Z*v,F,3.18,3.18,.35,.16,led,.04)
    for u in (-1,1):
        pad("Gold contact",level(145.25)+X*8.3*u,F,1.45,3.15,.27,.23,rim,.08)
    lens=turn("Silicone  /  Flood lens",centre,F,[(0,145.64),(9.95,145.64),(10.28,145.83),
              (10.24,146.37),(9.8,147.23),(8.67,148.55),(6.35,149.7),(3.5,150.44),(0,150.75)],glass,64,0,True)
    lens.hide_select=True
for idx,xy in enumerate(centres):
    cut_bowl(idx+1,xy)
group("04    •    面玻璃与防护网    |    Guard",head)
plate=turn("AR  /  无色面玻璃",C,F,[(0,185.52),(152.9,185.52),(153.6,186.32),
    (153.6,188.2),(152.73,188.95),(0,188.95)],glass,240)
plate.hide_select=True
tor("Guard rail  /  周边钢圈",at(-193.6),F,151.4,1.88,rim,256,12)
for i,r in enumerate((52.1,64.15,76.3,89.45,102.9,115.55,128.7)):
    tor("Guard  /  同心丝 %02d"%(i+1),at(-195),F,r,.84 if i<6 else .74,rim,192,10)
for i,t in enumerate(directions(8)):
    v=X*cos(t)+Z*sin(t)
    pipe("Spoke %02d"%i,[at(-193.55)+v*18,at(-193.55)+v*151.9],1.13,steel)
    pipe("Weld", [at(-193.6)+v*145,at(-193.6)+v*153.2],1.68,rim)
turn("Hub  /  中心护帽",C,F,[(0,189.05),(22,189.05),(24.7,190.75),(26.4,192.9),(27,195),
 (27,197.5),(26.6,198.4),(25.75,199.15),(24.1,199.7),(18,200.12),(9,200.48),(0,200.6)],rim,152,0,42)
tor("Hub / draw line",at(-198.67),F,26.07,.46,steel,128)
