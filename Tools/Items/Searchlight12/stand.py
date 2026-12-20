group("05    •    散热底座    |    Plinth",root)
turn("Foot  /  橡胶防滑垫",O,U,[(0,0),(139,0),(144,.85),(145,2.18),(145,5),(0,5)],rubber,192,.36)
turn("Foot  /  外翻边",O,U,[(0,2),(144.6,2),(146.9,2.76),(148,4.14),
 (148,15.9),(147.45,17.1),(145.6,18.32),(123,18.32),(119,19.3),(115,20.8),(0,20.8)],cast,224,.4)
tor("Foot  /  Shadow line",(0,0,4),U,147.62,.52,hard,192)
tor("Foot  /  Lip",(0,0,17.65),U,146.14,.5,edge,192)
turn("Foot  /  Conical casting",O,U,[(0,17.8),(111,17.8),(109,20.7),(107.5,21.7),
 (83,66),(82.2,69),(84,71),(0,71)],hard,176,.7)
for i,t in enumerate(directions(24)):
    outward=X*cos(t)+Y*sin(t); normal=outward.cross(Z)
    prof=[(102.4,17.5),(127.2,17.5),(128.3,19.1),(125.3,22.15),(92.15,68.3),(92,71.7),(79,71.7),(79,62)]
    prism("Foot  /  Web %02d"%(i+1),O,(outward,Z,normal),soften(prof,[0,1,1,.7,2,1,.7,.5],4),7.2,cast,1.09)
# Cast ears and serrated pads integrated with the webbed cone.
for k,angle in enumerate((0,90,180)):
    u=rot('Z',angle)@X; v=rot('Z',angle)@Y
    prism("Flange  /  三耳承托",O,(u,Z,-v),soften([(88,56),(94,32),(111,28),(150.8,45.6),(151,52),(148,56)],2),94,cast,1.4)
    box("Flange  /  防滑片",u*128+Z*56,(43.7,92,3.35),rubber,1.45,rot('Z',angle))
    for j in range(11):
        box("Tread",u*(109+j*3.75)+Z*57.57,(1.8,88,1.27),edge,.55,rot('Z',angle))
turn("Turntable  /  座圈",O,U,[(0,68),(91,68),(96.5,69.25),(98,70.5),
  (98,79.4),(97,80.75),(94,81.48),(0,81.48)],cast,192,.46)
washer("Turntable  /  滑垫",(0,0,81.7),U,62,94,2.95,rubber,.44,160)
group("06    •    折弯摇架    |    Yoke",yaw)
# Continuous heavy plate. The midline is offset to both sides after rounding the bends.
legs=[(-172.2,ZP),(-172.2,169.7),(-92.6,87.5),(92.6,87.5),(172.2,169.7),(172.2,ZP)]
fillet_bar("Yoke  /  一体折弯 U 架",legs,[0,29,21,21,29,0],14.8,99.6,0,cast,2.05)
for s in (-1,1):
    cap=[(50*cos(t*pi/48),50*sin(t*pi/48)) for t in range(49)]
    prism("Yoke  /  上肩",(s*172.2,0,ZP),R,cap,14.8,cast,1.38)
    f=R if s==1 else L
    pad("Harness cover  /  压筋",(s*179.2,0,206),f,67,68,5,3.7,hard,1.3)
    for sy in (-1,1):
        socket("Base fastener",(s*59,sy*35,95),U,5.2,hard)
    for yy in (-1,1):
        strip=soften([(s*171.9,304),(s*171.9,170),(s*92,87.5),(s*66,87.5)], [0,28,20,0],12,False)
        pipe("Yoke  /  压边",[(p.x,yy*49.36,p.y) for p in strip],.81,edge)
turn("Pan lock  /  手拧锁钮",O,U,[(0,93),(22,93),(24,94.4),(24,101),
  (22.6,102.9),(35.5,103.3),(37.5,104.7),(37.5,123.8),
  (35.8,125.5),(29.2,126.32),(0,126.32)],hard,128,.5)
flutes("Pan lock  /  竖纹",(0,0,114.14),U,37.28,19.7,104,1.37,knurl)
cyl("Pan lock  /  顶面",(0,0,126.32),U,27,1.48,cast,.59,96)
tor("Pan lock  /  Seam",(0,0,126.48),U,28,.48,black)
washer("Pan lock  /  静盘",(0,0,96.29),U,23,29,2.29,black,.65)
