"""Energy R4 • non-destructive continuation of the saved R3 construction file."""
import bpy,bmesh,sys,math,json,numpy as np
from math import cos,sin,pi,tau
from mathutils import Vector, Matrix
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import work,dest,new,camera,cams,open_file
sc=open_file(dest.parent/'EnergyFinish_R3'/'EA_R3_Construction.blend')
def col(name):
    a=bpy.data.collections.new(name)
    sc.collection.children.link(a)
    return a

sets={k:[bpy.data.collections[x] for x in v] for k,v in json.loads(sc['mapset']).items()}
R=sets['Receiver'][0];G=sets['Guard'][0];F=sets['Emitter'][0]
mats=dict(zip(json.loads(sc['matkey']),[bpy.data.materials.get(n) for n in json.loads(sc['palette'])]))
old_parts=set(sc.objects)
c=R
def edge(o,r,n=3):
    if r<=0:return o
    b=o.modifiers.new('Precision radius','BEVEL')
    b.width=r*.001;b.segments=n;b.limit_method='ANGLE';b.angle_limit=.40;b.harden_normals=True
    b.use_clamp_overlap=True;b.miter_outer='MITER_ARC'
    w=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');w.keep_sharp=True;w.weight=66
    return o
def part(label,V,T,m,b=0,n=3):
    # shape coordinates in the source asset basis, positive U facing the energy vanes
    me=bpy.data.meshes.new(label);me.from_pydata([(-d*.001,-u*.001,v*.001) for u,v,d in V],[],T);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0)<.399
    bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.new(label,me);c.objects.link(ob)
    me.materials.append(mats[m])
    return edge(ob,b,n)
def poly(u,z,w,h,r):
    l=u-w/2;k=u+w/2;a=z-h/2;t=z+h/2
    return [(l+r,a),(k-r,a),(k,a+r),(k,t-r),(k-r,t),(l+r,t),(l,t-r),(l,a+r)] if r else [(l,a),(k,a),(k,t),(l,t)]
def circle(u,v,r,N=40,rz=None):
    return [(u+r*cos(i*tau/N),v+(rz or r)*sin(i*tau/N)) for i in range(N)]
def roundrect(u,z,w,h,r,n=5):
    return [(u+(w/2-r)*a+r*cos((j+i/n)*pi/2),z+(h/2-r)*b+r*sin((j+i/n)*pi/2)) for j,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]
def move(P,x,z):return [(a+x,b+z) for a,b in P]
def scale(P,x,z,s,t=None):return [(x+(a-x)*s,z+(b-z)*(t if t else s)) for a,b in P]
def sweep(name,rows,m,b=0,ax=0,loop=False,n=3):
    count=len(rows[0][1]);v=[];f=[]
    for i,(val,P) in enumerate(rows):
        v.extend(((u,z,val) if ax==0 else (val,z,u) if ax==1 else (u,val,z)) for u,z in P)
        if loop or i:
            a=count*i
            f.extend([((a+j-count)%(count*len(rows)),(a+(j+1)%count-count)%(count*len(rows)),a+(j+1)%count,a+j) for j in range(count)])
    if not loop:f.extend([list(range(count-1,-1,-1)),list(range(len(v)-count,len(v)))])
    return part(name,v,f,m,b,n)
def skin(name,P,a,b,m,r=.12,s=1,ax=0,n=3):
    return sweep(name,[(s*a,P),(s*b,P)],m,r,ax,False,n)
def shell(name,start,end,P,m,r=.35,n=3):return skin(name,P,start,end,m,r,1,1,n)
def panel(P,a,b,m,r=.15,s=1,name='Satin panel'):return skin(name,P,a,b,m,r,s)
def frame(name,P,Q,a,b,m,r=.07,s=1,ax=0):
    return sweep(name,[(s*a,P),(s*b,P),(s*b,Q),(s*a,Q)],m,r,ax,True)
def slot(o,P,a,b):
    cutter=skin('Window tool',P,a,b,'Bk',0)
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('Vent • cut','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
def ring(u,v,outer,inner,a,b,m,s,r=.068,name='Turned bezel',N=56):
    return frame(name,circle(u,v,outer,N),circle(u,v,inner,N),a,b,m,r,s)
def disc(u,v,r,a,b,m,s,t=.08,N=48,label='Cap'):
    return panel(circle(u,v,r,N),a,b,m,t,s,label)
def screw(u,v,d,r,s,idx=0,warm=False):
    disc(u,v,r*1.06,d-.36*r,d+.014*r,'Bk',s,.046,32,'Seat • shadow')
    ring(u,v,r,.84*r,d-.14*r,d+.07*r,'Cu' if warm else 'Ni',s,.025,'Crown • micro chamfer',32)
    rows=[]
    for k,h,A in [(.779,-.18,0),(.779,-.032,0),(.68,.048,0),(.435,.048,.053),(.37,-.019,.05),(.37,-.145,.05)]:
        P=[(u+r*(k+A*cos(6*t+idx))*cos(t),v+r*(k+A*cos(6*t+idx))*sin(t)) for t in np.linspace(0,tau,36,endpoint=False)]
        rows.append((s*(d+h*r),P))
    head=sweep('Recessed driver',rows,'St',.012,n=2)
    head.data.materials.append(mats['Bk'])
    for f in head.data.polygons:
        if f.index>=144:f.material_index=1
def tube(name,U,m,r=.1,zc=72,dc=0,k=1,N=72,loop=False):
    return sweep(name,[(u,circle(dc,zc,rad,N,rad*k)) for u,rad in U],m,r,1,loop)
def line(u,v,l,h,d,m,s,incline=0,name='Index'):
    P=[(a+b*incline+u,b+v) for a,b in poly(0,0,l,h,0)]
    panel(P,d-(.58 if v==93.87 else .075),d+.036,m,min(.034,h/4),s,name)

O=col('08   |   R4 • powered inserts and optical covers')
A=col('09   |   R3 • displaced trim and light carriers')
A.hide_viewport=A.hide_render=True
def archive(o):
    for group in list(o.users_collection):group.objects.unlink(o)
    A.objects.link(o)
def getobs(prefix):
    return [o for o in R.objects if o.name.startswith(prefix)]
def restore_edge(o,r):
    o.modifiers.clear()
    return edge(o,r,3)
for ob in list(R.objects):
    d,u,z=ob.location*1000
    if ob.name.startswith(('Rear fins','Status • inset','Blacked recess','Shadow inlay','Dial graduation')):
        archive(ob)
    elif ob.name.startswith('Index') and (abs(z-93.87)<.01 or abs(z-72.62)<.01 or abs(z-78.3)<.01 or abs(z-81.)<.01 or (abs(z-77.44)<.55 and 54<-u<64)):
        archive(ob)
for ob in old_parts:
    if ob.name.startswith(('Recessed driver','Captive driver')) and not any(o==ob for o in sets['Guard'][1].all_objects):
        # Deepen the socket floor without moving the machined outer diameter.
        side=1 if ob.location.x>0 else -1
        me=ob.data
        X=np.array([v.co.x*side for v in me.vertices])
        h=max(X)-min(X)
        for v in me.vertices:
            if v.co.x*side < min(X)+h*.19:
                v.co.x-=h*.34*side
    elif ob.name.startswith('Crown • micro chamfer'):
        ob.data.materials[0]=mats['St']
# Cut the knurl as a connected diamond field. The frusta are clipped to the inside of the octagonal surround.
def diamond(s):
    u0,z0=17.25,70.54
    border=poly(u0,z0,55.15,12.77,3.32)
    V=[];T=[];lookup={}
    def clip_polygon(P):
        for i,(x,y) in enumerate(border):
            X,Y=border[(i+1)%len(border)]
            def f(a):return (a[1]-y)*(X-x)-(a[0]-x)*(Y-y)
            Q=[]
            for j,a in enumerate(P):
                b=P[(j+1)%len(P)]
                fa=f(a);fb=f(b)
                if fa>=0:Q.append(a)
                if (fa<0)!=(fb<0):Q.append(tuple(p+(q-p)*fa/(fa-fb) for p,q in zip(a,b)))
            P=Q
            if not P:break
        ids=[]
        for u,z,d in P:
            k=(round(u,5),round(z,5),round(d,5))
            if k not in lookup:
                lookup[k]=len(V)
                V.append((u,z,d*s))
            if lookup[k] not in ids:ids.append(lookup[k])
        if len(ids)>=3:T.append(ids)
    rx,rz=.784,1.077
    rng=np.random.default_rng(1414)
    for j in range(-7,8):
        for i in range(-19,20):
            u=u0+(i*2+(j%2))*rx;z=z0+j*rz
            rnd=float(rng.uniform(-.008,.008))
            def rhombus(k,d):
                return [(u+rx*k,z,d),(u,z+rz*k,d),(u-rx*k,z,d),(u,z-rz*k,d)]
            last=rhombus(1.,15.765)
            for f,h in ((.913,15.774),(.409,15.932+rnd),(.315,15.944+rnd)):
                inside=rhombus(f,h)
                for k in range(4):
                    clip_polygon([last[k-1],last[k],inside[k],inside[k-1]])
                last=inside
            clip_polygon(last)
    # An open relief is seated in the solid machined pocket. Keep its planar UV continuous.
    me=bpy.data.meshes.new('Coined lozenge field')
    me.from_pydata([(-d*.001,-u*.001,z*.001) for u,z,d in V],[],T)
    me.update()
    if s<0:me.flip_normals()
    ob=bpy.data.objects.new('Microknurl • '+('RH' if s>0 else 'LH'),me);R.objects.link(ob)
    me.materials.append(mats['An'])
    ob['relief_side']=s
    return ob
for s in (1,-1):
    panel(poly(17.25,70.54,60.22,16.92,4.64),14.74,15.61,'Fe',.23,s,'Panel • captive heel')
    frame('Knurl • cut border',poly(17.25,70.54,60.19,16.87,4.64),poly(17.25,70.54,58.78,15.51,4.27),15.35,15.83,'St',.108,s)
    frame('Knurl • brushed chamfer',poly(17.25,70.54,58.33,15.13,4.03),poly(17.25,70.54,55.84,13.38,3.42),15.48,16.017,'An',.175,s)
    panel(poly(17.25,70.54,56.19,13.86,3.51),15.38,15.761,'Fe',.11,s,'Knurl • valley')
    diamond(s)
    # Hairline witness along the top of the recess.
    line(12.,80.94,31.16,.37,15.223,'Ti',s,.31,'Escutcheon • channel')
    line(3.19,80.94,12.62,.175,15.263,'Cu',s,.31,'Escutcheon • trace')
    # Fine machined louvers echoed on the core slide, no bright panel blocks.
    for j in range(11):
        line(81.12+j*1.72,72.34,.65,6.04,16.91,'Fe',s,-.37,'Slide • vents')
    line(91.57,77.7,18.7,.32,16.91,'Cu',s,-.37,'Slide • trace')
    for j in range(3):
        line(57.76+j*1.51,77.56+j*.21,.43,4.12,22.885,'Ti',s,.29,'Shoulder • scribe')
# Two real, narrow copper inlays, inset under the surface of the flat upper return.
upper=getobs('Upper • extruded')[0]
bpy.context.view_layer.objects.active=upper
for mod in list(upper.modifiers):bpy.ops.object.modifier_apply(modifier=mod.name)
for s in (1,-1):
    for i,u in enumerate((82.58,85.26)):
        def tick(w,h,r):return [(u+a+.51*b,95.78+b) for a,b in poly(0,0,w,h,r)]
        slot(upper,tick(1.01,2.89,.18),s*9.24,s*10.76)
        panel(tick(.99,2.87,.16),9.21,9.721,'Fe',.054,s,'Witness • dark pocket')
        panel(tick(.63,2.42,.1),9.57,9.925,'Cu',.055,s,'Witness • copper fill')
# The outer shoulders on this piece were rounded in R3. Limit the edge width only around the new marks.
edge(upper,.107,3)
print('R4 insets in place',flush=True)
# Preserve the original light carriers for rigging. Only the axial shaft remains exposed in the review scene.
plasma=bpy.data.objects['M4Energy_PlasmaCore_root']
shaft=plasma.copy();shaft.data=plasma.data.copy();shaft.name='EA  /  original axial field'
O.objects.link(shaft)
bm=bmesh.new();bm.from_mesh(shaft.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.y>-.3],context='VERTS');bm.to_mesh(shaft.data);bm.free()
archive(plasma);archive(bpy.data.objects['M4Energy_Accents_root'])
# Shaders for optics. Transparent front film and a reflective dielectric lobe,
# with the illuminated diffuser geometrically behind the cover.
def blank(name):
    m=bpy.data.materials.new('EA  /  '+name);m.use_nodes=True
    t=m.node_tree;t.nodes.clear()
    def node(typ,x,y):
        a=t.nodes.new('ShaderNode'+typ);a.location=(x,y);return a
    return m,node,t.links.new,node('OutputMaterial',900,100)
def coating(name,alpha,color):
    m,N,ln,out=blank(name)
    lens=N('BsdfPrincipled',-82,-130);lens.inputs['Base Color'].default_value=(.006,.012,.016,1)
    lens.inputs['Metallic'].default_value=.165
    lens.inputs['IOR'].default_value=1.53
    lens.inputs['Roughness'].default_value=.164
    lens.inputs['Coat Weight'].default_value=.86
    lens.inputs['Coat Roughness'].default_value=.098
    trans=N('BsdfTransparent',-46,380);trans.inputs['Color'].default_value=(*color,1)
    fres=N('Fresnel',-666,679);fres.inputs['IOR'].default_value=1.51
    rim=N('MapRange',-364,659);ln(fres.outputs[0],rim.inputs[0])
    rim.inputs[1].default_value=.045;rim.inputs[2].default_value=.74;rim.inputs[3].default_value=alpha;rim.inputs[4].default_value=.95
    mix=N('MixShader',502,179);ln(rim.outputs[0],mix.inputs[0]);ln(trans.outputs[0],mix.inputs[1]);ln(lens.outputs[0],mix.inputs[2]);ln(mix.outputs[0],out.inputs[0])
    return m
def illuminant(name,stops,power,frequency,amount):
    m,N,ln,out=blank(name)
    uv=N('TexCoord',-1350,0);sep=N('SeparateXYZ',-1100,0);ln(uv.outputs['UV'],sep.inputs[0])
    profile=N('ValToRGB',-528,327);ramp=profile.color_ramp
    ln(sep.outputs[0],profile.inputs[0]);ramp.interpolation='EASE'
    for i,(pos,color) in enumerate(stops):
        e=ramp.elements[i] if i<2 else ramp.elements.new(pos);e.position=pos;e.color=(*color,1)
    def calc(op,x,y,H):
        a=N('Math',H,-104);a.operation=op;ln(x,a.inputs[0]);a.inputs[1].default_value=y;return a.outputs[0]
    sine=calc('SINE',calc('MULTIPLY',sep.outputs[1],frequency*tau,-882),0,-677)
    v=calc('ADD',calc('MULTIPLY',sine,amount,-491),1.-amount,-298)
    g=calc('MULTIPLY',v,power,-88)
    emit=N('Emission',330,120);ln(g,emit.inputs[1]);ln(profile.outputs[0],emit.inputs[0]);ln(emit.outputs[0],out.inputs[0])
    return m
cover=coating('Smoked sapphire  /  index',.207,(.72,.90,.936))
glass=coating('Coated field window',.265,(.72,.90,.982))
led=illuminant('Status  /  diffuser',[(0,(.42,.929,1.)),(.325,(.117,.776,.989)),(.646,(.042,.415,.685)),(.89,(.012,.122,.176)),(1,(.006,.03,.041))],1.47,25,.184)
light=illuminant('Phase ring  /  hairline',[(0,(.317,.958,1.)),(.39,(.067,.657,.91)),(.85,(.026,.187,.248)),(1,(.009,.052,.063))],1.68,156,.13)
bulb=illuminant('Reactor  /  light guide',[(0,(.78,1.,1.)),(.183,(.343,.966,1.)),(.395,(.022,.486,.716)),(.645,(.006,.137,.265)),(.855,(.011,.051,.091)),(.95,(.023,.261,.351)),(1,(.003,.015,.022))],2.72,55,.064)
def surface(name,coords,faces,material,uv=None):
    me=bpy.data.meshes.new(name);me.from_pydata([(-d*.001,-u*.001,z*.001) for u,z,d in coords],[],faces)
    me.materials.append(material);me.update()
    for f in me.polygons:f.use_smooth=True
    if uv:
        attr=me.uv_layers.new(name='UV0')
        for loop in me.loops:attr.data[loop.index].uv=uv[loop.vertex_index]
    ob=bpy.data.objects.new(name,me);O.objects.link(ob)
    return ob
def dome(s,nm,u,v,spec,mat,mode=None,N=128):
    # spec is ordered by increasing radius, from the optical axis to the edge.
    V=[];faces=[];uv=[]
    for j,(r,d) in enumerate(spec):
        for i in range(N+1):
            angle=tau*i/N
            V.append((u+r*cos(angle),v+r*sin(angle),s*d))
            uv.append((r/spec[-1][0],r/spec[-1][0]) if mode=='radial' else (abs(r-22.538)/.91,i/N))
            if i and j:
                k=len(V)-1
                f=[k-2-N,k-1,k,k-1-N]
                faces.append(f if s==1 else f[::-1])
    if spec[0][0]<1:faces.append(list(range(N))[::s])
    return surface(nm,V,faces,mat,uv)
def status(s,x,z,L):
    ca=.743145;sa=.669131
    def point(a,b):return (x+a*ca+b*sa,z-a*sa+b*ca)
    def form(w,h,r):return [point(a,b) for a,b in roundrect(0,0,w,h,r,6)]
    # Black thermal break, fine bevel, cut-in shelf, then the optical stack.
    panel(form(L+2.82,4.05,1.19),17.61,18.02,'Fe',.081,s,'Index • insulator')
    sweep('Index • tapered bezel',[(s*d,form(L+w,h,r)) for d,w,h,r in [(17.86,2.48,3.76,1.12),(18.18,2.48,3.76,1.12),(18.46,2.06,3.37,1.07),(18.46,1.2,2.56,.765),(18.15,.76,2.15,.648),(17.89,.76,2.15,.648)]],'St',.054,loop=True)
    panel(form(L+1.12,2.48,.758),17.89,18.097,'Bk',.048,s,'Index • recessed well')
    for k in (-1,1):
        panel([point(a,b) for a,b in poly(k*(L*.5+.137),0,.262,1.13,.067)],18.05,18.125,'Cu',.019,s,'Index • terminal')
    for lens in [False,True]:
        V=[];uv=[];T=[]
        half=1.103 if lens else .753
        width=L+.75 if lens else L-.43
        for i in range(41):
            a=(i/40.-.5)*width
            for j in range(25):
                b=j/12.-1.
                dep=(18.152+.454*(1-b*b)**.74*(1.-(2*a/width)**10)**.58) if lens else 18.122
                eff=(b*b+(.987*(abs(a)/(width*.5))**13)**2)**.5
                V.append((*point(a,b*half),s*dep));uv.append((min(1.,eff),i/40.))
                if i and j:
                    k=len(V)-1;face=[k-26,k-1,k,k-25]
                    T.append(face if s==1 else face[::-1])
        surface('Index • curved smoke' if lens else 'Index • striated lightpipe',V,T,cover if lens else led,uv)
for s in (1,-1):
    status(s,152.,21.46,13.76)
    status(s,142.29,13.86,10.06)
    u,z=132.4,72.67
    # Replace the flat white glare with a stepped aperture and light guide.
    ring(u,z,26.63,19.21,17.125,18.431,'Fe',s,.11,'Bezel • shadow',112)
    ring(u,z,24.28,23.48,18.3,19.7,'St',s,.093,'Bezel • rail',112)
    ring(u,z,21.612,20.77,18.3,19.73,'Ti',s,.096,'Bezel • carrier',112)
    ring(u,z,25.17,24.951,18.24,18.569,'Cu',s,.042,'Bezel • turned line',112)
    for j in range(72):
        t=j*tau/72
        Q=[(u+(18.19+b)*cos(t)-a*sin(t),z+(18.19+b)*sin(t)+a*cos(t)) for a,b in poly(0,0,.328 if j%6==0 else .173,1.42 if j%6==0 else (.98 if j%3==0 else .677),0)]
        panel(Q,19.27,19.445,'Cu' if j%6==0 else 'St',.019,s,'Azimuth • laser etch')
    dome(s,'Dial • segmented guide',u,z,[(21.582,18.72),(22.,18.77),(22.538,18.805),(23.11,18.77),(23.5,18.72)],light,'strip')
    dome(s,'Dial • sealed toric lens',u,z,[(21.55,19.06),(21.76,19.47),(22.04,19.68),(22.538,19.755),(23.1,19.68),(23.4,19.47),(23.54,19.06)],glass)
    for j in range(4):
        t=(j+.5)*pi/2.
        Q=[(u+(22.54+b)*cos(t)-a*sin(t),z+(22.54+b)*sin(t)+a*cos(t)) for a,b in poly(0,0,4.5,3.41,.56)]
        panel(Q,18.12,19.96,'An',.129,s,'Dial • baffle')
    ring(u,z,15.27,13.64,18.34,20.17,'Fe',s,.205,'Throat • relief',96)
    ring(u,z,12.63,11.78,17.59,20.41,'St',s,.093,'Optical • stand-off',112)
    disc(u,z,12.3,17.19,18.18,'Bk',s,.103,96,'Optical • backing')
    dome(s,'Drive • radiance gradient',u,z,[(.032+11.93*j/125,18.54+.67*(1-(j/125)**2)) for j in range(126)],bulb,'radial',112)
    for i,(r1,r2,h,m) in enumerate([(11.55,11.18,19.43,'Cu'),(10.36,9.67,19.23,'An'),(8.16,7.99,19.37,'St'),(6.99,6.47,19.54,'Ti')]):
        ring(u,z,r1,r2,18.27,h,m,s,.041,'Iris • rim',94)
    for j in range(24):
        t=j*tau/24.
        Q=[(u+(9.039+b)*cos(t)-a*sin(t),z+(9.039+b)*sin(t)+a*cos(t)) for a,b in poly(0,0,.72,.94,.175)]
        panel(Q,18.24,19.14,'St',.071,s,'Iris • aperture')
    dome(s,'Drive • convex glass',u,z,[(.017+12.345*j/18,20.03+3.68*(1-(j/18)**2)**.931) for j in range(19)],glass,None,144)
print('R4 optics shaped',flush=True)
for ob in list(R.objects)+list(O.objects):
    if ob not in old_parts and ob!=shaft:
        ctr=sum((Vector(v) for v in ob.bound_box),Vector())*.125
        ob.data.transform(Matrix.Translation(-ctr));ob.location=ctr
bpy.ops.object.select_all(action='DESELECT')
sc['purpose']='EA R4 / receiver and optical inserts, editable review source'
sc['source_path']='../EnergyFinish_R3/EA_R3_Construction.blend'
sc.cycles.transparent_max_bounces=14
camera(sc,*cams['Detail'])
sc.render.filepath='//EA_R4.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'EA_R4_Construction.blend'),relative_remap=True,compress=True)
