"""DEB-01 R3 | replacement of the cosmetic rear control for the Viper game skin.

The tracing coordinates below are pixels of the supplied 1344 x 756 colour view,
registered to the slide seam and upper grip medallion. Depth is authored in the
existing character-art coordinate system. Both skins retain the same rig group.
"""
import math
from mathutils import Vector
import bpy
from math import sin,cos,pi,exp

def point(u,v,depth,s):
    return (s*depth,25.97632+(u-885.6)*.2465,12.61+(214.8-v)*.24085)

def matte(name,col,rough,metal,grain):
    # Use the existing atlas and the procedural grain already used on the controls.
    m=next(x for x in bpy.data.materials if x.name.startswith('Graphite   |')).copy()
    m.name='DEB / '+name
    m.roughness=rough;m.metallic=metal;m.diffuse_color=(*col,1.)
    shader=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=(*col,1.)
    shader.inputs['Metallic'].default_value=metal
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Coat Weight'].default_value=.08
    if shader.inputs['Roughness'].is_linked:
        add=shader.inputs['Roughness'].links[0].from_node
        if add.type=='MATH' and add.operation=='ADD':
            amp=add.inputs[1].links[0].from_node
            amp.inputs[1].default_value=grain
            add.inputs[0].default_value=rough-.5*grain
    for n in m.node_tree.nodes:
        if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and not n.inputs[1].is_linked:
            n.inputs[1].default_value=(*col,1.)
        if n.type=='BUMP':n.inputs['Strength'].default_value=.074
    return m

def trace(nodes,steps):
    # One closed outline specified as a list of cubic segments.
    last=Vector(nodes[0]);pts=[]
    for ax,ay,bx,by,cx,cy in nodes[1:]:
        a,b,c=Vector((ax,ay)),Vector((bx,by)),Vector((cx,cy))
        for j in range(steps):
            t=j/steps;u=1.-t
            pts.append(tuple(last*u**3+a*(3*t*u*u)+b*(3*t*t*u)+c*t**3))
        last=c
    return pts

# Registered silhouettes of the dark lower pad and the inset edge of its satin face.
PAD=[(960.7,221.2),
 (963.1,218.8,965.4,218.1,969.6,219.0),
 (980.6,221.8,1004.2,232.0,1020.1,238.5),
 (1030.2,242.8,1039.5,245.5,1043.6,247.9),
 (1049.2,251.2,1051.8,256.5,1050.1,262.1),
 (1048.6,267.1,1045.4,269.1,1039.6,271.8),
 (1020.0,280.1,1014.0,289.3,1005.0,300.9),
 (1002.6,304.1,1000.2,305.0,996.0,304.3),
 (981.9,301.3,971.2,294.3,967.3,283.9),
 (964.7,276.6,962.7,264.3,959.5,253.8),
 (956.5,244.4,950.9,241.1,953.1,233.5),
 (954.5,228.9,957.4,224.4,960.7,221.2)]
FACE=[(962.5,222.9),
 (964.0,221.2,965.6,220.5,969.3,221.5),
 (980.7,224.6,1002.0,233.5,1018.3,240.4),
 (1029.2,245.2,1033.1,248.4,1036.8,252.0),
 (1040.3,255.3,1041.6,258.0,1039.9,260.7),
 (1038.4,263.1,1034.6,263.9,1029.4,266.1),
 (1015.9,271.7,1006.6,281.4,999.5,292.2),
 (997.1,295.6,995.7,296.5,992.6,295.9),
 (981.7,293.3,974.4,289.3,971.9,281.2),
 (969.6,274.2,967.4,262.4,963.9,252.9),
 (961.1,245.0,955.3,240.9,957.1,234.9),
 (958.2,230.8,960.2,225.3,962.5,222.9)]

# Short porcelain saddle around the lower edge; separate from the moving dark pad.
SEAT=[(948.1,224.3),
 (950.2,218.9,956.3,216.8,966.4,216.9),
 (979.2,217.4,993.5,217.1,1019.8,216.6),
 (1025.6,232.1,1032.1,240.0,1054.7,245.0),
 (1062.2,246.6,1065.4,251.2,1062.8,260.9),
 (1058.3,276.6,1044.7,283.8,1030.8,284.1),
 (1026.0,284.2,1020.0,292.1,1014.5,301.0),
 (1008.3,311.1,1005.4,322.8,1003.0,336.5),
 (994.6,336.5,984.2,336.2,974.7,335.6),
 (968.7,319.2,958.1,288.0,951.5,267.3),
 (946.5,252.4,941.6,244.4,942.5,236.0),
 (943.0,231.3,945.2,228.1,948.1,224.3)]
INNER=[(949.2,225.8),
 (953.6,220.2,956.6,218.1,966.0,218.0),
 (979.4,218.2,994.0,218.3,1019.2,218.0),
 (1024.1,231.7,1033.3,241.7,1052.9,246.6),
 (1059.1,248.2,1061.7,252.2,1059.5,258.3),
 (1051.3,265.7,1041.1,272.9,1027.4,276.8),
 (1021.6,279.3,1014.1,288.4,1008.5,297.4),
 (1000.5,311.2,998.9,319.9,998.0,334.7),
 (991.6,334.4,984.2,334.6,976.0,333.9),
 (970.4,317.7,960.4,288.0,953.7,266.3),
 (949.1,252.2,944.0,243.1,944.1,236.3),
 (944.7,230.2,946.5,228.9,949.2,225.8)]
def stack(surface,col,name,s,outer,inner,rows,steps,bone='WPN_Safety'):
    a,b=trace(outer,steps),trace(inner,steps)
    sh=surface.Sculpt()
    for i,(t,d,ma) in enumerate(rows):
        ring=[]
        for (x,y),(u,v) in zip(a,b):
            X=x+t*(u-x);Y=y+t*(v-y)
            ring.append(point(X,Y,d(X,Y) if callable(d) else d,s))
        ids=sh.row(ring)
        if i:sh.join(last,ids,ma)
        else:sh.face(ids,ma)
        last=ids
    sh.face(last,rows[-1][2])
    sh.make('DEB / '+name,col,bone)

def eased(x,keys):
    # Shape-preserving cubic interpolation along the outer edge of the artwork.
    if x<=keys[0][0]:return keys[0][1]
    if x>=keys[-1][0]:return keys[-1][1]
    for i in range(1,len(keys)):
        if x>keys[i][0]:continue
        a,f=keys[i-1];b,g=keys[i];h=b-a;t=(x-a)/h
        def slope(k):
            a=keys[max(k-1,0)];b=keys[min(k+1,len(keys)-1)]
            return (b[1]-a[1])/(b[0]-a[0])
        return f+(g-f)*(3-2*t)*t*t+h*t*(1-t)*((1-t)*slope(i-1)-t*slope(i))

TOP=[(903.3,218.5),(909.0,217.9),(926.0,218.1),(940.5,218.95),
     (954.0,220.3),(966.6,222.6),(980.7,226.8),(995.7,232.3),(1006.7,236.8)]
UNDER=[(902.7,230.5),(906.8,233.9),(919.8,234.2),(934.8,233.9),
       (947.5,234.36),(958.2,236.6),(970.2,240.9),(987.2,247.1),(1001.8,253.6)]
def wing(surface,group,s,high,top,face,edge,side,dark):
    # Full depth between the contact shoe, smooth rolled crest and thin undercut.
    # Tiny flutes are negative relief on the top edge only, never bright face markings.
    sh=surface.Sculpt()
    stations=[0.,.002,.0065,.013,.027,.048,.088,.14,.21,.28,.34,.415,.48,.54,.60,.63]
    for k in range(8):
        u=.657+k*.042
        stations.extend(u+t for t in ((-.016,-.010,-.006,0,.006,.01,.016) if high else (-.014,0,.014)))
    stations+=[.976,.987,.995,.999,1.]
    if high:stations=sorted(set(stations+[i/56 for i in range(1,36)]))
    # projected cross-section, depth, material, response to fine shallow notching
    section=[
        (.13,11.72,side,0),(.051,11.94,side,0),(.00,12.38,top,0),
        (.016,13.58,top,.06),(.085,14.82,top,.4),(.198,15.74,top,.87),
        (.298,16.17,top,1.),(.390,16.405,edge,.62),(.454,16.512,face,.15),
        (.64,16.56,face,0),(.806,16.49,face,0),(.882,16.37,side,0),
        (.956,16.05,dark,0),(1.,15.62,dark,0),(.997,13.54,dark,0),
        (.931,12.01,side,0),(.84,11.72,side,0)]
    if not high:section=[r for j,r in enumerate(section) if j not in (1,3,9,15)]
    for i,t in enumerate(stations):
        a=903.6+102.8*t;b=902.9+99.05*t
        ya=eased(a,TOP);yb=eased(b,UNDER)
        inset=max(0.,1-min(t/.019,(1-t)/.017))**2
        # Reference catches light on the crest only near its curved rear third.
        small=sum(exp(-((t-(.657+j*.042))/.0105)**2) for j in range(8))
        row=[]
        for h,depth,m,response in section:
            v=h+.088*inset*(1.-2*h)+.012*small*response
            u=a+(b-a)*v
            y=ya*(1-v)+yb*v
            d=depth-.14*t+.07*sin(pi*t)
            d+=(14.14-d)*inset*.22-.012*small*response
            row.append(point(u,y,d,s))
        ids=sh.row(row)
        if i:
            for j,(_,_,ma,_) in enumerate(section):
                sh.face([last[j-1],last[j],ids[j],ids[j-1]],ma)
        else:sh.face(ids,face)
        last=ids
    sh.face(last,side)
    sh.make('DEB / Low swept tab',group,'WPN_Safety')

def apply(sc,group,surface,high,assign):
    # Remove the older wing and all of its stacked highlight overlays together.
    for o in list(sc.objects):
        if o.type in ('MESH','CURVE') and assign(o)[0]=='WPN_Safety':
            bpy.data.objects.remove(o,do_unlink=True)
    flat=matte('Soft charcoal',(.057,.057,.058),.515,.20,.068)
    side=matte('Bead satin',(.032,.033,.034),.46,.356,.074)
    top=matte('Worn gunmetal',(.146,.149,.15),.36,.63,.082)
    edge=matte('Crest',(.16,.162,.165),.33,.67,.071)
    black=matte('Shadow seam',(.009,.0095,.010),.5,.19,.08)
    for sign in (1,-1):
        stack(surface,group,'Ceramic saddle',sign,SEAT,INNER,
              [(0,8.45,surface.pure),(0,9.55,surface.tin),(.10,9.78,surface.pure),
               (.77,10.59,surface.pure),(1,10.72,surface.pure)],9 if high else 4,'WPN_root')
        stack(surface,group,'Round heel pad',sign,PAD,FACE,
              [(0,10.49,black),(0,10.94,black),(.09,11.22,side),(.75,12.07,side),
               (.935,12.19,flat),(1,12.22,flat)],11 if high else 5)
        # Small black edge glimpsed between the white surround and the pad.
        for tag,u,v,ru,rv in [('Inner roll',960.6,266.9,5.42,6.95),('Upper roll',1000.,233.7,7.2,6.67)]:
            sh=surface.Sculpt()
            n=44 if high else 20
            for i,(d,scale,m) in enumerate([(10.1,1,black),(10.92,1,black),(11.16,.755,side)]):
                ids=sh.row([point(u+ru*scale*cos(2*pi*j/n),v+rv*scale*sin(2*pi*j/n),d,sign) for j in range(n)])
                if i:sh.join(last,ids,m)
                else:sh.face(ids,m)
                last=ids
            sh.face(last,side);sh.make('DEB / '+tag,group,'WPN_Safety')
        wing(surface,group,sign,high,top,flat,edge,side,black)
    bpy.context.view_layer.update()

def distant(source,key,n,palette):
    """Use only retained cross sections of the same LOD0 piece, with new cap triangulation."""
    import atlas,bmesh
    blade=key=='DEB / Low swept tab'
    white=key=='DEB / Ceramic saddle'
    if blade:
        stride=13
        # Pick the shoulders just outside each dimple at distance.
        rows=([0,2,4,6,8,10,11,12,13,14,15,18,21,24,27,30,33,36,39,40,42,44],
              [0,3,7,10,12,14,21,30,39,41,44],
              [0,7,11,14,24,39,44])[n-1]
        section=([0,1,3,4,5,6,7,9,10,11,12],[0,1,4,6,8,10,12],[0,2,5,8,10,12])[n-1]
    else:
        steps=4 if white else 5
        stride=11*steps
        rows=(([0,1,3,4],[0,1,4],[0,4]) if white else
              ([0,1,3,5],[0,1,5],[0,5]))[n-1]
        section=[i*steps+k for i in range(11) for k in ((0,1,3) if n==1 else (0,2) if n==2 else (0,))]
    ids=[j*stride+i for j in rows for i in section]
    w=len(section)
    mesh=bpy.data.meshes.new(key+' / LOD'+str(n))
    fs=[list(range(w)),list(range(len(ids)-w,len(ids)))]
    for j in range(len(rows)-1):
        for i in range(w):
            a=j*w+i;b=j*w+(i+1)%w
            fs.append([a,b,b+w,a+w])
    mesh.from_pydata([tuple(source.vertices[j].co) for j in ids],[],fs)
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(mesh);bm.free();mesh.update()
    mesh.set_sharp_from_angle(angle=.72)
    for f in mesh.polygons:f.use_smooth=True
    mesh.materials.append(source.materials[0])
    attr=mesh.color_attributes.new(name='Contact',type='FLOAT_COLOR',domain='POINT')
    old=source.color_attributes['Contact'].data
    for i,j in enumerate(ids):attr.data[i].color=old[j].color
    uv=mesh.uv_layers.new(name='UVMap')
    for f in mesh.polygons:
        normal=f.normal
        if white:mat='Polar ceramic   |   satin'
        elif blade:mat='DEB / Worn gunmetal' if normal.z>.57 else 'DEB / Soft charcoal' if abs(normal.x)>.7 else 'DEB / Bead satin'
        else:mat='DEB / Soft charcoal' if abs(normal.x)>.83 else 'DEB / Bead satin'
        for i in f.loop_indices:
            uv.data[i].uv=atlas.coord(mat,'',mesh.vertices[mesh.loops[i].vertex_index].co,normal,palette)
    return mesh
