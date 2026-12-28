"""Exterior styling study. Coordinates are fractions of the R1 artboard, not engineering dimensions."""
import bpy, math, bmesh
from math import sin,cos,pi,radians
from mathutils import Vector,Matrix
def material(label,color,metallic,roughness,grain=0):
    m=bpy.data.materials.new('Nº 725 | '+label)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metallic
    bs.inputs['Roughness'].default_value=roughness
    m.diffuse_color=(*color,1)
    n=m.node_tree.nodes.new;link=m.node_tree.links.new
    if grain:
        tx=n('ShaderNodeTexCoord');tx.location=(-1150,0)
        coord=n('ShaderNodeVectorMath');coord.operation='MULTIPLY';coord.location=(-950,0)
        link(tx.outputs['Object'],coord.inputs[0])
        noise=n('ShaderNodeTexNoise');noise.location=(-570,140)
        coord.inputs[1].default_value=(48,400,890) if grain==1 else (1,1,1)
        link(coord.outputs[0],noise.inputs[0]);noise.inputs['Scale'].default_value=1 if grain==1 else 1920
        noise.inputs['Detail'].default_value=4 if grain==1 else 2
        fac=noise.outputs['Fac']
        if grain==2:
            # Twill yarns in diagonal pairs across the two sides.
            weaves=[]
            for j in (1,-1):
                rot=n('ShaderNodeVectorRotate');rot.rotation_type='Y_AXIS';rot.inputs['Angle'].default_value=j*.76;rot.location=(-810,-j*330)
                link(tx.outputs['Object'],rot.inputs['Vector'])
                wave=n('ShaderNodeTexWave');wave.location=(-600,-j*340)
                wave.inputs['Scale'].default_value=212;wave.bands_direction='X'
                link(rot.outputs[0],wave.inputs['Vector']);weaves.append(wave.outputs[0])
            mix=n('ShaderNodeMath');mix.operation='MULTIPLY';mix.location=(-360,-120)
            for j in range(2):link(weaves[j],mix.inputs[j])
            fac=mix.outputs[0]
        ramp=n('ShaderNodeValToRGB');ramp.location=(-260,270)
        c=ramp.color_ramp
        if grain==1:
            c.elements[0].position=.16;c.elements[0].color=(.021,.0041,.002,1)
            c.elements[1].position=.81;c.elements[1].color=(.31,.102,.035,1)
            for v,co in [(.345,(.052,.010,.003)),(.42,(.153,.046,.015)),(.49,(.062,.014,.005)),(.64,(.196,.055,.013))]:
                c.elements.new(v).color=(*co,1)
            bs.inputs['Coat Weight'].default_value=.43;bs.inputs['Coat Roughness'].default_value=.205
        else:
            c.elements[0].color=(*[v*.55 for v in color],1)
            c.elements[1].color=(*[v*(2.8 if grain==2 else 1.45) for v in color],1)
        link(fac,ramp.inputs[0]);link(ramp.outputs[0],bs.inputs['Base Color'])
        b=n('ShaderNodeBump');b.location=(-210,-100);b.inputs['Strength'].default_value=.25 if grain==2 else .12
        b.inputs['Distance'].default_value=.00011;link(fac,b.inputs['Height']);link(b.outputs[0],bs.inputs['Normal'])
    return m

def palette():
    global steel,champagne,onxy,ti,pad,wood,fiber,black,polish
    steel=material('Graphite satin',(.071,.087,.105),.895,.296,3)
    champagne=material('Satin champagne',(.83,.42,.102),.935,.232)
    onxy=material('Black chrome',(.018,.024,.031),.85,.227)
    ti=material('Smoked titanium',(.213,.257,.286),.91,.319,3)
    pad=material('Rubber',(.014,.018,.022),.09,.52,3)
    wood=material('Oil walnut',(.148,.038,.008),.03,.275,1)
    fiber=material('Obsidian twill',(.035,.045,.059),.51,.282,2)
    black=material('Recess',(.004,.006,.009),.35,.445)
    polish=material('Polished silver',(.5,.565,.615),.96,.18)

def group(name):
    global coll
    coll=bpy.data.collections.new('725 X  /  '+name)
    bpy.context.scene.collection.children.link(coll)

def mesh(name,v,f,mat,bev=0,smooth=True,layer='frame'):
    name='X • '+name
    m=bpy.data.meshes.new(name);m.from_pydata([tuple(t*.001 for t in a) for a in v],[],f)
    m.materials.append(mat)
    bm=bmesh.new();bm.from_mesh(m)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if smooth:
        for face in bm.faces: face.smooth=True
        for edge in bm.edges:edge.smooth=edge.calc_face_angle(0)<.63
    bm.to_mesh(m);bm.free();m.update()
    o=bpy.data.objects.new(name,m);coll.objects.link(o);o['panel']=layer
    if bev:
        b=o.modifiers.new('Soft perimeter','BEVEL');b.width=bev*.001;b.segments=4;b.harden_normals=True
        b.limit_method='ANGLE';b.angle_limit=.46
        o.modifiers.new('Planar reflections','WEIGHTED_NORMAL')
    return o

def sp(v,exp):return math.copysign(abs(v)**exp,v)
def loft(name,rows,mat,exp=.5,n=40,bev=0,layer='frame',orient='X'):
    v=[];f=[]
    for i,row in enumerate(rows):
        t,z,w,h=row[:4];slope=row[4] if len(row)>4 else 0
        for j in range(n):
            a=2*pi*j/n;y=w*sp(cos(a),exp);dz=h*sp(sin(a),exp)
            v.append((t+dz*slope,y,z+dz) if orient=='X' else (z+dz,y,t+dz*slope))
            if i:
                k=i*n+j;l=i*n+(j+1)%n
                f.append((k-n,l-n,l,k))
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    return mesh(name,v,f,mat,bev,layer=layer)

def panel(name,outline,y0,y1,mat,bev=.2,layer='frame'):
    n=len(outline);v=[(x,y,z) for y in [y0,y1] for x,z in outline]
    f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    f.extend([(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    return mesh(name,v,f,mat,bev,layer=layer)

def stud(name,x,y,z,r,depth,mat,n=40,bevel=.12,phase=0,layer='details'):
    v=[(x+r*cos(2*pi*j/n+phase),t,z+r*sin(2*pi*j/n+phase)) for t in (y-depth/2,y+depth/2) for j in range(n)]
    f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    f+= [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,v,f,mat,bevel,layer=layer)
def journal(x,w,z,r):
    for sig in (-1,1):
        for h,scale,d,m,n in [(0,1.14,1,black,48),(.27,1,.92,ti,48),(.65,.82,.5,onxy,48),(.82,.68,.4,champagne,48),(1,.55,.36,steel,48),(1.21,.245,.12,black,6)]:
            stud('Dial',x,sig*(w+h),z,r*scale,d,m,n,.075,.22)
def wire(name,route,r,mat,layer='details'):
    v=[];f=[];n=10
    for i,p in enumerate(route):
        tangent=(Vector(route[min(i+1,len(route)-1)])-Vector(route[max(i-1,0)])).normalized()
        ax=tangent.cross(Vector((0,1,0))).normalized()
        by=tangent.cross(ax).normalized()
        for j in range(n):
            a=2*pi*j/n
            v.append(Vector(p)+r*(ax*cos(a)+by*sin(a)))
            if i:
                k=i*n+j;l=i*n+(j+1)%n;f.append((k-n,l-n,l,k))
    f.extend([tuple(range(n)),tuple(range(len(v)-n,len(v)))])
    return mesh(name,v,f,mat,layer=layer)

def finish():
    palette()
    group('01   •   Precision spine')
    # Retain the native wrist and close the exposed end entirely under the ferrule.
    wrist=bpy.data.objects['01 • Circassian stock']
    bm=bmesh.new();bm.from_mesh(wrist.data)
    geo=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-7,
        plane_co=(.285,0,0),plane_no=(1,0,0),clear_outer=True)
    bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary])
    bm.to_mesh(wrist.data);bm.free();wrist.data.update()
    old=bpy.data.objects['03 • Heel binding'];old.hide_render=old.hide_viewport=True
    # Rolled asymmetric wrist transition.
    loft('Grip heel',[(280,10,16,29),(282,10,17,32.7),(286,10,17.45,34.4),(290,10,17.25,34.3),(294,9.5,16.65,33.7),(297,9.5,16.35,32.2),(301,9,15.6,29),(305,8.5,14.1,25),(308,8,13,20),(313,6,12.1,16),(321,5,12,12.9)],steel,.712,56,.48)
    for x,m,w in [(285.7,onxy,1.85),(287.75,champagne,1.55),(290.4,ti,1.65)]:
        loft('Ferrule',[(x-w/2,10,17.49,34.59),(x,10,17.66,34.77),(x+w/2,10,17.49,34.59)],m,.71,52,.1)
    panel('Floating beam',[(299,26),(316,23),(334,21),(354,20),(419,17),(450,14),(464,9),(464,-13),(446,-17),(409,-12),(370,-10),(336,-10),(314,-14),(298,-20)],-11.8,11.8,steel,2.1)
    for s in [-1,1]:
        panel('Beam side',[(312,19),(354,16),(408,13.6),(450,10.5),(455,7),(450,-11),(403,-6),(351,-5.5),(326,-7),(310,-11)],11.3*s,12.4*s,ti,.47)
        panel('Beam inset',[(322,14),(362,12),(429,9),(448,7),(446,-6.9),(389,-2),(339,-2.7),(320,-5.5)],12.1*s,12.88*s,onxy,.35)
        panel('Shadow line',[(328,11.2),(370,9.5),(440,6),(437,-3),(395,.15),(338,.2),(325,-2.4)],12.8*s,13.06*s,fiber,.115)
        wire('Pinstripe',[(313,s*12.6,17.7),(367,s*12.6,14.55),(433,s*12.6,11.35)],.43,champagne)
    for x,z,w,r in [(305,5,14,7.3),(345,4.7,13.5,5.9),(424,2,13.5,5.9),(455,-3,15,7.6)]:
        journal(x,w,z,r)
    for x,z in [(345,4.7),(424,2)]:
        for a,b,r,m in [(z,21,13.55,steel),(20,23,12.3,onxy),(22.6,24.4,11.7,champagne),(24,38,8.05,polish),(30,37,9.6,onxy)]:
            loft('Comb post',[(a,x,r,r*.82),(b,x,r,r*.82)],m,1,36,.345,'frame','Z')
    for k in range(13):
        x=363+3.6*k;z=7.44-(x-363)*.057
        for s in (-1,1):
            wire('Index mark',[(x,s*13.1,z),(x,s*13.1,z-(4.7 if not k%3 else 2.7))],.193,champagne if k in [0,6,12] else polish)
    group('02   •   Floating comb')
    loft('Comb sled',[(313,36,8,2),(317,36,13,3.5),(337,35,14.6,4),(423,32.4,15.9,3.5),(451,31,14.5,3.5),(464,31,10,2),(466,31,7,1)],onxy,.52,48,.46,'comb')
    loft('Walnut cheek',[(307,43,5,3),(308,43.6,10,5.9),(311,44.1,13.4,8.3),(317,44.8,15.65,10.3),(326,45.2,16.45,11.35),(340,45.2,16.8,11.9),(375,44.7,17.4,12.3),(421,42.4,17.6,12.46),(442,41.5,17.4,12.3),(456,41.1,16.6,11.6),(465,41,14.7,10.45),(471,40,11,8.9),(474,39.7,7.5,6),(475,39.6,4,4)],wood,.729,52,.55,'comb')
    for s in (-1,1):
        wire('Comb lip',[(319,13*s,35),(336,14.5*s,34.2),(390,15*s,32.6),(445,14.7*s,30.95),(455,13*s,30.3)],.495,champagne,'comb')
    group('03   •   Heel and lower bow')
    # An open negative space edged by a split, curved lower strut.
    arch=[(298,-18.8,10,4.1),(306,-19.8,10.4,6),(318,-20.5,9.5,6),(338,-23.5,8,5.2),(366,-30.7,7.1,4.7),(394,-40.2,6.6,4.55),(421,-51.8,7.5,5),(446,-64.4,9,6.05),(460,-70.6,11,7),(467,-71.2,11,6.6)]
    loft('Swept lower chord',arch,ti,.64,32,.55)
    for s in [-1,1]:
        wire('Lower inlay',[(x,s*w,z) for x,z,w,h in arch],1.7,onxy)
        wire('Lower highlight',[(x,s*(w+1.5),z+.3) for x,z,w,h in arch],.49,champagne)
    panel('Rising brace',[(393,-7),(412,-9),(439,-47),(460,-55),(464,-74),(443,-65),(434,-56),(423,-39)],-6,6,steel,1.3)
    for s in [-1,1]:
        panel('Brace polish',[(403,-10),(408,-10),(442,-55),(433,-48)],s*5.9,s*6.25,champagne,.11)
    def heel(k,x,w,h,span,m):
        loft(k,[(x,-26,w-1.4,h-2,.036),(x+.4,-26,w-.4,h-.45,.036),(x+.94,-26,w,h,.036),(x+span-1,-26,w,h,.036),(x+span,-26,w-.78,h-.7,.036)],m,.73,52,.23,'pad')
    loft('Heel spar',[(438,-8,9,9),(443,-10,13,18),(450,-15,14.45,27),(455,-22,15.5,41),(461,-26,15.75,53),(466,-26,15.8,53.6),(469,-26,15,53)],steel,.55,44,.36,'pad')
    heel('Damper shell',467,17,54,6,ti)
    heel('Damper pinstripe',473,17.46,54.3,2.3,champagne)
    heel('Heel plate',475,18,54.8,6.4,onxy)
    heel('Rubber overmould',480,19.6,55.9,17.9,pad)
    for s in (-1,1):
        for k in range(-7,8):
            z=-26+6.3*k
            y=19.6*pow(1-abs((z+26)/55.9)**(2/.73),.73/2)
            x=484+(z+26)*.036
            panel('Heel tread',[(x,z+.9),(x+9,z+2),(x+10,z-.4),(x+1,z-1.6)],s*(y-1.1),s*(y+.14),black,.35,'pad')
    journal(461,15.8,-49,5.4)
    group('04   •   Forearm inserts')
    # Intersect the sculpted wood along the existing side silhouette on each face.
    from mathutils.bvhtree import BVHTree
    body=bpy.data.objects['02 • Matching splinter forend']
    surf=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
    for s in [-1,1]:
        def at(x,z,d):
            hit=surf.ray_cast(Vector((x,s*50,z))*.001,Vector((0,-s,0)))[0]
            return (x,(hit.y*1000+s*d) if hit else 18*s,z)
        for padsize,d,m in [(1.75,.29,onxy),(.97,.51,champagne),(0,.69,steel),(-2,.86,fiber)]:
            v=[];f=[];nx=83;ny=13
            for i in range(nx):
                p=i/(nx-1)
                x=-150+187*p+padsize*(2*p-1)
                centre=42.8+1.55*math.sin(pi*p-.85)
                width=(10.3+padsize+2.3*p)*pow(max(.004,math.sin(pi*p)),.38)
                for j in range(ny):
                    q=j/(ny-1)
                    v.append(at(x+(q-.5)*5,centre+width*(q*2-1),d))
                    if i and j:
                        a=i*ny+j;f.append([a-ny-1,a-1,a,a-ny])
            ob=mesh('Twill field',v,f,m,layer='inlay')
            solid=ob.modifiers.new('Rolled edge','SOLIDIFY');solid.thickness=.00019;solid.offset=0
            b=ob.modifiers.new('Rounded edge','BEVEL');b.width=.000078;b.segments=2
        for i in range(12):
            x=-120+i*10.75;p=(x+150)/187
            a=42.8+1.55*sin(pi*p-.85)
            h=5+2.35*sin(pi*p)
            wire('Vane', [at(x+q*4,a+q*h,1.02) for q in [-1,-.75,-.5,-.25,0,.25,.5,.75,1]],.66,ti if i not in [0,11] else champagne,'inlay')
        for x in [-139,22]:
            x,y,z=at(x,43,1)
            stud('Escutcheon',x,y,z,3.05,.95,champagne,32,.13,layer='inlay')
            stud('Stud',x,y+.5*s,z,2.45,.61,steel,32,.15,layer='inlay')
            stud('Socket',x,y+.83*s,z,1.18,.2,onxy,6,.06,layer='inlay')
