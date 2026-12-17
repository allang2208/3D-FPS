# Dimensions in metres. The octagonal profiles are specified by apothem.
ap=pi/8
def octagon(profile,k):
    lathe([(r/cos(ap),z) for r,z in profile],k,n=8,rot=ap,soft=False)
def octbead(d,z,r,k):
    tube([pt(d/cos(ap),ap+i*pi/4,z) for i in range(8)],r,k,10,True,Z)
start()
octagon([(.838,floor_z-.02),(.84,-.47),(.816,-.443),(.743,-.424),(.73,-.408),(.715,-.341),(.674,-.321),
    (.61,-.308),(.604,-.286),(.580,-.269),(.477,-.251),(.443,-.193),(.421,-.148),(.408,.016),
    (.417,.074),(.447,.12),(.518,.187),(.68,.258),(.859,.331),(.997,.391),(1.02,.426),(1.025,.501)],'ash')
octagon([(.529,-.239),(.543,-.202),(.537,-.176),(.51,-.152),(.447,-.139)],'lintel')
octagon([(.479,.052),(.508,.070),(.51,.104),(.5,.127),(.484,.128)],'chalk')
octagon([(.984,.352),(1.033,.384),(1.044,.412),(1.084,.425),(1.091,.454),(1.077,.477),(1.053,.486)],'lintel')
# Undercut basin is hollow. Its last profile ring caps only the interior floor.
octagon([(1.026,.438),(1.043,.492),(1.044,.845),(1.087,.892),(1.173,.982),
         (1.175,1.043),(1.142,1.066),(1.057,1.066),(1.01,1.043),(.987,1.015),
         (.96,.953),(.893,.907),(.806,.871),(.661,.842),(.269,.833)],'wet')
emit('T3_F01 | Hollow octagonal basin and bell pedestal',.006,hero,1.2,3)
start()
for i in range(8):
    a=pi*i/4
    for k in range(3):
        ang=a+(k-1)*.196
        rad=.054 if k!=1 else .078
        pos=pt(.435 if k!=1 else .447,ang)
        lathe([(rad*1.19,-.22),(rad*1.16,-.128),(rad,-.10),(rad,.042),(rad*1.18,.096)],'lintel',14,pos)
        rib=bez(pos+Z*.061,pt(.468,ang,.217),pt(.746,ang,.255),pt(1.006,ang,.402),12)
        tube(rib,[rad*(1.-.39*j/12) for j in range(13)],'lintel',12)
    def wall(u,z,d):return pt(d,a,z)+pt(u,a+pi/2)
    for s in (-1,1):
        pos=wall(s*.405,0,1.079)
        lathe([(.051,.441),(.049,.49),(.032,.52),(.023,.695),(.035,.73),(.043,.752),(.043,.78),(.028,.818)],'chalk',12,pos)
emit('T3_F02 | Clustered flutes and stone springers',.0022)
start()
for i in range(8):
    a=pi*i/4
    # Twin pointed blind arches on each face, including an actual cut rebate and rounded rim.
    for sign in (-1,1):
        def cell(u,v,d):return pt(d,a,.459+v)+pt(u+sign*.217,a+pi/2)
        opening=[(x,y+.021) for x,y in arch(.179,.368,.412,14)]
        plate([[(-.215,0),(.215,0),(.215,.429),(-.215,.429)],opening],cell,1.036,1.083,'ash','wet')
        tube([cell(x,y,1.085) for x,y in opening[1:-1]],.0152,'chalk',10)
        tube([cell(x*.941,y*.951,1.067) for x,y in opening[1:-1]],.009,'lintel',8)
        left=bez((-.147,.033),(-.147,.102),(-.164,.197),(-.071,.164),10)
        left+=bez((-.071,.164),(-.128,.235),(-.051,.279),(0,.336),12)[1:]
        tracery=[tuple(p) for p in left]+[(-p.x,p.y) for p in left[-2::-1]]
        tube([cell(x,y,1.056) for x,y in tracery],.016,'chalk',9)
        # Shallow carved leaf within the recessed tympanum.
        petal=bez((0,.053),(-.029,.104),(-.094,.095),(0,.234),10)
        solid([tuple(p) for p in petal]+[(-p.x,p.y) for p in petal[-2:0:-1]],1.042,1.057,'lintel',cell)
        tube([cell(0,.051,1.056),cell(0,.142,1.059),cell(0,.214,1.056)],[.006,.005,.0014],'ash',7)
        for side in [-1,1]:
            p=cell(side*.174,.022,1.087)
            lathe([(.026,0),(.026,.031),(.017,.043),(.016,.144),(.023,.151),(.026,.168)],'lintel',10,p)
emit('T3_F03 | Sixteen carved Gothic lancets • inset cusps',.0019)
start()
# Individually keyed capstones, with set-back joints and a worn fillet.
for i in range(8):
    a=i*pi/4
    prev=None
    for r,z in [(1.054,.839),(1.099,.866),(1.114,.887),(1.115,.909),(1.162,.943),(1.195,.955),
        (1.207,.994),(1.198,1.036),(1.172,1.063),(1.147,1.075),(1.058,1.075),(1.014,1.06),
        (.99,1.031),(.981,.993),(1.009,.966),(1.035,.94)]:
        ring=row(pt(r,a,z)+pt(s*(r*math.tan(ap)-.003),a+pi/2) for s in (-1,1))
        if not prev:segments=[]
        else:stitch(prev,ring,'chalk' if i%3 else 'lintel',False,False)
        segments.append(ring);prev=ring
    stitch(segments[-1],segments[0],'ash',False,False)
    for k in (0,1):face([p[k] for p in segments],'wet')
octbead(1.091,.462,.013,'chalk')
octbead(1.111,.889,.013,'chalk')
octbead(1.149,.934,.011,'brass2')
octbead(1.202,1.026,.008,'brass')
octbead(.988,1.026,.006,'gold')
emit('T3_F04 | Eight voussoirs • bronze water lip',.0028)
start()
spouts=[i*pi/2 for i in range(4)]
for a in spouts:
    out=pt(1,a);right=pt(1,a+pi/2)
    def cast(u,z,d):return out*d+right*u+Z*z
    # Cast leaf-shaped escutcheon, a submerged fastening tail and four curved flutes.
    half=bez((0,.468),(-.043,.659),(-.239,.699),(-.137,.821),14)
    half+=bez((-.137,.821),(-.085,.865),(-.05,.903),(0,.932),7)[1:]
    platepath=[tuple(p) for p in half]+[(-p.x,p.y) for p in half[-2:0:-1]]
    solid(platepath,1.067,1.128,'verde',cast)
    tube([cast(x,z,1.131) for x,z in platepath],.009,'bronze',8,True,out)
    for s in (-1,1):
        vein=bez(cast(0,.488,1.14),cast(s*.064,.684,1.135),cast(s*.251,.73,1.131),cast(s*.049,.842,1.13),19)
        tube(vein,.0086,'brass',8)
        pin(cast(s*.115,.757,1.129),out,.017,'gold')
    pin(cast(0,.563,1.132),out,.014,'gold')
    lathe([(.085,.0),(.087,.025),(.075,.035),(.067,.064),(.082,.068),(.08,.079),(.056,.092)],'bronze',32,cast(0,.746,1.11),out)
    torus(cast(0,.746,1.176),.075,.007,'brass',out,40)
    path=bez(cast(0,.748,1.173),cast(0,.724,1.282),cast(0,.751,1.365),cast(0,.664,1.42),23)
    tube(path,[.056-.027*sin(pi*j/23)+.004*j/23 for j in range(24)],'verde',20,False,right)
    for s in (-1,1):tube([p+right*s*(.053-.027*sin(pi*j/23)) for j,p in enumerate(path)],.0054,'brass',7)
    end=path[-1];axis=(end-path[-2]).normalized()
    torus(end,.052,.008,'brass',axis,32)
    lathe([(.047,.001),(.045,.005)],'bronze',24,end,axis)
emit('T3_F05 | Four acanthus spillways • patinated bronze',.0014)
