"""Decorative external modelling for the 725 X art model, in the original unitless drawing frame."""
import math,bpy,bmesh,sys
from math import pi,sin,cos,sqrt,radians
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Modern_R1'))
import surfaces as sx
def prep():
    sx.palette()
    sx.tread=sx.material('Moulded suede',(.036,.043,.052),.025,.565,3)
    sx.grain=sx.material('Shoulder rubber',(.021,.026,.032),.025,.415,3)
    for t in [sx.tread,sx.grain]:
        for n in t.node_tree.nodes:
            if n.type=='TEX_NOISE':n.inputs['Scale'].default_value=2740
            if n.type=='BUMP':n.inputs['Strength'].default_value=.35
def tau(t):return min(1,max(0,t))
def soft(t):return tau(t)**2*(3-2*tau(t))
def shape(name,rows,fn,mat,layer='pad',n=112):
    vs=[];fs=[]
    for i,row in enumerate(rows):
        for j in range(n):
            vs.append(fn(row,2*pi*j/n))
            if i:
                a=i*n+j;b=i*n+(j+1)%n;fs.append((a-n,b-n,b,a))
    fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    return sx.mesh(name,vs,fs,mat,layer=layer)
def bolt(x,y,z,r,s,ang=0,brass=False):
    # Turned shoulder, thin beveled trim and a recessed, blind six-lobed drive.
    def surface(spec,theta):
        q,k,spline=spec
        q*=r*(1-spline*(.108-.107*cos(6*(theta+ang))))
        return (x+q*cos(theta),s*(y+r*k),z+q*sin(theta))
    def cut(name,rows,mat,n=72):
        return shape(name,[(row[0],row[1],row[2] if len(row)>2 else 0) for row in rows],surface,mat,'screws',n)
    cut('Counterbore',[(1,-.56),(1.028,-.12),(1.026,-.035),(1.003,.015),(.956,.062),(.893,.076),(.857,.04),(.85,-.05)],sx.onxy)
    cut('Turned trim',[(.933,.046),(.935,.063),(.907,.093),(.862,.091),(.836,.073),(.816,.027)],sx.champagne)
    cut('Dished seat',[(.815,.055),(.776,.078),(.737,.064),(.708,.029),(.665,-.052)],sx.black)
    head=cut('Broached drive',[(.714,-.067),(.719,.039),(.677,.105),(.611,.139),(.527,.152),(.46,.156),(.406,.158,.8),(.363,.139,1),(.337,.102,1),(.333,-.052,1),(.298,-.076,1)],sx.ti if not brass else sx.champagne)
    head.data.materials.append(sx.black)
    head.data.materials.append(sx.polish)
    for p in head.data.polygons:
        if p.index>=8*72:p.material_index=1
        elif p.index in range(72,2*72):p.material_index=2
    # Visible milled indicator notches on the larger ferrules.
    if r>4:
        for a in [ang,ang+pi]:
            xx=x+r*.883*cos(a);zz=z+r*.883*sin(a)
            sx.wire('Witness line',[(xx+r*t*cos(a),s*(y+.099*r),zz+r*t*sin(a)) for t in (-.043,.041)],.057,sx.black,'screws')

# A single curved field carries the metal, isolator, tool line, rubber rim and chevrons.
axis=-26.4
def arc(z):
    v=(z-axis)/56.2
    return 12.25*v*v+2.65*v-1.22*v**4
def contour(y,z):
    v=(z-axis)/56.2
    return arc(z)-1.02*(y/20.)**2
def rim(row,a):
    x,w,h=row
    u=sx.sp(cos(a),.864)
    v=sx.sp(sin(a),.864)
    z=axis+h*v
    y=w*u*(1+.14*v-.078*v*v)
    return (x+contour(y,z),y,z)
def layer(name,start,end,w,h,bevel,m):
    rows=[]
    for t in (0,.09,.25,.50,.75,.91,1):
        q=bevel*(1-sqrt(max(0,1-(1-t)**2)))
        rows.append((start+t*bevel,w-q,h-q))
    for t in (1,.91,.75,.5,.25,.09,0):
        q=bevel*(1-sqrt(max(0,1-(1-t)**2)))
        rows.append((end-t*bevel,w-q,h-q))
    # The concavity is real over the whole end face, including the recessed centre.
    def cap(x):
        return [(x,(w-bevel)*t/32,(h-bevel)*t/32) for t in range(1,32)]
    rows=cap(start)+rows+cap(end)[::-1]
    return shape(name,rows,rim,m)
def make_pad():
    sx.group('11   •   Sculpted heel')
    # Redistribute the ends of the retained frame and its lower fin along the new backing.
    for ob in list(bpy.context.scene.objects):
        if ob.type!='MESH' or not ob.name.startswith(('X • Swept lower','X • Lower ','X • Brace polish','X • Rising brace','X • Floating beam')):continue
        for p in ob.data.vertices:
            x,y,z=p.co*1000.
            t=soft((x-405.)/62.)
            if x>405:p.co.x+=t*(-9+arc(z)*.95)*.001
        ob.data.update()
    # Sculpted fillet extends over the frame ends without a visible rectangular spacer.
    def shoulder(row,a):
        x,w,h=row;v=sx.sp(sin(a),.79);u=sx.sp(cos(a),.79)
        z=axis+v*h;y=w*u*(1+.14*v-.08*v*v)
        return (x+contour(y,z)+4.35*v*v*(1-soft((x-445)/14)),y,z)
    shape('Crescent yoke',[(435,6.2,21),(436,7.7,25),(438,9.55,29),(440,11.8,34),(443,13.3,39),(446.5,14.3,45),(449,14.9,49),(451,15.4,51),(454,15.8,52),(456,16.15,52.3),(458,16,52.2),(459,15.45,51.75)]+[(459,15.45*u/20,51.75*u/20) for u in range(19,0,-1)],shoulder,sx.steel)
    layer('Satin load plate',457.4,462,16.75,53.85,.95,sx.ti)
    layer('Graphite isolator',461.65,463.35,17.0,54.18,.37,sx.onxy)
    layer('Gold heel filet',463.05,464.53,17.3,54.42,.35,sx.champagne)
    layer('Heel rim',464.28,468.25,17.65,55.12,.82,sx.steel)
    layer('Compression seam',468.08,469.34,17.38,54.68,.34,sx.black)
    layer('Swept overmould',469.,484.5,19.22,56.5,3.55,sx.grain)
    layer('Inner lip',484.22,485.1,14.28,50.15,.34,sx.black)
    layer('Textured insole',484.71,485.77,13.69,49.52,.44,sx.tread)
    # Rounded continuous transverse arcs. Ends roll off into the inner panel.
    for j in range(-10,11):
        z0=axis+4.25*j
        v=(z0-axis)/48.9
        width=12.15*(1-abs(v)**(2/.86))**.44*(1+.13*v-.09*v*v)
        def tread(u,a):
            y=u*width
            k=sqrt(max(.002,1-abs(u)**7))
            z=z0+1.28*u*u+1.44*k*sin(a)
            return (485.55+contour(y,z)+1.02*cos(a)*k,y,z)
        shape('Shoulder chevron',[-1,-.993,-.974,-.93]+[q/20 for q in range(-18,19)]+[.93,.974,.993,1],tread,sx.grain,n=18)
    # Carve actual short oval ventilation recesses into a continuous sidewall.
    rubber=next(o for o in sx.coll.objects if o.name.startswith('X • Swept overmould'))
    for side in [-1,1]:
        def wall(z):
            v=(z-axis)/56.5
            return side*19.22*(1-abs(v)**(2/.864))**(.864/2)*(1+.14*v-.078*v*v)
        for k in range(-5,6):
            z0=axis+7.57*k
            def eye(row,a):
                q,h=row
                p=sx.sp(cos(a),.65)*4.28*q
                z=z0+1.59*q*sx.sp(sin(a),.77)+.18*p
                y=wall(z)+h*side
                return (477.07+p+contour(y,z),y,z)
            shape('Recess lip',[(.98,-.45),(1.035,-.12),(1.017,.13),(.96,.283),(.83,.288),(.771,.169),(.731,.047)],eye,sx.tread,n=40)
            shape('Vent shadow',[(.803,-.27),(.793,.06),(.732,.081),(.49,.073),(.21,.079)],eye,sx.black,n=40)
        for left in (472.05,481.04):
            path=[]
            for j in range(-62,63):
                z=axis+.75*j;y=wall(z)
                path.append((left+contour(y,z),y,z))
            sx.wire('Mould parting',path,.135,sx.tread)
def fasteners():
    # Resolve seat depth on each real side, including the separate wrist, forearm and pad.
    sx.group('12   •   Recessed screws')
    for k in range(17):
        x=364+2.83*k
        z=8.13-(x-364)*.055
        for side in (-1,1):
            sx.wire('Vernier',[(x,side*13.198,z),(x,side*13.198,z-(4.28 if not k%4 else 2.44))],.166,sx.champagne if not k%4 else sx.ti,'screws')
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    faces=[]
    for o in bpy.context.scene.objects:
        if o.type!='MESH' or not o.name.startswith(('X • Grip heel','X • Beam ','X • Shadow line','X • Floating beam','X • Crescent yoke','X • Twill field')):continue
        faces.append(BVHTree.FromObject(o,graph))
    for side in (-1,1):
        for j,(x,z,r) in enumerate([(298.5,6,5.68),(345,4.7,4.85),(424,2,4.85),(450.8,-5,5.08),(454.3,-47,4.48),(-139,43,2.96),(22,43,2.96)]):
            hits=[surf.ray_cast(Vector((x*.001,side*.06,z*.001)),Vector((0,-side,0)))[0] for surf in faces]
            y=max([abs(p.y)*1000 for p in hits if p is not None]+[9.9])
            # Place the recess rim on the entire footprint rather than sinking
            # one edge into the convex ferrule or the swept heel.
            if j in (0,3,4,5,6):
                for k in range(32):
                    a=k*pi/16
                    p=Vector((x+r*cos(a),side*60,z+r*sin(a)))*.001
                    for surface in faces:
                        hit=surface.ray_cast(p,Vector((0,-side,0)))[0]
                        if hit is not None:y=max(y,abs(hit.y)*1000)
            bolt(x,y+.022,z,r,side,j*.342+.22)
    return sx.coll
