from form import *
ST='tag_stock_attach'; HG='tag_guard_attach'; BR='tag_barrel_attach'; GM='tag_sling'
stock=profile([(631,20.8,69,17.4),(632,20,70.6,18.2),(642,20,71.7,18.38),(665,20,68.1,18.36),
 (690,17.7,61,17.85),(710,13.2,54.1,16.1),(728,5.1,46.2,14.7),(737,-2.5,43.1,14.05),
 (746,-12.1,39.2,14.3),(757,-25,35.4,15.6),(762,-28.7,34.2,16.2),(770,-27.6,35.5,16.3),
 (782,-22.1,44,16.9),(788,-20.8,46.4,17.28),(805,-21,45.1,16.1),(827,-26.2,43.2,15.8),
 (870,-42.2,39.3,16.7),(920,-61.3,35,18.3),(956,-74.8,31.2,19.7),
 (980,-83.6,28.3,20.65),(990,-86.6,27.4,20.52),(994,-86.9,27.1,20.26)])
fore=profile([(326.5,47,58,11),(328,41,63,14),(330,34,65,16),(335,26.8,66.2,18.5),(341,21.9,66.6,19.9),
 (350,19.1,66.6,20.4),(365,18.7,66.6,20.95),(410,18.8,66.6,21.19),(469,18.8,66.6,20.5),
 (508,19.3,66.55,19.5),(546,20.3,66.55,18.9),(558,20.85,66.5,18.72),(559.8,21.3,66.2,18.1)])
def series(fun,n):
    xs=fun.x
    return np.unique(np.r_[np.linspace(xs[0],xs[-1],n),xs])
def make():
    timber('01 • Circassian stock',ST,stock,np.r_[series(stock,48)[series(stock,48)<980],980.64],.647,-.095)
    timber('02 • Matching splinter forend',HG,fore,series(fore,35),.50)
    # Slanted heel, articulated palette of fine metal edges and leather.
    for x,x1,w,h,m in [(980,982.6,20.88,56.05,SILVER),(982.6,983.9,20.92,56.2,GOLD),(983.9,987.7,20.84,56.42,DARK),
                         (987.7,989.6,20.84,56.55,SILVER),(989.6,994.4,20.4,56.6,RUBBER)]:
        loft('03 • Heel binding',ST,m,1,[(t,0,-27.65,w-k+.16,h-k+.3,.645,-.095) for t,k in
             [(x,.32),(x+.25,.08),(x+.52,0),(x1-.52,0),(x1-.25,.09),(x1,.34)]],36,priority=.65)
    # A tapered, dark blue pair of ornamental tubes with closed recessed ends.
    for j,z in enumerate([67.84,47.92]):
        sec=[(0,8.1),(.17,8.45),(.7,8.65),(3,8.65),(10,8.64),(120,8.74),(268,8.86),
             (326,8.98),(389,9.24),(447,9.51),(515,9.91),(546,10.38),(561,10.6),(576,10.85),(584,10.85),(584.4,10.5)]
        rows=[(x,0,z,r,r) for x,r in sec]+[(584.4,0,z,6.9,6.9),(0,0,z,6.88,6.88)]
        # Recess ends only. Internal surface is a visual lining.
        rows=rows[:-1]+[(447,0,z,6.9,6.9),(268,0,z,6.9,6.9),(120,0,z,6.9,6.9),(0,0,z,6.9,6.9)]
        loft('04 • Midnight pair '+str(j+1),BR,BLUE,1,rows,48,1,loop=True)
        part=parts[-1]
        # Straighten each half into rectilinear charts. Reduce hidden lining density.
        ranges=[(0,6,1),(6,16,1),(16,18,.25),(18,len(rows),.25)]
        part['charts']=[]
        for k,(i0,i1,weight) in enumerate(ranges):
            sel=slice(96*i0,96*i1)
            u=part['uv'][sel,:,0];span=u.max()-u.min()
            part['uv'][sel,:,0]=(u-u.min())/span
            part['chart'][sel]=k
            part['charts'].append((span*1175*weight,58*weight))
        bezel('05 • Recess',BR,OXIDE,1,7.3,8,0,z,7.04,7.04,.1,1,n=32,priority=.36)
        for x in [.3,4.1]:
            loft('06 • Gilt lip',BR,GOLD,1,[(x+a,0,z,r,r) for a,r in [(0,8.5),(.12,8.76),(.21,8.81),(.67,8.81),(.78,8.65),(.78,8.4),(0,8.35)]],40,1,loop=True)
    for x,x1 in [(0,60),(100,130),(177,205),(251,282),(320,341)]:
        bezel('07 • Between ribs',BR,BLUE,1,x,x1,0,57.81,3.25,2.28,.42,.34,n=12,priority=.6)
    for x,x1 in [(2,52),(101,126),(181,205),(259,285),(339,364),(417,441),(498,567)]:
        bezel('08 • Rib foot',BR,BLUE,1,x,x1,0,78.27,3.92,2.64,.48,.25,n=12,priority=.70)
    for i in range(2):
        bezel('09 • Sighting rib',BR,BLUE,1,1+284*i,285+284*i,0,81.57,4.15,1.38,.22,.28,n=16)
    bezel('10 • Bead base',BR,DARK,1,2,25,0,83.77,3,1.04,.5,n=16)
    bezel('10 • Brass bead',BR,GOLD,1,82.95,87.25,12,0,2,1.74,1.25,.98,axis=2,n=20)
    bezel('10 • Ivory pip',BR,SILVER,1,82.82,85.4,334,0,1.95,1.25,.68,1,axis=2,n=16)
    # Decorative cuffs and hinge surround
    for x0,x1,mat in [(327.4,330.3,SILVER),(330.3,331.65,GOLD),(331.65,334.5,SILVER),(552,553.1,GOLD),(553.1,559.83,SILVER)]:
        xs=np.linspace(x0,x1,7)
        rows=[]
        for t,x in enumerate(xs):
            a,b,w=fore(x);e=[.05,.32,.6,.64,.6,.32,.05][t]
            rows.append((x,0,(a+b)*.5,w+e,(b-a)*.5+e,.5))
        loft('11 • Forend cuffs',HG,mat,1,rows,40)
    loft('12 • Breech shoulders',BR,BLUE,1,[(x,0,z,w,h,e) for x,z,w,h,e in [
        (500,66.5,10.4,11.4,.8),(520,66.55,11.6,12.25,.53),(541,66.5,13.2,13.7,.45),
        (559,66.5,15.7,14.42,.46),(576,66.6,16.1,14.48,.41),(592,66.4,16.45,14.05,.42),
        (606,66.1,16.75,13.35,.37),(608,66,16.75,13,.37),(608.6,66,16.25,12.35,.37)]],32)
    # Independent back plate, recessed ornamental face, bridges at top and base.
    rec=[(558.9,42.8,17.15,20.3),(560.6,42.7,18.05,21.2),(563,42.65,18.26,21.48),
         (587,42.6,18.39,21.5),(606.9,42.6,18.43,21.5),(608.55,49.75,18.45,28.58),
         (612,49.95,18.45,29.12),(621,49.85,18.45,29.22),(630.5,49.45,18.35,28.85),
         (631.1,49.38,18.12,28.35),(631.9,49.34,17.62,27.75)]
    loft('13 • Silver action',GM,SILVER,1,[(x,0,z,w,h,.265) for x,z,w,h in rec],48,priority=1.37)
    for y in [-1,1]:
        # A shallow smoked-silver field spans the wood joint, with scalloped ends.
        sec=[(558.1,43,16.2),(559,43,19),(562,43,20.2),(589,42.7,20.35),(614,42.65,20.25),
             (631,42.6,20.1),(638,42.45,19.86),(645,42.35,18.2),(652,42.1,14.9),
             (656,42,11.8),(659,42,7),(660.3,42,3),(660.6,42,1)]
        loft('14 • Shadow silver field',GM,DARK,1,[(x,17.50*y,z,1.25,h,.24) for x,z,h in sec],32,priority=1.3)
        bezel('15 • Hinge flush',GM,SILVER,1,18.62*y-.35,18.62*y+.35,32,571.55,4.25,4.25,.26,1,axis=1,n=36)
        bezel('15 • Hinge inlay',GM,GOLD,1,18.98*y-.14,18.98*y+.14,32,571.55,3.32,3.32,.115,1,axis=1,n=32)
        bezel('15 • Hinge core',GM,DARK,1,19.13*y-.18,19.13*y+.18,32,571.55,2.93,2.93,.12,1,axis=1,n=32)
    loft('16 • Top tang',GM,SILVER,1,[(632,0,72.2,8,5.85),(645,0,72,7,4.7),(669,0,69,5.9,3.7),(685,0,64.1,5,3.55),(700,0,57.1,3.5,3.3),(703,0,56,1.5,2)],20,.52)
    p=bez([(628,0,77.1),(647,0,81),(651,0,71.7),(681,0,77)],22)
    t=np.linspace(0,1,len(p))
    sweep('17 • Opening thumb', 'j_breakaction',SILVER,1,p,2.37+.92*np.cos(t*6),3.25+3.8*np.cos(t*3.1)**4,16)
    sweep('17 • Thumb crest','j_breakaction',GOLD,1,p+[0,0,2.7],.75,.9,8)
    bezel('18 • Slider','j_safety',BLUE,1,689,703,0,61,4.55,1.82,.7,.6)
    for x in np.arange(691,703,2.5):bezel('18 • Knurl','j_safety',SATIN,1,x,x+.82,0,62.78,4,.49,.21,.45,n=8)
    def path2(cp):
        return np.vstack([bez([(x,0,z) for x,z in row],12)[:-1] for row in cp])
    guard=path2([[(637,22),(631,19),(630,8),(635,2)],[(635,2),(641,-8),(653,-6.5),(666,-6.5)],
        [(666,-6.5),(682,-7),(687,1),(688,11)],[(688,11),(689,20),(704,14),(715,11)],
        [(715,11),(728,7),(740,-1),(748,-11)]])
    sweep('19 • Sculpted bow',GM,SILVER,1,guard,1.68,4.69,12,.57)
    for y in [-4.64,4.64]:sweep('19 • Bow ribbon',GM,GOLD,1,guard+[0,y,0],.51,.26,6)
    tr=path2([[(650,22.6),(663,17),(670,10),(665,-1.3)]])
    sweep('20 • Gilt blade','j_trigger',GOLD,1,tr,np.linspace(3.45,.92,len(tr)),np.linspace(3.42,2.05,len(tr)),16,.66)
    for i,z in enumerate([48.12,67.85]):
        bezel('21 • Extractor '+str(i),'j_ejectortop' if i else 'j_ejectorbottom',SATIN,1,606.7,608.75,0,z,9.72,9.5,.35,1,n=28)
    for z in (47.92,67.84):
        for x,rad,mat in [(608.90,9.09,SILVER),(609.25,8.12,OXIDE),(609.52,7.62,DARK),(609.78,7.05,OXIDE)]:
            bezel('21 • Shadow insert',BR,mat,1,x-.38,x+.18,0,z,rad,rad,.18,1,n=32)
    # Flush grip finishing plate.
    sweep('22 • Grip cap',ST,SILVER,1,bez([(753,0,-19.9),(762,0,-34.7),(772,0,-26.7),(780,0,-22.3)],16),
          1.8,10.,16,.65)
