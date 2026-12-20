# Optical barrel. Stations measured from the tilt spindle. Nose is at station -205.
C=V((0,0,ZC))
shell=group("01    •    主灯体    |    Barrel",head)
def at(y):
    return C+Y*y
turn("Pressure casting  /  筒身",C,B,[
 (0,-129),(172,-129),(176,-127),(176,-65),(174,-59),(168,-56),(163,-53),
 (161,-49),(161,60),(158,64),(146,68),(146,91),(140,95),(140,144),(136,149),(0,149)
],cast,224,1)
turn("Optical tray  /  内碗总成",C,F,[(0,120),(176,120),(178,125),(178,157),(174,178),
 (164,182),(154,182),(151,179),(149,143),(144,137),(0,137)],hard,208,.65)
turn("Bright return  /  腔内反射环",C,F,[(149,137),(153,137),(155,183),(154,188),
 (151.8,188),(150,184),(149,169),(146,142)],rim,224,.38)
turn("Head lock  /  锁圈基体",C,F,[(156,139),(181,139),(184,141),(185.1,143),(185.1,177),
 (184.6,179),(182.5,180.5),(182.5,197),(177,198.3),(171,198.2),(169,197),
 (164,192),(161,190),(157,187),(154.5,183)],edge,224,.5)
# A continuous variable-width rolled lip. Six reliefs are phased between the bezel flats.
def bezel():
    rows=[]
    for r,dr,q,dq in [(180.6,0,197,0),(182.4,0,198,0),(182.4,0,202,0),
            (181.65,0,203.8,0),(180.45,0,204.6,0),(178.2,0,205,0),
            (171,-10.1,205,0),(168,-10.1,204.5,0),(166,-10.1,202.7,-.6),
            (161,-6.2,197,-1),(157.4,-3,192,0),(154.4,0,189.5,0),
            (154.4,0,186.6,0),(158,0,185.2,0),(176,0,191,0)]:
        row=[]
        for t in directions(432):
            k=min(1,max(0,(cos(6*t)+.78)/1.05))
            k=k*k*(3-2*k)
            rad=r+dr*k
            row.append(C+loc(F,rad*cos(t),rad*sin(t),q+dq*k))
        rows.append(row)
    ringmesh("Six scallops  /  六瓣内倒口",rows,cast,39,True,0,C)
bezel()
tor("Outer witness line",at(-203.85),F,181.2,.46,edge,256)
washer("Lens seal  /  压圈密封",at(-189.5),F,151.6,155.3,4,rubber,.4,224)
tor("Rebate  /  镀铝细口",at(-191.35),F,152.3,.92,rim,240)
washer("Rear bead",at(-141.2),B,171,185.9,2.8,hard,.65,208)
washer("Front bead",at(-179.3),B,170,186.1,2.5,knurl,.68,208)
# Cross-cut diamond knurl. Interleaved rows of vertices are shared by neighbouring diamonds.
def diamond_band(count=258,rows=17):
    verts=[]; faces=[]
    def node(j,i):return j*count+i%count
    for j in range(rows+1):
        for i in range(count):
            t=tau*(i+(j%2)*.5)/count
            verts.append(C+loc(F,185.52*cos(t),185.52*sin(t),141.8+36.6*j/rows))
    for j in range(1,rows):
        for i in range(count):
            h=i+(j%2)
            t=tau*(i+.5*(j%2)+.5)/count
            corners=[node(j-1,h),node(j,i+1),node(j+1,h),node(j,i)]
            centre=C+loc(F,186.82*cos(t),186.82*sin(t),141.8+36.6*j/rows)
            ids=[]
            for v in corners:
                ids.append(len(verts)); verts.append(centre.lerp(verts[v],.22))
            bridge(faces,corners,ids)
            faces.append(tuple(ids))
    mesh("Diamond cut  /  交叉滚花",verts,faces,knurl,origin=C)
diamond_band()
for i,(y,w,r) in enumerate([(-132,13,183),(-112.5,6.5,183.8),(-103,9.4,183.4),(-85.4,9,183.6),(-66.4,9.8,183.65)]):
    turn("Heat sink  /  环肋 %02d"%(i+1),at(y),B,[(166,-w*.52),(r-3,-w*.5),(r-1,-w*.42),(r,-w*.27),
      (r,w*.28),(r-1.2,w*.44),(r-3,w*.5),(167,w*.61)],cast if i!=2 else edge,208,.4)
for i,y in enumerate((-121.7,-98,-77.5,-57)):
    tor("Seal %02d"%i,at(y),B,175.9,1.1,hard,192)
# Lobed fin tips in front and rear silhouettes. The axial length stays inside the lock collar.
for i,t in enumerate(directions(68)):
    box("Crown tooth %02d"%(i+1),C+loc(F,188.7*cos(t),188.7*sin(t),103.4),
        (13.1,9.15,6.85),cast,1.05,rot('Y',-math.degrees(t)))
# Barrel extensions and staggered longitudinal blades, with a clear cradle at each side.
for i,t in enumerate(directions(58)):
    if abs(sin(t))<.375:
        continue
    u=X*cos(t)+Z*sin(t); tangent=Y.cross(u)
    f=(Y,u,tangent)
    profile=[(-52,151),(-52,165),(-39.5,173.8),(-35,174.5),(63,174.5),
        (69,172.8),(73,167),(73,145),(60,144),(45,151)]
    prism("Axial vane %02d"%i,C,f,soften(profile,[1,2,2,1,4,2,1,1,1,1]),5.55,cast,1.12)
turn("Rear taper  /  后肩",C,B,[(122,63),(156,63),(157.5,66),(157.5,77),(155,82),(145,84),
 (142,94),(142,147),(137,151),(120,151)],hard,192,.85)
for j,y in enumerate((83,95,107,119,131,143,155,165)):
    r=(153,151,150,149.5,148,147,145,144)[j]
    turn("Rear heat collar %02d"%j,at(y),B,[(134,-4.9),(r-3,-4.7),(r,-3.7),(r,2.5),(r-2,4),(134,4)],cast,176,.7)
cyl("Rear bulkhead",at(156),B,140.5,30,hard,2.1,192)
# Front retaining bails with rubber sleeve, spring ears, pivot eyelets and a lower return.
group("02    •    前罩锁扣    |    Retainers",head)
for side,f in ((1,R),(-1,L)):
    for z in (315,458):
        pad("Spring ear", (side*172,-147,z),f,43,22,4,23,cast,1.2)
        pad("Latch toe",(side*184,-142,z),f,28,13,2.8,5,hard,1)
        socket("Retainer pin",(side*187,-139,z),f,2.5,steel)
    path=[(side*164,-166,457),(side*174,-166,461),(side*186,-166,460),(side*188,-166,446),
       (side*188,-166,319),(side*185,-166,302),(side*173,-166,301),(side*169,-166,314)]
    pipe("Upper bail",path,7.4,hard)
    cyl("Sleeve",(side*188,-166,382),U,10.3,125,rubber,2.15,52)
    for z in (321,443):
        tor("Sleeve edge",(side*188,-166,z),U,9.35,.75,abs_m,48)
    arc=[(side*186,-168,302),(side*181,-168,276)]
    for k in range(35):
        a=radians(28+62*k/34)
        arc.append((side*192.8*cos(a),-168,368-192.8*sin(a)))
    pipe("Bail  /  下部护圈",arc,8.65,rubber)
    for a in (32,72):
        t=radians(a)
        box("Strap keeper",(side*186*cos(t),-168,368-186*sin(t)),(17,20,12),hard,2.4,rot('Y',side*a))
