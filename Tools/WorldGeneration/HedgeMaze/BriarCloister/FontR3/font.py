"""T2 octagonal font: local centimetres, fixed 118 cm wet wall at Z84.
Solid and trim keep the two existing instance origins. No water asset is exported."""
import bpy,bmesh,random,math,sys
from pathlib import Path
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from math import pi,cos,sin,tau,sqrt,exp
root=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
Z=V((0,0,1));X=V((1,0,0));C=cos(pi/8)
def radial(a):return V((cos(a),sin(a),0))
def octant(k,r,z,t):
    return radial((k-.5)*pi/4).lerp(radial((k+.5)*pi/4),t)*r+Z*z
def reset():
    global verts,polys,meta
    verts=[];polys=[];meta=[]
def loop(items):
    start=len(verts);verts.extend(items);return list(range(start,len(verts)))
def face(indices,code,wear=.55):
    polys.append(indices);meta.append((code,wear))
def join(old,new,code,wear=.55,wrap=True):
    for i in range(0 if wrap else 1,len(old)):
        face((old[i-1],old[i],new[i],new[i-1]),code,wear)
def lathe(profile,code,center=None,steps=8,flute=0,solid=True):
    o=V((0,0,0)) if center is None else center
    rings=[]
    for r,z,wear in profile:
        line=[]
        for j in range(steps):
            a=(j+.5)*tau/steps
            line.append(o+radial(a)*(r+flute*cos(8*a))+Z*z)
        row=loop(line)
        if rings:join(rings[-1],row,code,wear)
        rings.append(row)
    if solid:
        face(rings[0][::-1],code);face(rings[-1],code)
    else:join(rings[-1],rings[0],code)
def relief(pos,normal,right,up,path,profiles,code,fill=True):
    # Concentric contours travel inwards. Bevels and cut grooves are true geometry.
    last=None
    for scale,offset,wear in profiles:
        row=loop([pos+right*(x*scale)+up*(z*scale)+normal*offset for x,z in path])
        if last:join(last,row,code,wear)
        last=row
    if fill:face(last,code,profiles[-1][-1])
def circle(r,n=16):
    return [(r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n)]
def lobe(r,n=4,f=.22,steps=56):
    return [(r*(1+f*cos(n*t))*cos(t),r*(1+f*cos(n*t))*sin(t)) for t in [tau*j/steps for j in range(steps)]]
def blade(start,direction,up,length,width,rise,code,base=-.15,bow=0.):
    side=direction.cross(up).normalized()
    last=None
    for j in range(11):
        t=j*.1
        w=width*(.024+sin(pi*t)**.79)
        mid=start+direction*length*t+side*bow*sin(pi*t)
        p=loop([mid+side*(x*w)+up*(base+rise*(.26+.74*sin(t*pi)**.6)*(1-abs(x)*.85)) for x in [-1.,-.43,0.,.43,1.]])
        if last:join(p,last,code,.40+.55*sin(t*pi),False)
        last=p
def band(r,z,w,h,code):
    lathe([(r-w,z-h,.12),(r-.34,z-h,.36),(r,z-h*.45,.76),(r,z+h*.53,.64),(r-.36,z+h,.98),(r-w,z+h,.42)],code,solid=False)
def export(kind,collide=False):
    name='SM_BC3_'+kind
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],polys);me.update()
    # Calibrated UV charts and wear by profile. AO is baked at vertices using the actual relief.
    bvh=BVHTree.FromPolygons(verts,polys)
    rng=random.Random(650)
    hammers=[V((cos(i*2.39996)*sqrt(1-z*z),sin(i*2.39996)*sqrt(1-z*z),z)) for i,z in enumerate([(i+.5)/32 for i in range(32)])]
    shade=[]
    for i,p in enumerate(verts):
        n=me.vertices[i].normal
        if n.length<.01:n=Z
        a=n.orthogonal().normalized();b=n.cross(a)
        occ=0
        for ray in hammers[::2]:
            d=a*ray.x+b*ray.y+n*ray.z
            hit=bvh.ray_cast(p+n*.042,d,11.)[3]
            if hit is not None:occ+=1-hit/11.
        shade.append(max(.24,1.-.82*occ/16))
    uv=me.uv_layers.new(name='Stone')
    tag=me.uv_layers.new(name='Profile')
    local=me.uv_layers.new(name='Local')
    # Acquire layer handles after all custom data layers have been allocated.
    uv,tag,local=me.uv_layers[:3]
    for poly,(code,wear) in zip(me.polygons,meta):
        n=poly.normal
        index=max(range(3),key=lambda k:abs(n[k]))
        for l in poly.loop_indices:
            v=me.loops[l].vertex_index
            p=verts[v]
            if index==2:q=(p.x,p.y)
            elif index==0:q=(p.y,p.z)
            else:q=(-p.x,p.z)
            # Anchor coarse scan at 82cm across all connected blocks. Wear is independent from stone scale.
            uv.data[l].uv=(q[0]/82.,1.-q[1]/82.)
            tag.data[l].uv=(code,1.-wear)
            local.data[l].uv=(p.z*.01,1.-shade[v])
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    me.materials.append(bpy.data.materials.new('M_BC3_'+kind))
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    if collide:
        hull=bpy.data.meshes.new('UCX_'+name+'_00')
        bm=bmesh.new()
        for j in range(8):
            for z in (-6.,90.):bm.verts.new(radial((j+.5)*pi/4)*139.+Z*z)
        bmesh.ops.convex_hull(bm,input=list(bm.verts))
        bm.to_mesh(hull);bm.free()
        helper=bpy.data.objects.new(hull.name,hull);scene.collection.objects.link(helper);helper.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(root/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    if collide:helper.hide_set(True);helper.hide_render=True
    print(name,len(me.polygons),'triangles')
reset()
# Main shell. The water and impact footprint are unchanged. Cope stones key into the shell at 85 cm.
lathe([(139.8,-7,.12),(139.8,1.8,.21),(139.1,3.1,.74),(137.7,4.3,.87),
 (136.3,4.5,.7),(136.3,6.2,.36),(134.2,7.7,.83),(132.6,8.6,.71),
 (132.2,10.1,.51),(132.2,13.4,.41),(131.9,14.3,.88),(129.9,15.4,.60),
 (128.7,16.5,.20),(128.7,18.1,.36),(128.,19.2,.72),(127.2,19.9,.36),
 (127.2,65.9,.31),(128.,66.7,.56),(129.8,67.5,.94),(130.1,68.55,.74),
 (129.6,69.2,.23),(130.45,70.3,.61),(132.,71.3,.92),(132.7,73.,.55),
 (132.7,76.9,.29),(134.,77.4,.42),(134.9,79.,.86),(135.5,80.6,.38),
 (138.1,81.9,.5),(138.25,85.86,.21),(118.,85.86,.2),(118.,78.,.43),(116.,76.,.21)],0)
# Moulded ashlar crown. Distinct chipped nosings and shared seam planes.
rng=random.Random(1203)
for k in range(8):
    split=rng.uniform(.46,.54)
    for half,(s,e) in enumerate(((0,split),(split,1.))):
        body=[]
        top=89.98-rng.uniform(.0,.16)
        scars=[(rng.uniform(.11,.91),rng.uniform(.014,.05),rng.uniform(.26,1.1)) for q in range(rng.randint(2,5))]
        levels=[(137,81.6,.23),(139.1,83.55,.53),(139.83,84.11,.83),(139.83,87.63,.72),(139.39,88.49,.93),
                (138.72,89.06,.94),(137.37,top,.87),(135.5,top,.75),(133.,top,.72),(128.,top,.63),(123.,top,.69),
                (120.55,top,.83),(119.18,89.12,.96),(118.04,87.83,.52),(118.04,85.5,.25)]
        prev=None
        for i in range(33):
            t=i/32;end=abs(2*t-1)**24
            notch=sum(w*exp(-((t-at)/size)**2) for at,size,w in scars)
            row=[]
            for j,(r,z,wear) in enumerate(levels):
                chip=notch*exp(-((j-4.55)/1.78)**2)
                frac=s+.00165+t*(e-s-.0033)
                frac+=(t-.5)*(-.009 if j in (5,6,11,12) else -.002)*end
                rr=r-chip*.74
                zz=z-chip*.69-end*(.36 if j>=5 and j<=12 else .08)
                row.append(octant(k,rr,zz,frac))
            ids=loop(row)
            if prev:
                for j in range(len(ids)-1):
                    face((prev[j],ids[j],ids[j+1],prev[j+1]),1,levels[j+1][2])
            if i==0:face(ids[::-1],7,.35)
            if i==32:face(ids,7,.35)
            prev=ids
# Paired blind lancets with carved tracery, inset floriated bosses and fluted corner piers.
arch=[(18.6,-22),(19.7,-20.7),(19.7,-4)]
arch+=[(19.7*(1-(i/18)**1.94),-4+27*(i/18)-3*(i/18)**2) for i in range(1,19)]
arch+= [(-x,z) for x,z in arch[-2::-1]]
for k in range(8):
    n=radial(k*pi/4);a=Z.cross(n)
    for delta in (-22.6,22.6):
        pos=n*(127.2*C-.26)+a*delta+Z*42.7
        relief(pos,n,a,Z,arch,[(1.056,-.38,.26),(1.03,1.08,.56),(.983,2.22,.99),(.925,2.22,.88),(.894,1.06,.28),(.838,1.1,.39),(.787,1.73,.81),(.75,.75,.37)],2,False)
        relief(pos,n,a,Z,arch,[(.767,.56,.33),(.69,.47,.27)],7)
        med=pos-Z*3.1
        relief(med,n,a,Z,lobe(8.95),[(1.12,.42,.26),(1.04,1.73,.66),(.96,2.17,.96),(.871,2.12,.69),(.78,.81,.37)],2,False)
        for j in range(4):
            direction=a*cos(j*pi/2)+Z*sin(j*pi/2)
            blade(med+n*.45,direction,n,8.0,2.6,1.74,2,.12)
        relief(med,n,a,Z,circle(2.1),[(1.,.61,.3),(.92,2.,.66),(.5,2.47,.95)],2)
        for sign in (-1,1):
            tip=pos+a*(sign*12.9)-Z*18
            blade(tip,(-a*sign*.43+Z).normalized(),n,8.1,1.38,1.03,2,.49,.45)
    # Corner angle shafts and narrow central mullion.
    for center,r in [(radial(k*pi/4+pi/8)*126.8,4.9),(n*117.6,1.75)]:
        lathe([(r*1.27,15,.3),(r*1.27,19,.48),(r*1.09,20.5,.92),(r*1.09,22,.64),(r*.86,22.6,.28),
               (r*.83,23.7,.66),(r*.83,60.2,.54),(r*.91,61.3,.93),(r*.94,62.6,.53),(r,63.,.29),
               (r*1.29,65.,.85),(r*1.29,67.7,.42),(r*1.13,69.5,.78)],2,center,16)
# Underwater opus sectile: two staggered rings, a small drain and radial foliate inlays.
def floor_arc(r0,r1,z,code,count,phase):
    for j in range(count):
        lo=phase+j*tau/count+.0028;hi=phase+(j+1)*tau/count-.0028
        arc=[lo+(hi-lo)*i/7 for i in range(8)]
        prev=None
        for r,h,wear in [(r0,75.78,.15),(r0+.34,z,.81),(r1-.34,z,.67),(r1,75.78,.21)]:
            ring=loop([radial(t)*r+Z*h for t in arc])
            if prev:join(ring,prev,code,wear,False)
            prev=ring
floor_arc(91,102,76.34,3,32,0)
floor_arc(88.6,90.6,76.41,4,16,pi/8)
floor_arc(16,18.8,76.38,4,16,0)
for k in range(8):
    n=radial(k*pi/4)
    p=n*19+Z*76.
    blade(p,n,Z,67,14,1.12,3,-.16)
    blade(p+n*3,n,Z,59,9.7,1.08,4,.14)
    blade(p+n*1.8,n,Z,59,1.25,1.51,3,.07)
    m=radial((k+.5)*pi/4)
    blade(m*38+Z*76.,m,Z,48,6,.82,3,-.14)
export('Font',True)
reset()
# Bronze race and narrow chased edges, on a separate distance-culled component.
band(133.43,75.,1.74,1.87,0)
band(132.91,11.96,1.44,1.25,0)
band(134.12,76.32,1.12,.39,1)
band(134.12,73.72,1.12,.39,1)
for k in range(8):
    n=radial(k*pi/4);a=Z.cross(n)
    for j in range(-3,4):
        pos=n*(133.43*C)+a*(j*14.1)+Z*75.
        relief(pos,n,a,Z,circle(1.07),[(1.,-.20,.21),(1.,.32,.45),(.81,.79,.97),(.45,1.,.86)],1)
    # Double bronze inlay with leaf pairs following each stone. Keep the rim seams legible.
    for r in (124.,133.62):
        for sign in (-1,1):
            prev=None
            for u in (.068,.075,.926,.933):
                pos=n*r*C+a*sign*(4.+u*42.)
                row=loop([pos+n*off+Z*z for off,z in [(-.56,89.26),(-.51,90.09),(-.39,90.24),(.39,90.24),(.51,90.09),(.56,89.26)]])
                if prev:join(prev,row,1,.66,False) if sign>0 else join(row,prev,1,.66,False)
                prev=row
    p=n*(128.84*C)+Z*89.88
    relief(p,Z,n,a,lobe(2.56,4,.19,32),[(1.,-.48,.21),(.99,.28,.63),(.75,.54,.98)],1)
    for sign in (-1,1):
        for j in range(4):
            anchor=p+a*(sign*(5.+9.*j))-n*.36
            for side in (-1,1):
                direction=(a*sign+n*(side*.29)).normalized()
                blade(anchor,direction,Z,8.3,.8,.55,0,-.05,sign*side*.58)
    # Fixed bosses and leaf fans on the pilaster caps.
    diag=radial(k*pi/4+pi/8)
    lathe([(5.25,18.2,.34),(6.55,18.8,.79),(6.55,19.58,.78),(5.2,20.25,.65)],0,diag*126.8,16)
    lathe([(4.1,61.,.27),(5.25,61.24,.81),(5.27,62.4,.91),(4.25,62.8,.56)],0,diag*126.8,16)
    for sign in (-1,1):
        pos=n*(127.2*C+.17)+a*sign*22.6+Z*39.6
        relief(pos,n,a,Z,lobe(1.54,5,.13,20),[(1.,1.29,.27),(.95,2.45,.83),(.36,2.72,.94)],1)
lathe([(15.4,75.8,.24),(15.4,76.28,.71),(14.8,76.62,.94),(13.6,76.62,.83),(13.1,76.35,.47),(13.1,75.8,.26)],0,steps=48,solid=False)
for k in range(8):
    a=radial(k*pi/4)
    blade(a*1.18+Z*76.04,a,Z,11.52,1.31,.84,0,-.09)
lathe([(2.,75.8,.27),(2.,76.71,.77),(1.2,77.03,.99)],1,steps=16)
export('Band')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'BriarFontR3.blend'))
