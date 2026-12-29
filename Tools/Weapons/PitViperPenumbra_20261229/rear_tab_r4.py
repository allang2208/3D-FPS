"""DEB-01 / R4. Curved edges for the rear control. The side outline and
projection are inherited from R3. All shapes are exterior game artwork.
"""
from math import pi,sin,cos,exp
import bpy,bmesh
from mathutils import Vector
from mathutils.kdtree import KDTree
import rear_tab_r3 as ref

# The same closed profiles drive both source and baked versions.
TAB='DEB / Low swept tab'
PAD='DEB / Round heel pad'
SEAT='DEB / Ceramic saddle'
STUDS=('DEB / Inner roll','DEB / Upper roll')
CONTROLS=(TAB,PAD,SEAT)+STUDS
paint={
    'velvet':('Carbon veil',(.047,.051,.056),.462,.39,.068),
    'flat':('Graphite grain',(.058,.060,.063),.477,.36,.077),
    'satin':('Rolled edge',(.081,.087,.094),.332,.68,.061),
    'bead':('Cut shoulder',(.120,.126,.132),.329,.73,.054),
    'crest':('Brushed crest',(.112,.119,.128),.368,.70,.078),
    'lip':('Heel radius',(.058,.062,.070),.368,.54,.063),
    'smoke':('Soft undercut',(.022,.025,.030),.446,.41,.065),
    'seam':('Contact groove',(.008,.009,.011),.55,.21,.049),
    'seat':('Satin ivory',(.59,.594,.568),.356,.30,.044),
    'edge':('Rolled ivory',(.656,.66,.636),.297,.39,.045),
}
def sample_pair(a,b,n):
    # Keep the paired paths in the same phase at every original corner.
    pa=[Vector(t) for t in ref.trace(a,32)];pb=[Vector(t) for t in ref.trace(b,32)]
    for q in (pa,pb):
        for _ in range(3):
            q[:]=[p*.36+(q[(i+4)%len(q)]+q[i-4])*.32 for i,p in enumerate(q)]
    weights=[0.]
    for i in range(len(pa)):
        costs=[]
        for q in (pa,pb):
            u=q[i]-q[i-1];v=q[(i+1)%len(q)]-q[i]
            costs.append(v.length+11.*u.angle(v,0.))
        weights.append(weights[-1]+max(costs))
    j=0;ret=[[],[]]
    for k in range(n):
        d=weights[-1]*k/n
        while weights[j+1]<d:j+=1
        h=(d-weights[j])/(weights[j+1]-weights[j])
        for path,q in zip(ret,(pa,pb)):
            path.append(q[j].lerp(q[(j+1)%len(q)],h))
    return ret

def inset(path):
    out=[]
    for j,p in enumerate(path):
        t=((p-path[j-1]).normalized()+(path[(j+1)%len(path)]-p).normalized()).normalized()
        out.append(Vector((-t.y,t.x)))
    return out

def plate(white,lod,side):
    if white:
        # Round the projecting tail locally. The underside is a curved return.
        a,b=list(ref.SEAT),list(ref.INNER)
        a[3]=(1027.,231.2,1034.0,239.1,1054.8,243.7)
        a[4]=(1064.6,245.8,1068.,251.4,1065.0,261.2)
        a[5]=(1061.8,274.8,1046.6,283.0,1031.4,284.)
        b[3]=(1026.,231.6,1034.2,241.3,1052.7,246.9)
        b[4]=(1060.7,249.9,1061.5,254.2,1057.8,259.4)
        b[5]=(1051.3,268.6,1036.7,273.6,1026.7,277.0)
        # Blended entry, rolled bevel, narrow transition into the ceramic plane.
        rings=[(.04,0.,8.48,'seat'),(0.,0.,9.37,'seat'),(.018,0.,9.58,'seat'),
               (.09,0.,9.75,'edge'),(.38,0.,10.21,'edge'),(.70,0.,10.57,'seat'),
               (.90,0.,10.712,'edge'),(1.,0.,10.758,'edge'),(1.,.62,10.79,'seat')]
        simplify=(None,None,[0,1,4,6,8],[0,2,8],[0,8])
        n=[164,78,40,23,16][lod+1]
    else:
        a,b=ref.PAD,ref.FACE
        # The chamfer and the shallow perimeter seat are one watertight skin.
        # The last few rows roll inward, so the graphite edge catches a light
        # without the old flat border graphics or a second floating shell.
        rings=[(.06,0.,10.50,'seam'),(.01,0.,10.77,'seam'),
               (0.,0.,10.98,'smoke'),(.04,0.,11.19,'smoke'),
               (.14,0.,11.38,'lip'),(.45,0.,11.82,'lip'),(.79,0.,12.10,'lip'),
               (.94,0.,12.22,'satin'),(1.,0.,12.267,'satin'),
               (1.,.49,12.286,'bead'),(1.,.82,12.279,'satin'),
               (1.,1.09,12.214,'smoke'),(1.,1.34,12.18,'seam'),
               (1.,1.55,12.18,'smoke'),(1.,1.88,12.228,'lip'),
               (1.,2.24,12.24,'flat')]
        simplify=(None,None,[0,2,4,6,8,10,13,15],[0,2,6,9,15],[0,4,15])
        n=[192,84,42,26,16][lod+1]
    A,B=sample_pair(a,b,n);normal=inset(B)
    out=[]
    for k in (simplify[lod+1] or range(len(rings))):
        blend,pull,d,m=rings[k]
        row=[]
        for j,first in enumerate(A):
            u,v=first.lerp(B[j],blend)+pull*normal[j]
            row.append(ref.point(u,v,d,side))
        out.append((row,m))
    return out

def roll(key,lod,s):
    x,y,w,h=(960.45,266.85,5.35,6.92) if key==STUDS[0] else (1000.,233.7,7.2,6.67)
    props=[(10.29,.9,'seam'),(10.74,1.,'seam'),(10.95,.973,'smoke'),
           (11.114,.846,'satin'),(11.17,.727,'lip'),(11.198,.65,'velvet')]
    if lod>0:props=[props[j] for j in [0,1,5]]
    n=[56,25,14][lod+1]
    return [([ref.point(x+w*scale*cos(2*pi*j/n),y+h*scale*sin(2*pi*j/n),d,s)
              for j in range(n)],m) for d,scale,m in props]

def paddle(lod,s):
    # Rounded cross section. The small upper ledge and lower bevel continue round
    # the two end caps; depth and section radius have independent tangent controls.
    prof=[
      (.19,11.69,'smoke',0),(.079,11.82,'lip',0),(.018,12.14,'crest',0),
      (.000,12.59,'crest',0),(.012,13.42,'crest',.07),(.047,14.27,'crest',.27),
      (.108,15.02,'crest',.73),(.203,15.69,'crest',1.),(.289,16.055,'crest',1.),
      (.345,16.212,'bead',.92),(.376,16.284,'satin',.36),
      (.402,16.322,'lip',.01),(.465,16.395,'velvet',0),
      (.589,16.478,'velvet',0),(.740,16.475,'velvet',0),
      (.778,16.446,'lip',0),(.803,16.403,'satin',0),
      (.845,16.300,'satin',0),(.914,16.145,'lip',0),
      (.962,15.91,'smoke',0),(.991,15.626,'smoke',0),
      (1.,15.300,'smoke',0),(.999,13.13,'smoke',0),
      (.946,11.94,'smoke',0),(.82,11.69,'smoke',0)]
    use=[None,[0,1,2,3,5,6,7,8,9,10,11,12,14,16,17,18,19,21,22,24],
         [0,2,3,6,8,10,12,14,17,19,21,22,24],
         [0,3,6,9,12,14,18,21,24],[0,3,7,11,15,21,24]][lod+1]
    prof=[prof[i] for i in use] if use else prof
    ends=[(0.,1.),(.0009,.75),(.0031,.52),(.0072,.295),(.0123,.141),(.0185,.044),(.026,0.)]
    ends=[ends[j] for j in [[0,1,2,3,4,5,6],[0,1,3,4,6],[0,2,4,6],[0,4,6],[0,6]][lod+1]]
    if lod<=0:
        data=[(.044,0),(.078,0),(.139,0),(.215,0),(.288,0),(.359,0),
              (.413,0),(.469,0),(.520,0),(.563,0),(.603,0),(.633,0)]
        if lod<0:
            data.extend((.031+.02*j,0) for j in range(30))
        for j in range(8):
            mid=.66+j*.0408
            relief=[(-.017,0),(-.011,.17),(-.006,.87),(.003,1.),(.008,.46),(.014,0)]
            if lod<0:relief=[(-.017,0),(-.012,.043),(-.009,.28),(-.005,.91),(-.002,1.),(.003,1.),(.006,.79),(.009,.19),(.013,0.)]
            for dt,k in relief:
                data.append((mid+dt,k*(.73 if j in (0,7) else 1.)))
        data=sorted(data)
    else:
        data=[(t,0) for t in ([.06,.12,.22,.32,.42,.50,.58,.654,.73,.81,.9,.95],
                               [.12,.29,.45,.59,.724,.87],[.24,.46,.68,.87])[lod-1]]
    sections=[(t,cut,0.) for t,cut in ends]+[(t,0.,g) for t,g in data]+[(1-t,cut,0.) for t,cut in ends[::-1]]
    result=[]
    for t,cut,g in sections:
        u0=903.32+103.05*t;u1=902.95+99.11*t
        y0=ref.eased(u0,ref.TOP)
        # Remove the control point kink at the nose before rounding the corner.
        y1=ref.eased(u1,[(902.7,233.25),*ref.UNDER[1:]])
        row=[]
        for h,d,m,r in prof:
            # Grooves die out before both edges, keeping a continuous highlight.
            v=h+(.50-h)*cut*(.298-.056*t)+.015*g*r
            u=u0+(u1-u0)*v-.23*g*r
            y=y0+(y1-y0)*v
            depth=d+(14.08-d)*cut*(.236-.024*t)-.126*t+.09*sin(pi*t)-.033*r*g
            row.append(ref.point(u,y,depth,s))
        result.append((row,[m for h,d,m,r in prof]))
    return result

def piece(key,lod,sign):
    if key==TAB:return paddle(lod,sign)
    if key in STUDS:return roll(key,lod,sign)
    return plate(key==SEAT,lod,sign)

def geometry(name,key,lod,s):
    rows=piece(key,lod,s)
    verts=[];fs=[];colours=[]
    for j,(points,ma) in enumerate(rows):
        n=len(points);verts.extend(points)
        if not j:continue
        for i in range(n):
            a=(j-1)*n+(i-1)%n;b=(j-1)*n+i
            fs.append([a,b,b+n,a+n])
            colours.append(ma[i] if isinstance(ma,list) else ma)
    fs.extend((list(range(n)),list(range(len(verts)-n,len(verts)))))
    if key==TAB:colours+=['lip','lip']
    else:colours+=[rows[0][1],rows[-1][1]]
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],fs)
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free();me.update()
    # Leave the matte front plane planar. Independently smooth the tangent arcs.
    me.set_sharp_from_angle(angle=.94)
    for f in me.polygons:f.use_smooth=len(f.vertices)==4
    return me,colours

def curved_return(chassis):
    # The original narrow trim has a stepped series of cross sections. Retain the
    # tangent end points, distribute the whole fillet over each complete strip,
    # and derive the shading normals from the same surface as the coordinates.
    from math import copysign
    me=chassis.data
    bm=bmesh.new();bm.from_mesh(me)
    cross=[(12.20,0.,0.),(12.362,.036,.445),(12.497,.121,1.),
           (13.584,1.207,1.),(13.669,1.342,2.31),(13.704,1.497,30.)]
    def depth(x):
        x=abs(x)
        if x<=12.20:return 0.,0.
        for j in range(1,len(cross)):
            a,u,v=cross[j-1];b,U,V=cross[j]
            if x<=b:
                t=(x-a)/(b-a)
                return u+t*(U-u),v+t*(V-v)
        return 1.497,30.
    def curve(x,z,soft=True):
        d,slope=depth(x)
        y=41.278-d;dy=0.;dx=1.
        for level,fall,turn,w in [(1.209,.205,.429,2.22),(-5.373,.616,.774,2.71),(-10.777,.47,-1.203,2.09)]:
            q=level-fall*d-z
            if soft and -w<q<w:
                f=(q+w)/(2*w)
                value=w*f*f
            else:
                value=max(q,0.);f=float(q>0.)
            y+=turn*value;dy+=turn*f;dx+=fall*turn*f
        n=Vector((copysign(slope*dx,x),1.,dy)).normalized()
        return y,n
    # Cut before warping so neighboring triangles always share the same positions.
    for z in (3.6,2.9,2.15,1.4,.7,0.,-.7,-1.45,-2.34,-3.13,-3.94,-4.71,
              -5.48,-6.25,-7.02,-7.79,-8.56,-9.32,-10.05,-10.78,-11.49,-12.20,-12.91,-13.65):
        mid=curve(12.5,z,False)[0]
        faces=[a for a in bm.faces if
               min(v.co.z for v in a.verts)<z<max(v.co.z for v in a.verts) and
               any(abs(v.co.x)>11.95 and abs(v.co.y-mid)<7.5 for v in a.verts)]
        if not faces:continue
        group=set(faces)
        for face in faces:group.update(face.edges);group.update(face.verts)
        bmesh.ops.bisect_plane(bm,geom=list(group),dist=.00005,plane_co=(0,0,z),plane_no=(0,0,1))
    for v in bm.verts:
        x,y,z=v.co
        if abs(x)<9.55 or not -13.65<=z<=3.6:continue
        before=curve(x,z,False)[0];after=curve(x,z)[0]
        err=y-before
        if abs(err)>2.8:continue
        influence=min(1.,(2.8-abs(err))/1.8)*min(1.,max(0.,(abs(x)-9.55)/2.2))
        # The former lower knuckle already has a tiny round-off. Blend that
        # old radius out of the middle of the new return, leaving planar ends.
        v.co.y+=influence*(after-before)
    bm.normal_update()
    for f in bm.faces:
        c=f.calc_center_median()
        if -14<c.z<4 and abs(c.x)>11.6 and abs(c.y-curve(c.x,c.z)[0])<1.0:f.smooth=True
    bm.to_mesh(me);bm.free();me.update()
    normals=[tuple(n.vector) for n in me.corner_normals]
    for i,loop in enumerate(me.loops):
        x,y,z=me.vertices[loop.vertex_index].co
        if not (11.8<=abs(x)<=13.708 and -14.5<z<4.6):continue
        ground,n=curve(x,z)
        if abs(y-ground)>.45:continue
        if abs(x)>13.702:n=Vector((copysign(1.,x),0,0))
        normals[i]=tuple(n)
    me.normals_split_custom_set(normals)

def mask_return():
    # Same ivory / graphite transition as the game atlas, including in the master.
    m=next(m for m in bpy.data.materials if m.name.startswith('Limestone'))
    nt=m.node_tree
    node=next(x for x in nt.nodes if x.type=='MATH' and x.operation=='LESS_THAN' and abs(x.inputs[1].default_value+2.1)<.0001)
    y=node.inputs[0].links[0].from_node.outputs[1]
    def mathop(op,a,b):
        x=nt.nodes.new('ShaderNodeMath');x.operation=op
        for j,q in enumerate((a,b)):
            if isinstance(q,float):x.inputs[j].default_value=q
            else:nt.links.new(q,x.inputs[j])
        return x.outputs[0]
    field=mathop('MULTIPLY',mathop('GREATER_THAN',y,37.),mathop('LESS_THAN',y,56.))
    nt.links.new(mathop('ADD',-2.1,mathop('MULTIPLY',field,-14.62)),node.inputs[1])

def apply(sc,group,surface,high,assign):
    curved_return(bpy.data.objects['PV2 / Chassis'])
    if high:mask_return()
    for o in list(sc.objects):
        if o.type in ('MESH','CURVE') and assign(o)[0]=='WPN_Safety':
            bpy.data.objects.remove(o,do_unlink=True)
    colours={k:ref.matte(*v) for k,v in paint.items()}
    for sign in (1,-1):
        for k in CONTROLS:
            mesh,values=geometry(k,k,-1 if high else 0,sign)
            styles=list(dict.fromkeys(values))
            for m in styles:mesh.materials.append(colours[m])
            for f,m in zip(mesh.polygons,values):f.material_index=styles.index(m)
            ob=bpy.data.objects.new(k,mesh);group.objects.link(ob)
            ob['joint']='WPN_root' if k==SEAT else 'WPN_Safety'
            ob['section']=0
    bpy.context.view_layer.update()

def distant(source,key,n,palette):
    # Re-sample the same parametric surface. Do not rely on Blender vertex order.
    import atlas
    s=1 if source.vertices[0].co.x>0 else -1
    me,colours=geometry(key+' / LOD'+str(n),key,n,s)
    me.materials.append(source.materials[0])
    uv=me.uv_layers.new(name='UVMap')
    for f,m in zip(me.polygons,colours):
        mat='DEB / '+paint[m][0]
        tag=atlas.field(mat,f.normal,f.center,key)
        for i in f.loop_indices:
            uv.data[i].uv=atlas.coord(mat,tag,me.vertices[me.loops[i].vertex_index].co,f.normal,palette)
    tree=KDTree(len(source.vertices))
    for v in source.vertices:tree.insert(v.co,v.index)
    tree.balance()
    old=source.color_attributes['Contact'].data
    dst=me.color_attributes.new(name='Contact',type='FLOAT_COLOR',domain='POINT')
    for v in me.vertices:dst.data[v.index].color=old[tree.find(v.co)[1]].color
    return me
