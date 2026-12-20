# Opposed clamp wheels. Hub, collar, index plate and spoke frame are separate parts.
group("07    •    两侧调节盘    |    Trunnions",yaw)
for sign,f in ((1,R),(-1,L)):
    axle=V((0,0,ZP))
    def ax(x):return axle+f[2]*x
    cyl("Axle  /  轴肩",ax(155),f,42.9,24,hard,1.5,96)
    washer("Axle  /  隔离圈",ax(164),f,29,45,3.55,rubber,.52,112)
    cyl("Axle  /  外轴套",ax(183.2),f,33.5,11.7,hard,.9,96)
    tor("Axle  /  密封唇",ax(180.7),f,33.4,1.46,rubber,96)
    turn("Clutch  /  内盘",axle,f,[(0,187),(38.7,187),(41.3,188.4),
        (43,190.2),(50,191.25),(52.9,192.65),(53.9,194.7),(53.7,196),
        (52.6,198),(47.7,199.8),(43,200.3),(41.4,210.5),(0,210.5)],hard,136,.55)
    turn("Clutch  /  抛光斜边",axle,f,[(43,199),(52.9,197),(53.7,197.65),
        (53.6,198.5),(52.5,200),(49.8,201.7),(46.1,203.15),(43.3,203.3)],nickel,144,.29)
    tor("Clutch  /  内圈",ax(203),f,45.5,.88,steel,128)
    cyl("Clutch  /  握轮",ax(201.9),f,41.75,21.4,hard,1.8,104)
    flutes("Clutch  /  外缘直纹",ax(201.72),f,41.62,19.86,86,1.41,knurl)
    cyl("Clutch  /  显示底板",ax(212),f,39,2.4,black,.68,120)
    washer("Clutch  /  刻度盘",ax(213.2),f,32,39,1.1,hard,.22,112)
    tor("Clutch  /  细环",ax(214),f,38.68,.37,nickel,124)
    # Machined tick marks in three uninterrupted quadrants of the scale.
    dashes=[];primary=[]
    for j,t in enumerate(directions(120)):
        v=f[0]*cos(t)+Z*sin(t)
        if j%40 in (18,19,20,21,22): continue
        (primary if j%5==0 else dashes).append([ax(213.79)+v*(32.2 if j%5==0 else 34.75),ax(213.79)+v*37.3])
    sweep("Graduations  /  细刻度",dashes,.255,nickel,False,1)
    sweep("Graduations  /  主刻度",primary,.43,steel,False,2)
    cyl("Clutch  /  中盘",ax(213.26),f,31.4,1.41,cast,.51,112)
    for j in range(3):
        a=radians(-90+120*j)
        outward=f[0]*cos(a)+Z*sin(a)
        transverse=-f[0]*sin(a)+Z*cos(a)
        shape=[(3,-10),(18,-5.8),(34,-6.12),(41,-8.1),(43.5,-6.6),(43.5,6.6),(41,8.1),(34,6.12),(18,5.8),(3,10)]
        prism("Wheel  /  三辐压爪",ax(214),(outward,transverse,f[2]),soften(shape,1.5),5.5,abs_m,1.08)
        if j==0:
            cyl("Wheel  /  指针根座",ax(208)+outward*46.6,f,6.42,16,hard,1,48)
            socket("Index pin",ax(216)+outward*46.6,f,2.8,steel)
    cyl("Wheel  /  中心垫片",ax(215.1),f,15.7,4.67,hard,.76,80)
    turn("Wheel  /  车削轮毂",axle,f,[(0,216.8),(14.26,216.8),(14.26,218.53),(13.22,219.3),(0,219.3)],nickel,88,.42)
    tor("Wheel  /  轮毂刻线",ax(219.23),f,12.76,.31,steel,72)
    socket("Hub screw",ax(219.29),f,6.2,nickel)
# Right-side electrical bridge. The casting retreats toward the centre as it runs downwards.
group("08    •    侧散热盒    |    Driver",head)
def driver(c,wh,upper):
    w,h=wh
    pad("Vent  /  斜肩底",c-R[2]*8,R,w+4,h+4,9,25,hard,2)
    pad("Vent  /  盒面",c+X*4,R,w,h,7.6,6.6,cast,1.5)
    pad("Vent  /  凹底",c+X*7.6,R,w-9,h-10,5.6,1.2,black,.46)
    frame("Vent  /  双层边沿",c+X*9,R,w-2,h-2,7.1,4.3,5.95,cast,.8)
    frame("Vent  /  内唇",c+X*10,R,w-9.8,h-10.2,4.71,1.44,3.53,edge,.34)
    for a in (-1,1):
        for b in (-1,1):
            socket("Vent fastener",c+loc(R,a*(w/2-6.2),b*(h/2-6.2),12),R,2.12,nickel)
    if upper:
        # Real interlaced wire screen behind the wide horizontal slots.
        grid=[]
        for row in range(20):
            for col in range(16):
                yy=4.71*(col-7.5)+1.17*(1 if row%2 else -1)
                zz=3.86*(row-9.5)
                grid.append([c+loc(R,yy+2.6*sin(t),zz+2.6*cos(t),8.9) for t in directions(6)])
        sweep("Vent  /  蜂窝隔网",grid,.303,hard,True,1)
        for i in range(7):
            pad("Vent  /  格栅",c+loc(R,0,(i-3)*10.47,11.62),R,76.6,4.5,1.83,5.87,hard,.73)
    else:
        for i in range(6):
            v=c+loc(R,0,(i-2.5)*9.14,11.7)
            box("Vent  /  百叶片",v,(10.8,76,4.74),cast,1.25,rot("Y",19))
# Curved silhouette of the raised driver case, kept inside the rear outline.
# Coordinates in (X, Z-ZC). Raise the side plate only beneath the two vents.
driver_outline=[(16,-194),(51,-194),(69,-181),(81,-160),(103,-151),(138,-115),(143,-78),
  (155,-45),(157,48),(148,63),(118,66),(94,79),(27,57),(12,0)]
prism("Driver  /  侧盒铸座",(0,105,ZC),F,soften(driver_outline,5),95,hard,2.2)
driver(V((157,106,384)),(91,91),True)
driver(V((139,106,281)),(90,67),False)
pad("Cable socket bridge",(82,109,234),U,59,85,11,22,hard,3)
turn("Cable  /  汇流密封座",(84,111,235),D,[(0,-11),(22,-11),(22,4),(20.6,9),
   (17.6,12),(17.6,18),(16,20),(0,20)],abs_m,72,.78)
washer("Gland  /  下缘",(84,111,214),D,5,16.25,3.9,nickel,.48,64)
group("09    •    接线盖与编织导线    |    Harness",yaw)
pad("Terminal  /  后座",(182.3,0,240),R,78,85.3,10,9,black,1.55)
pad("Terminal  /  盒盖",(188.4,0,240),R,74.8,81.5,8.7,8.1,cast,1.9)
frame("Terminal  /  压边",(192.3,0,240),R,72.45,79.3,8,1.63,1.45,hard,.36)
for u in (-29.6,29.6):
    for v in (-33.55,33.55):
        socket("Terminal pin",(192.76,u,240+v),R,4.27,nickel)
# Parallel-transport frame, arc-length spacing and over/under crossings of the braid.
def braided(name,ctrl,rad):
    coarse=[V(ctrl[0])]
    for i in range(0,len(ctrl)-1,3):
        coarse.extend(cubic(ctrl[i:i+4],72)[1:])
    distances=[0.]
    for a,b in zip(coarse,coarse[1:]):
        distances.append(distances[-1]+(a-b).length)
    count=ceil(distances[-1]/.64); k=1; path=[]
    for i in range(count+1):
        d=i*distances[-1]/count
        while k<len(distances)-1 and distances[k]<d:k+=1
        path.append(coarse[k-1].lerp(coarse[k],(d-distances[k-1])/(distances[k]-distances[k-1])))
    pipe(name+"  /  绝缘层",path,rad-.74,rubber,False,5)
    starts=12
    normal=X.copy(); tangent=-Z
    lines=[[[] for _ in range(starts)] for s in range(2)]
    for i,p in enumerate(path):
        v=(path[min(i+1,count)]-path[max(i-1,0)]).normalized()
        normal=tangent.rotation_difference(v)@normal
        normal=(normal-v*normal.dot(v)).normalized()
        tangent=v; other=v.cross(normal)
        phase=tau*i*distances[-1]/count/42.
        for hand,sign in enumerate((1,-1)):
            for j in range(starts):
                t=tau*j/starts+sign*phase
                r=rad+sign*.436*cos(phase*starts)
                lines[hand][j].append(p+(normal*cos(t)+other*sin(t))*r)
    for hand,metal in enumerate((wire,steel)):
        sweep(name+"  /  交织股 "+str(hand+1),lines[hand],.734,metal,False,1)
for idx,(x,y) in enumerate(((92,-12.6),(76,13.2))):
    for xx,yy,zz in ((185.5,y,201),(x,111,218)):
        centre=V((xx,yy,zz))
        cyl("Gland  /  Collar",centre-Z*3,D,8.6,10.56,nickel,.68,48)
        turn("Gland  /  Hex",centre,D,[(0,4.2),(9.58,4.2),(9.58,11.4),(0,11.4)],steel,6,.63,False,pi/6)
        cyl("Gland  /  Seal",centre-Z*12,D,7.2,4.2,rubber,.7,48)
        tor("Gland  /  Terminal",centre-Z*10.85,D,7.8,.73,nickel,48)
    ctrl=[(185.5,y,189),(185.5,y,146),(155,4,82),(106,56,82),
          (87,102,82),(92,111,145),(92,111,206)] if idx==0 else [
          (185.5,y,189),(185.5,y,151),(145,25,99),(114,58,99),
          (83,91,99),(76,111,147),(76,111,206)]
    braided("Harness %d"%(idx+1),ctrl,5.77)
