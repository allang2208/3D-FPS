"""VB-01 L / R3. Render-only overlays for the exterior of the fictional game asset."""
import bpy, math, json
from mathutils import Vector, Matrix
from math import sin,cos,pi,sqrt
def rounded(p,r=.24,steps=6):
    q=[]
    for i,(y,z) in enumerate(p):
        a,b=p[i-1],p[(i+1)%len(p)]
        def towards(t):
            dy,dz=t[0]-y,t[1]-z
            w=min(.46,r/max(.00001,math.hypot(dy,dz)))
            return y+dy*w,z+dz*w
        start,end=towards(a),towards(b)
        for j in range(steps+1):
            t=j/steps;u=1-t
            q.append((u*u*start[0]+2*u*t*y+t*t*end[0],u*u*start[1]+2*u*t*z+t*t*end[1]))
    return q
def regular(y,z,r,n=64,phase=0):
    return [(y+r*cos(phase+i*2*pi/n),z+r*sin(phase+i*2*pi/n)) for i in range(n)]
def slot(y,z,w,h,angle=0,r=None):
    r=min(r if r is not None else .45*min(w,h),.499*min(w,h))
    p=[]
    for j,(dy,dz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for k in range(10):
            a=(j+k/9)*pi/2
            u=(w*.5-r)*dy+r*cos(a);v=(h*.5-r)*dz+r*sin(a)
            p.append((y+cos(angle)*u-sin(angle)*v,z+sin(angle)*u+cos(angle)*v))
    return p
def signed(curve):
    return sum(y*curve[(k+1)%len(curve)][1]-z*curve[(k+1)%len(curve)][0] for k,(y,z) in enumerate(curve))
def badge(name,points,d,depth,mat,s=1,b=.05):
    return plane('VB / '+name,points,d-depth,d,mat,s,b)
def plaque(name,points,d,depth,mat,s=1,b=.05,r=.34):
    return badge(name,rounded(points,r),d,depth,mat,s,b)
def plate(name,loops,depths,mats,s=1,cap=None,smooth=False):
    # Nested outline bands. Changes in finish remain sharp across a band.
    n=len(loops[0]);verts=[];fs=[];mi=[]
    backwards=s*signed(loops[0])<0
    for path,d in zip(loops,depths):
        assert len(path)==n
        verts.extend([(s*(d(y,z) if callable(d) else d),y,z) for y,z in path])
    for j in range(len(loops)-1):
        for i in range(n):
            v=j*n+i;next=j*n+(i+1)%n
            face=[v,next,next+n,v+n]
            fs.append(face[::-1] if backwards else face)
            mi.append(j)
    if cap:
        face=[len(verts)-n+i for i in range(n)]
        fs.append(face[::-1] if backwards else face);mi.append(len(mats))
    obj=poly('VB / '+name,verts,fs,mats[0])
    for m in mats[1:]:obj.data.materials.append(m)
    if cap:obj.data.materials.append(cap)
    for f,i in zip(obj.data.polygons,mi):
        f.material_index=i;f.use_smooth=smooth and len(f.vertices)==4
    return obj
def ridges(name,point,count,pitch,length,width,angle,d,mat,s=1,tilt=0):
    for i in range(count):
        t=(i-(count-1)*.5)*pitch
        y=point[0]+cos(angle)*t;z=point[1]+sin(angle)*t
        badge(name,slot(y,z,width,length,angle+tilt),d,.094,mat,s,.031)
def boss(name,y,z,R,d,s,face=False):
    # Decorative medallion: a brushed, stepped perimeter and alternating radial glints.
    layers=[(1.,-.45),(.989,-.035),(.951,.053),(.876,.063),(.85,.005),(.8,.002),
            (.772,.072),(.702,.17),(.65,.197),(.612,.15),(.58,.13)]
    plate(name,[regular(y,z,R*r,96) for r,_ in layers],[d+h*R*.51 for _,h in layers],
          [oxide,steel,blackChrome,ink,jet,edgeGold,olive if face else titan,silk,oxide,ink],s,cap=blackChrome)
    if face:
        # Grip release carries a finely faceted dark jade centre. Keep the carrier unmarked.
        badge('Button face',regular(y,z,.569*R,80),d+.108*R,.18,midori,s,.054)
        v=[];f=[]
        for i in range(-8,9):
            for j in range(-8,9):
                u=R*.107*i;w=R*.107*j
                if math.hypot(u,w)>R*.494:continue
                k=len(v);step=R*.0525
                for a,b in [(1,0),(0,1),(-1,0),(0,-1)]:
                    v.append((s*(d+.104*R),y+u+a*step,z+w+b*step))
                v.append((s*(d+.152*R),y+u,z+w))
                for n in range(4):f.append(tuple([k+n,k+(n+1)%4,k+4][::s]))
        poly('VB / Diamond reflection',v,f,knurl)
    else:
        # Fine socket motif in the face of the decorative pin.
        shape=[(y+R*(.376+.059*cos(6*a))*cos(a),z+R*(.376+.059*cos(6*a))*sin(a)) for a in (2*pi*j/72 for j in range(72))]
        plate(name+' inset',[regular(y,z,R*.566,72),regular(y,z,R*.512,72),shape,inset(shape,y,z,.851,.851)],
              [d+.057*R,d+.111*R,d+.111*R,d+.068*R],[smoke,steel,blackChrome],s,cap=ink)
        badge('Pin dot',regular(y,z,.088*R,28),d+.090*R,.075,titan,s,.016)
    # Thin arc glints are registered to the centre, never to the object origin.
    for j in range(3):
        path=[(s*(d+.035*R),y+.918*R*cos(a),z+.918*R*sin(a)) for a in [j*2*pi/3+.06*k for k in range(9)]]
        pic(name+' witness',path,.014*R,edgeGold if face else silk)
def clean_grain():
    """Keep only complete cells supported by the original raised panel, on either face."""
    import bmesh
    obj=bpy.data.objects.get('Rakers')
    if not obj:return
    skin=mesh('Grip frame')
    adjacent=mesh('Chassis')
    bm=bmesh.new();bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    if len(bm.verts)%18:raise RuntimeError('Unexpected source pattern')
    removed=[];valid=[]
    for off in range(0,len(bm.verts),18):
        cell=[bm.verts[off+k] for k in range(18)]
        c=sum((v.co for v in cell[:6]),Vector())/6
        side=1 if c.x>0 else -1
        # Sample beyond the perimeter as well: losing even one corner
        # to the sloping shoulder shows up as a loose sliver in a grazing view.
        safe=c.z<3.22 and math.hypot(c.y-25.6,c.z+1.8)>7.245
        for v in cell[:6]:
            if not safe:break
            p=c+(v.co-c)*1.36
            skinx=sample(skin,p.y,p.z,side)
            blocker=sample(adjacent,p.y,p.z,side)
            if skinx<12.15 or blocker>=skinx-.28 or abs(skinx-abs(c.x))>.34:safe=False
        if safe:valid.append((c,cell))
        else:removed.extend(cell)
    for c,cell in valid:
        if sum(1 for p,_ in valid if (p-c).length<2.16)<3:
            removed.extend(cell)
    count=len(bm.verts)//18
    if removed:bmesh.ops.delete(bm,geom=removed,context='VERTS')
    bm.to_mesh(obj.data);bm.free();obj.data.update()
    proof=dict(original=count,trimmed=len(removed)//18,retained=len(obj.data.vertices)//18)
    print('PV2ART edge cleanup',proof,flush=True)
    (dest/'panel_edges.json').write_text(json.dumps(proof),encoding='utf-8')

def design(ctx):
    global steel,knurl,edgeGold,shade,glow,satin
    for k in ('sc','body','output','dest','mesh','sample','plane','pic','poly','inset','surf','olive','midori','ink','jet','black','blackChrome','green','tint','silk','leaf','titan','silver','lower','oxide','smoke','S'):
        globals()[k]=ctx[k]
    steel=surf('R3 / Sable nickel',(.18,.201,.204),.86,.242,.43,.24)
    knurl=surf('R3 / Matte olive',(.152,.224,.076),.60,.38,.72,.29)
    edgeGold=surf('R3 / Lime gold',(.265,.406,.114),.79,.276,.48,.25)
    satin=surf('R3 / Verdigris titanium',(.098,.164,.049),.75,.294,.51,.28)
    shade=surf('R3 / Dark ceramic',(.013,.019,.023),.32,.43,.46,.08)
    glow=surf('R3 / Luminous mineral',(.205,.674,.014),.13,.188,.0,.48,(.119,.693,.013,.63))
    # Remove the old floating linework and eccentric studs before applying the revised artwork.
    for ob in list(sc.objects):
        if ob.name.startswith('PV2 / ') and any('/ '+x+' / ' in ob.name for x in ('Safety','Release lever','Magazine catch')):
            ob.hide_render=True
        if ob.name.startswith('Filigree') and ob.type=='CURVE':
            pts=ob.data.splines[0].points
            y0,z0=pts[0].co[1:3]
            if -56<y0<-46 and 11<z0<11.6:ob.hide_render=True
    mesh('Sight bead').hide_render=True
    for name,finish in [('Release lever',midori),('Safety',tint),('Trigger',oxide),('Magazine catch',blackChrome)]:
        o=mesh(name);o.data.materials.clear();o.data.materials.append(finish)
        for face in o.data.polygons:face.material_index=0
    # The empty highlight ring below the three strokes had no centre.
    # Replace it on the local surface with a subdued flush detail.
    for o in list(sc.objects):
        if o.name.startswith('Jade rim') and o.type=='CURVE':
            p=o.data.splines[0].points[0].co
            if p[1]<-35:o.hide_render=True
    for side in (-1,1):
        depth=sample(mesh('Chassis'),-41.1,-2.10,side)
        if depth>5:
            plate('Index stud',[regular(-41.1,-2.10,r,48) for r in (1.08,.98,.89,.739)],
                  [depth-.03,depth+.046,depth+.078,depth+.056],[shade,olive,blackChrome],side,cap=lower)
    clean_grain()
    render_bead()
    render_trace()
    render_paddle()
    render_wing()
    render_bow()
    render_stud()
    bpy.context.view_layer.update()
def render_bead():
    # Level the luminous band in the graphic frame. The old bright rear spill is gone.
    seat=[(-130.52,37.18),(-130.52,40.39),(-129.19,41.73),(-110.12,41.73),(-108.58,37.18)]
    plaque('Fibre cover',seat,1.451,2.902,oxide,1,.145,.277)
    foot=[(-130.55,36.99),(-129.9,37.72),(-109.45,37.72),(-108.46,37.09),(-109.91,36.95)]
    plaque('Thin shoe',foot,2.1,4.2,blackChrome,1,.091,.14)
    for s in (-1,1):
        # Horizontal sight-window rim and fine dark return at each end.
        p=[(-129.99,38.02),(-129.99,40.18),(-129.12,41.42),(-110.56,41.42),(-109.45,38.02)]
        plaque('Housing',p,1.509,.148,lower,s,.069,.312)
        b=(-119.83,40.06)
        sizes=[(16.19,2.31),(15.97,2.159),(15.66,2.018),(15.26,1.824),(14.45,1.335)]
        plate('Window',[slot(*b,w,h) for w,h in sizes],[1.501,1.639,1.676,1.601,1.571],[shade,silk,steel,blackChrome],s,cap=jet)
        badge('Jade fibre',slot(*b,14.256,1.23),1.65,.164,glow,s,.072)
        badge('Light falloff',slot(b[0],b[1]+.355,13.27,.17),1.683,.069,green,s,.024)
        for sign in [-1,1]:
            yz=(b[0]+sign*8.919,39.951)
            badge('End key',regular(*yz,.403,36),1.577,.093,steel,s,.035)
            badge('Dark core',regular(*yz,.262,28),1.598,.074,black,s,.032)
        for j in range(4):
            badge('Micro ridges',slot(-127.23+j*.959,38.524,.402,.547,.49,.083),1.561,.078,blackChrome,s,.031)
        badge('Satin track',slot(-118.0,38.505,10.955,.166,0,.065),1.558,.076,titan,s,.016)
    # Thin top accent on the crown of the existing cover.
    p=slot(0,0,12.92,.86)
    badge('Top inlay',p,.092,.19,midori,1,.048).matrix_world=Matrix.Translation((0,-119.8,41.71))@Matrix.Rotation(-pi/2,4,'Y')
def render_trace():
    # Parallel tapered inlays, using the body surface instead of a constant-depth tube.
    surface=mesh('Chassis')
    variation=[]
    for s in (-1,1):
        def base(y,z):
            x=sample(surface,y,z,s)
            return x if x>10 else 11.90
        for j in range(3):
            y=-54.94+j*3.45
            linework=[(y-.40,11.373),(y+.75,11.373),(y+2.14,9.933),(y+6.471,8.473),
                      (y+8.762,5.79),(y+7.654,5.79),(y+5.981,7.799),(y+1.509,9.242)]
            # Keep a constant breathing gap on the bend rather than scaling about the centre.
            points=rounded(linework,.119,4)
            strip=rounded([(y+.008,11.183),(y+.61,11.183),(y+2.043,9.755),(y+6.333,8.289),
                         (y+8.274,5.981),(y+7.787,5.981),(y+6.115,7.978),(y+1.625,9.422)],.072,4)
            levels=[lambda y,z:base(y,z)-.062,lambda y,z:base(y,z)+.072,
                    lambda y,z:base(y,z)+.113,lambda y,z:base(y,z)+.087]
            a=[((l[0]+r[0])*.5,(l[1]+r[1])*.5) for l,r in zip(points,strip)]
            plate('Three cuts',[points,points,a,strip],levels,[black,steel,ink],s)
            # Ruled faces retain the angular silhouette without a convex-fill shortcut.
            vs=[(s*(base(p,q)+.089),p,q) for p,q in strip]
            import mathutils
            triangles=mathutils.geometry.tessellate_polygon([[Vector((p,q,0)) for p,q in strip]])
            fs=[tuple(t[::s]) if signed(strip)>0 else tuple(t[::-s]) for t in triangles]
            poly('Lacquer',vs,fs,glow if j==1 else edgeGold)
            variation.append([s,j,min(base(*p) for p in points),max(base(*p) for p in points)])
    (dest/'inlay_sample.json').write_text(json.dumps(variation),encoding='utf-8')
def render_paddle():
    # Offset ornamental edge bands line up with the recess, including the root of the ribbed area.
    shape=[(-26.08,6.38),(-24.81,9.18),(-22.04,10.42),(-6.24,9.77),(-4.46,8.73),(-4.51,3.06),(-6.1,2.55),(-22.16,2.33),(-24.87,3.56)]
    plaque('Paddle edge',shape,10.993,.623,olive,1,.13,.79)
    plaque('Paddle recess',inset(shape,-15.84,6.31,.941,.852),11.116,.223,blackChrome,1,.07,.71)
    plaque('Satin paddle',inset(shape,-15.84,6.31,.908,.788),11.23,.23,satin,1,.068,.67)
    # The long recessed accent keeps both edges clear of the former floating end.
    q=[(-19.11,7.72),(-8.40,7.83),(-6.55,6.51),(-7.38,5.17),(-18.57,5.29)]
    plaque('Window outline',q,11.278,.116,black,1,.048,.39)
    line1=[(-18.97,7.415),(-8.51,7.475),(-7.15,6.49),(-7.66,5.51),(-18.44,5.58)]
    plaque('Sunk bevel',line1,11.31,.084,midori,1,.032,.247)
    badge('Paddle highlight',slot(-13.588,6.576,8.667,.30,0,.14),11.35,.110,edgeGold,1,.033)
    boss('Lever jewel',-21.97,6.364,2.37,11.322,1)
    # A dark insert unifies the uneven original steps; silver grooves sit inside its trim.
    fin=[(-5.34,9.253),(7.8,9.12),(8.24,8.45),(8.24,3.986),(7.6,3.35),(-4.44,2.791),(-5.34,3.432)]
    plaque('Paddle glazing',fin,14.492,3.862,tint,1,.24,.47)
    plaque('Paddle grip edge',inset(fin,1.4,6.1,.939,.891),14.63,.305,steel,1,.089,.41)
    plaque('Paddle grip inlay',inset(fin,1.4,6.1,.9,.798),14.714,.167,oxide,1,.064,.367)
    for i in range(8):
        y=-3.18+i*1.302
        badge('Paddle groove',slot(y,6.176,.759,3.441,.248,.19),14.805,.19,satin,1,.066)
        badge('Grip highlight',slot(y-.179,6.11,.103,2.84,.248,.04),14.84,.09,edgeGold,1,.029)
    boss('Reverse pin',-22.066,6.34,1.56,11.516,-1)
def render_wing():
    for s in (-1,1):
        # Back section stays dark so the olive diagonal reads as one continuous sweep.
        base=[(46.28,5.38),(46.41,-1.93),(48.23,-3.866),(51.97,-5.22),(56.893,-2.249),
              (64.22,-.153),(64.21,2.94),(59.92,8.11),(54.22,12.685),(49.67,13.018)]
        plaque('Rear graphite',base,11.964,.617,midori,s,.123,.8)
        q=[(46.97,5.426),(47.04,-1.45),(48.5,-3.237),(52.15,-4.54),(56.49,-1.862),(63.32,.414),
           (63.51,2.643),(59.44,7.782),(54.26,11.61),(50.07,11.88)]
        plaque('Fender',q,12.141,.39,blackChrome,s,.14,.88)
        q=[(47.37,4.46),(47.5,-1.09),(48.97,-2.78),(52.21,-3.79),(56.25,-1.234),(62.71,.86),(62.87,2.496),
           (58.987,6.935),(54.05,11.13),(50.4,10.97)]
        plaque('Wing satin',q,12.21,.178,tint,s,.074,.9)
        q=[(48.63,.98),(50.76,-1.34),(52.52,-1.99),(55.93,.129),(61.23,1.834),(59.21,3.67),(52.69,1.19)]
        plaque('Rear inlay',q,12.312,.226,oxide,s,.065,.62)
        plaque('Lacquer line',[(50.07,.348),(52.33,-1.282),(55.746,.69),(59.46,1.954),(55.588,1.122),(52.31,-.639)],12.38,.176,satin,s,.055,.239)
        # Pivot and shoulder share the same drawing centre. Hide both inherited off-axis caps.
        cy,cz=54.88,7.45
        wing=[(31.83,18.39),(33.19,20.55),(48.403,15.94),(56.604,10.384),(58.05,8.97),
             (58.307,6.330),(56.721,4.646),(54.202,4.10),(52.499,4.936),
             (45.14,12.246),(32.604,16.605)]
        plaque('Wing shoulder',wing,13.99,1.667,oxide,s,.227,.715)
        edge=inset(wing,45.35,12.36,.978,.952)
        plaque('Top satin',edge,14.136,.389,satin,s,.143,.76)
        q=[(32.83,18.46),(33.492,19.824),(47.884,15.477),(54.29,11.02),(51.71,8.611),
             (45.877,13.024),(33.526,17.133)]
        plaque('Thumb bevel',q,14.302,.293,edgeGold,s,.107,.49)
        q=[(33.28,18.472),(33.76,19.321),(47.632,15.112),(53.77,10.915),(51.642,9.196),
             (45.945,13.40),(33.764,17.516)]
        plaque('Wing knurl bed',q,14.423,.231,blackChrome,s,.072,.46)
        ridges('Wing grooves',(39.64,16.557),9,1.117,1.274,.558,-.311,14.523,knurl,s,.19)
        badge('Wing glint',slot(48.54,12.86,4.96,.404,-.593,.18),14.50,.135,edgeGold,s,.051)
        badge('Pivot sleeve',regular(cy,cz,3.275,96),14.43,2.426,midori,s,.207)
        boss('Concentric pivot',cy,cz,2.854,14.57,s)
def bow_overlay(name,paths,d,depth,material,s):
    artwork=bpy.data.curves.new(name,'CURVE')
    artwork.dimensions='2D';artwork.fill_mode='BOTH';artwork.resolution_u=8
    artwork.extrude=depth
    for j,p in enumerate(paths):
        points=p if (signed(p)>0)==(j==0) else p[::-1]
        spline=artwork.splines.new('POLY');spline.points.add(len(points)-1)
        for q,(y,z) in zip(spline.points,points):q.co=(y,z,0,1)
        spline.use_cyclic_u=True
    obj=bpy.data.objects.new(name,artwork)
    sc.collection.objects.link(obj)
    obj.matrix_world=Matrix(((0,0,s,d*s),(1,0,0,0),(0,1,0,0),(0,0,0,1)))
    artwork.materials.append(material)
def render_bow():
    # Rounded, openwork graphic. The three dark interiors remain the original game mesh.
    outline=rounded([(-13.946,-3.874),(-5.98,-4.1),(-1.201,-8.183),(.21,-12.147),(.289,-18.649),
        (-1.877,-23.819),(-5.70,-26.63),(-13.989,-26.63),(-13.70,-24.036),(-12.77,-20.73),
        (-12.346,-17.55),(-12.215,-15.3),(-12.421,-12.30),(-12.866,-9.1),(-13.805,-5.773)],.883,9)
    openings=[
        rounded([(-11.713,-5.224),(-7.917,-5.224),(-5.19,-7.137),(-4.32,-9.27),(-5.031,-10.302),(-10.367,-10.302)],1.255,12),
        rounded([(-10.03,-11.614),(-3.342,-11.614),(-2.441,-13.434),(-2.437,-17.018),(-3.514,-18.718),(-10.01,-18.718)],1.398,12),
        rounded([(-10.43,-20.037),(-5.114,-20.037),(-4.27,-21.068),(-5.20,-23.321),(-7.787,-25.732),(-11.852,-25.732)],1.25,12)]
    centers=[(-8.112,-7.57),(-6.344,-15.16),(-8.14,-22.883)]
    for s in (1,-1):
        drawpaths=[outline]+openings
        bow_overlay('VB / Bow face',drawpaths,2.895,.132,satin,s)
        for loop,(y,z) in zip(openings,centers):
            plate('Polished looping rim',[inset(loop,y,z,1.066,1.081),inset(loop,y,z,1.025,1.032),
                   loop,inset(loop,y,z,.888,.88),inset(loop,y,z,.87,.865)],
                  [3.012,3.147,3.151,2.827,2.51],[olive,edgeGold,steel,oxide],s)
        plate('Bow outline',[outline,inset(outline,-7.75,-15.2,.954,.983)],[2.894,3.073],[tint],s)
        pic('Grip accent',[(s*3.058,y,z) for y,z in
            [(-13.044,-5.56),(-12.11,-9.449),(-11.598,-12.487),(-11.47,-15.31),
             (-11.664,-18.64),(-12.237,-21.892),(-13.059,-24.913)]],.105,edgeGold)
        for z in (-10.96,-19.387):
            badge('Satin separation',slot(-7.41,z,3.31,.286,0),3.096,.156,midori,s,.041)
def render_stud():
    # Project the native octagonal pad and register the badge on the pad rather than the lever.
    pad=mesh('Magazine catch')
    front=max(v.co.x for v in pad.data.vertices)
    flat=[v.co for v in pad.data.vertices if front-v.co.x<.09]
    y,z=[(min(p[i] for p in flat)+max(p[i] for p in flat))*.5 for i in (1,2)]
    x=front
    # Black, brushed and translucent bands share one measured art centre.
    outer=rounded(regular(y,z,4.91,8,.315),.486)
    badge('Stud outside',outer,x+.135,.472,blackChrome,1,.098)
    badge('Stud brushed surround',inset(outer,y,z,.936,.936),x+.238,.251,satin,1,.095)
    boss('Diamond catch',y,z,3.736,x+.273,1,True)
    (dest/'badge_alignment.json').write_text(json.dumps({'face_centre':[y,z],'overlay_centre':[y,z]}),encoding='utf-8')
    print('PV2ART aligned button',round(y,2),round(z,2),flush=True)
