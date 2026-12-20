"""T8 stone seat. A single closed ashlar seat with two moulded trestles, separate simple collision.
Local X is depth, local Y is length, Z up, centimetres. Rebuild on a blank background file.
"""
import bpy,bmesh,math,os,random,json
from math import sin,cos,pi,tau,sqrt
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from pathlib import Path
dest=Path(os.environ['CR_BENCH'])
rng=random.Random(803125)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
name='SM_CR3_OakSeat'
vs=[];fs=[];data=[];part_ids=[]
# material id 0 cut limestone / 1 exposed edge / 2 recessed carving / 3 oxidised brass / 4 leaf relief
def point(pos,grade,polish,seed):
    vs.append(V(pos));data.append((grade,polish,seed));return len(vs)-1
def face(ids):
    fs.append(tuple(ids))
def bridge(low,high):
    for i,q in enumerate(low):
        face((low[i-1],q,high[i],high[i-1]))
def fan(r,center,reverse):
    for i,q in enumerate(r):
        face((center,q,r[i-1]) if reverse else (center,r[i-1],q))
def rr(w,l,r,steps,pieces=1):
    ps=[]
    for k,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        for j in range(steps+1):
            a=pi*.5*(k+j/steps)
            ps.append(V(((w-r)*sx+r*cos(a),(l-r)*sy+r*sin(a))))
        if pieces>1:
            count=pieces if k%2 else max(2,pieces//3)
            a=ps[-1];b=V((a.x,-a.y)) if k%2 else V((-a.x,a.y))
            for j in range(1,count):ps.append(a.lerp(b,j/count))
    return ps
def loft(seq,cy=0,quality=3,pieces=1,season=0,kind=0):
    seed=rng.random();prev=None
    for index,(z,w,l,r,wear) in enumerate(seq):
        row=[]
        for j,p in enumerate(rr(w,l,r,quality,pieces)):
            x,y=p; y+=cy
            if season:
                # Sparse small bruises in the free outer arris. The centre stays perfectly flat.
                mark=0.
                for xc,yc,width,depth in scars:
                    t=min(1.,((x-xc)**2+(y-yc)**2)/width**2)
                    mark+=depth*(1-t)**2
                v=min(1.,(z-49)/4.) if z>49 else 0.
                x-=mark*v*x/w*.62
                y-=mark*v*y/l*.32
                zc=z-v*mark*.52
            else:zc=z
            row.append(point((x,y,zc),kind,wear,seed))
        if prev is None:fan(row,point((0,cy,z),kind,wear,seed),True)
        else:bridge(prev,row)
        prev=row
    fan(prev,point((0,cy,z),kind,wear,seed),False)
scars=[(-28.,-76.,5.6,.7),(29.,34.,7.5,.68),(29.,-49.,5.6,.52),(-29.,68.,4.3,.4),
       (-28.,-9.,6.,.55),(13.,101.,4.,.58),(-26.,99.,4.,1.05),(28.,-99.,5.,.74)]
# The limestone is one long uninterrupted slab. A thin recessed string-course below the lip catches rain.
loft([(40.2,20.8,90.4,3,.31),(40.85,21.5,91.2,3.2,.71),(41.55,21.6,91.3,3.3,.59),
      (42.45,23.2,94.3,4.3,.51),(43.25,24.2,95.1,4.5,.77),(44.05,24.15,95.,4.5,.29),
      (44.45,23.65,94.8,4.5,.16),(46.35,23.65,94.8,4.5,.21),(46.9,24.25,95.4,4.6,.67),
      (47.55,25.4,97.,5.2,.36),(48.6,28.,100.6,6.1,.61),(49.5,29.,101.6,6.45,.82),
      (50.55,29.25,102.,6.8,.73),(54.6,29.25,102.,6.8,.57),(55.72,29.,101.75,6.55,.72),
      (56.75,28.36,101.11,6.05,.86),(57.55,27.35,100.1,5.67,.88),(58.,26.05,98.8,5.2,.7)],0,5,30,1)
loft([(44.87,23.56,94.72,4.4,.16),(45.02,23.93,95.,4.5,.58),(45.6,23.93,95.,4.5,.62),(45.8,23.56,94.72,4.4,.25)],0,3,1,0,3)
# Each end has a broad grounded shoe and a narrower swept waist, with load carried on solid shoulders.
for side in [-1,1]:
    y=68*side
    loft([(-2,25.25,13.4,3.1,.17),(1.12,26.,14.,3.4,.26),(4.65,26.,14.,3.4,.52),
          (5.53,25.55,13.67,3.,.88),(6.54,24.15,12.85,2.75,.70),(7.1,22.9,11.6,2.5,.32),
          (7.78,22.9,11.6,2.5,.2),(8.25,23.6,12.06,2.62,.6),(9.4,23.6,12.06,2.62,.63),
          (10.4,22.43,11.4,2.4,.81),(12.,19.7,10.4,2.3,.55),(15.,18.25,9.4,2.,.51),
          (18.5,17.9,9.,1.8,.46),(26.5,17.9,9.,1.8,.48),(29.3,18.3,9.5,1.9,.57),
          (31.,19.5,10.9,2.1,.58),(33.,21.5,13.,2.25,.65),(34.,23.6,15.,2.5,.77),
          (34.8,23.7,15.1,2.55,.62),(35.3,23.,15.,2.65,.27),(36.6,23.,15.,2.65,.28),
          (37.2,24.8,16.7,2.7,.76),(38.2,25.,16.9,3,.79),(40.25,25.,16.9,3,.55),
          (41.45,24.,16.,2.85,.41)],y,4,3)
    loft([(35.48,22.85,14.9,2.5,.35),(35.72,23.4,15.4,2.7,.6),
          (36.12,23.4,15.4,2.7,.67),(36.46,22.85,14.9,2.5,.37)],y,3,1,0,3)
# Coved knee braces create the open arch and blend into both trestles.
def arch(s):
    shape=[(60.,17.),(58.4,22.),(56.,26.5),(51.7,31.),(46.,34.1),(40.,36.5),
           (33.,38.),(23.,39.2),(12.,39.7),(0.,40.),(0.,42.),(61.,42.)]
    # Cross-depth bevel follows the scalloped soffit.
    prev=None;seed=rng.random()
    for x,bevel in [(-16.,.66),(-15.25,0),(15.25,0),(16.,.66)]:
        row=[]
        for i,(y,z) in enumerate(shape):
            row.append(point((x,s*(y+(bevel if i<4 else 0)),z+(bevel if i<10 else 0)),0,.76 if bevel else .48,seed))
        if prev:bridge(prev,row)
        else:face(row[::-1])
        prev=row
    face(prev)
for s in [-1,1]:arch(s)
def band(path,normal,half,depth,kind=3,closed=True):
    # Fine inlays sit slightly above their recessed dark stone channel.
    prev=None;first=None;seed=rng.random()
    for j,p in enumerate(path):
        a=path[j-1] if closed or j else p
        b=path[(j+1)%len(path)] if closed or j<len(path)-1 else p
        across=(b-a).normalized().cross(normal).normalized()
        row=[]
        for u,h,wear in [(-1.,-.16,.16),(-.87,depth*.56,.47),(-.54,depth,.78),(.54,depth,.78),(.87,depth*.56,.47),(1.,-.16,.16)]:
            row.append(point(p+across*(half*u)+normal*h,kind,wear,seed))
        if prev:bridge(prev,row)
        else:first=row
        prev=row
    if closed:bridge(prev,first)
    else:face(first[::-1]);face(prev)
def relief(center,U,W,r,mode):
    normal=U.cross(W).normalized()
    def v(x,y,z):return center+U*x+W*y+normal*z
    def petal(a):
        return (.80+.196*cos(4*a)-.035*cos(8*a))
    prev=None;seed=rng.random()
    for fac,height,shade in [(1.02,-.09,.12),(1.,.063,.13),(.90,.115,.17),(.86,.138,.24),(.81,.19,.49),(.58,.245,.65),(.19,.325,.68)]:
        row=[point(v(r*fac*petal(a)*cos(a),r*fac*petal(a)*sin(a),height),2 if fac>.845 else 4,shade,seed) for a in [j*tau/56 for j in range(56)]]
        if prev:bridge(prev,row)
        else:fan(row,point(v(0,0,-.12),2,.25,seed),True)
        prev=row
    fan(prev,point(v(0,0,.35),4,.69,seed),False)
    band([v(.92*r*petal(a)*cos(a),.92*r*petal(a)*sin(a),.112) for a in [j*tau/56 for j in range(56)]],normal,.235 if mode else .14,.131)
    for s in range(4):
        a=s*pi*.5
        base=v(.085*r*cos(a),.085*r*sin(a),.30)
        axis=U*cos(a)+W*sin(a);across=W*cos(a)-U*sin(a)
        # A fluted quatrefoil boss with a rolled central vein.
        prev=None;seed=rng.random()
        for j in range(9):
            t=j/8;width=max(.032,sin(t*pi)**.74)*r*.117
            h=.16+sin(t*pi)*(.27 if mode else .23)
            centerline=base+axis*t*r*.605-normal*.10*t
            row=[point(centerline+width*p*across+normal*z,4,w,seed) for p,z,w in [(-1,-.14,.2),(-.91,.01,.53),(-.32,h*.63,.83),(0,h,.88),(.32,h*.63,.83),(.91,.01,.53),(1,-.14,.2)]]
            if prev:bridge(prev,row)
            else:face(row[::-1])
            prev=row
        face(prev)
up=V((0,0,1))
for w,l,r,grade,half,height in [(22.74,95.50,5.,2,.68,.052),(22.74,95.50,5.,3,.32,.145),(20.22,92.99,4.6,2,.16,.052)]:
    band([V((p.x,p.y,58.)) for p in rr(w,l,r,6)],up,half,height,grade)
relief(V((0,0,58.)),V((1,0,0)),V((0,1,0)),12.2,True)
for side in (-1,1):
    # Tapered brass lancets, with a gap around the central motif and quiet stone sitting areas.
    for ax in [-1,1]:
        path=[V((ax*(4.1*(1-j/20)**2+.36),side*(11+j*1.27),58.01)) for j in range(21)]
        band(path,up,.19,.132,3,False)
    for sx in (-1,1):
        relief(V((sx*17.94,68*side,22.35)),V((0,sx,0)),up,6.82,False)
    relief(V((0,side*77.02,22.32)),V((-side,0,0)),up,8.2,False)
    path=[V((side*29.255,y,52.54)) for y in [-92.,92.]]
    band(path,V((side,0,0)),.19,.067,2,False)
# Triangulate and orient each watertight part. Transfer wear parameters by vertex.
me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
bm=bmesh.new();bm.from_mesh(me)
bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
for e in bm.edges:
    e.smooth=e.is_manifold and e.calc_face_angle(0)<.66
for f in bm.faces:f.smooth=True
bm.normal_update();bm.to_mesh(me);bm.free();me.update()
# Offline bent-accessibility, including the paving plane. No screen-space decal and no runtime traces.
tree=BVHTree.FromPolygons(vs,[tuple(p.vertices) for p in me.polygons],all_triangles=True)
occlusion=[]
for v in me.vertices:
    n=v.normal.normalized()
    if n.length<.8:n=up
    x=n.orthogonal().normalized();y=n.cross(x).normalized()
    p=v.co+n*.042
    blocked=0.
    for i in range(16):
        u=(i+.43)/16.;a=i*2.399963+(v.index%5)*.35
        ray=(x*cos(a)+y*sin(a))*sqrt(u)+n*sqrt(1.-u)
        reach=14.
        d=tree.ray_cast(p,ray,reach)[3]
        occ=0. if d is None else max(0.,1.-d/reach)**1.17
        if ray.z<-.01 and p.z<reach:occ=max(occ,1.-max(.0,p.z)/(-ray.z*reach))
        blocked+=occ
    occlusion.append(max(.21,1.-blocked*.063))
for label in ('Quarry','Finish','Contact','Grain'):me.uv_layers.new(name=label)
tex,finish,ao,seed=me.uv_layers[:]
for f in me.polygons:
    axis=max(range(3),key=lambda i:abs(f.normal[i]))
    for k in f.loop_indices:
        ii=me.loops[k].vertex_index;v=me.vertices[ii].co
        kind,wear,var=data[ii]
        a,b=[(v.y,v.z),(-v.x,v.z),(v.x,v.y)][axis]
        # Keep metric scale and the entire top face continuous, varying stone origin only by masonry unit.
        tex.data[k].uv=(a/109.+var*1.46,1.-b/109.-var*1.19)
        finish.data[k].uv=(kind,1.-wear)
        ao.data[k].uv=(v.z*.01,1.-occlusion[ii])
        seed.data[k].uv=(var,1.-max(.0,f.normal.z))
    # Micro-bevels and pointed petal tips need a finite area in the FBX tangent UV channel.
    # Only move tiny projected triangles, keep the winding and the scan sample centre.
    a,b,c=[tex.data[k] for k in f.loop_indices]
    u=b.uv-a.uv;v=c.uv-a.uv;det=u.x*v.y-u.y*v.x
    size=max(u.length,v.length,(v-u).length)
    if abs(det)<max(3.e-7,size*.00021):
        center=(a.uv+b.uv+c.uv)/3
        right=u.normalized() if u.length>.00001 else V((1.,0.))
        across=V((-right.y,right.x))*(1 if det>=0 else -1)
        if size>.005:
            # Long arris: retain the grain along the longest side, spread only its altitude.
            corners=[a,b,c]
            j=max(range(3),key=lambda i:(corners[i].uv-corners[i-1].uv).length)
            base=corners[j-1].uv
            x=(corners[j].uv-base).normalized()
            y=V((-x.y,x.x))*(1 if det>=0 else -1)
            target=corners[(j+1)%3]
            target.uv=base+x*(target.uv-base).dot(x)+y*.00078
        else:
            a.uv=center-(right+across)*.00043
            b.uv=center+right*.00086-across*.00043
            c.uv=center+across*.00086-right*.00043
me.uv_layers.active_index=0;tex.active_render=True;me.update()
o=bpy.data.objects.new(name,me);scene.collection.objects.link(o)
m=bpy.data.materials.new('M_CR3_OakSeat');m.diffuse_color=(.36,.31,.245,1)
me.materials.append(m);o.select_set(True);bpy.context.view_layer.objects.active=o
# The decorated geometry is not used for navigation or projectile physics.
boxes=[((0.,0.,49.2),(57.8,203.,17.6))]+[((0.,y,19.7),(45.,25.,43.)) for y in [-68.,68.]]
cages=[]
for i,(center,size) in enumerate(boxes):
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1.)
    for v in bm.verts:
        v.co=V([v.co[j]*size[j]+center[j] for j in range(3)])
    mesh=bpy.data.meshes.new('UCX_'+name+'_%02d'%i)
    bm.to_mesh(mesh);bm.free()
    c=bpy.data.objects.new(mesh.name,mesh);scene.collection.objects.link(c)
    c.display_type='WIRE';c.hide_render=True;c.select_set(True);cages.append(c)
bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,
      apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='STRIP')
for ob in cages:ob.hide_set(True)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active
        v.region_3d.view_location=V((0,0,29));v.region_3d.view_distance=294.
        v.region_3d.view_rotation=V((-1.,.58,-.5)).to_track_quat('-Z','Y')
        v.overlay.show_overlays=False;v.shading.color_type='MATERIAL';v.shading.show_cavity=True
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'OakSeat_R3.blend'),compress=True)
info={'triangles':len(me.polygons),'vertices':len(me.vertices),'ucx':boxes,'dimensions_cm':list(o.dimensions)}
(dest/'source.json').write_text(json.dumps(info,indent=2))
print('OAKSEAT',info,flush=True)
