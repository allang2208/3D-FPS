"""Pit Viper game prop, art iteration 05. Model-space silhouette and shader work only.
The terminal face is a sealed decorative cap. No mechanical internals, rig logic or runtime changes.
"""
from pathlib import Path
import sys, json, math
from mathutils import Vector, Matrix, Quaternion
import bpy

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
studio=(here/'venom_art_r2.py').read_text(encoding='utf8')
entry,sep,_=studio.partition('mode=sys.argv[-1]')
if not sep:raise RuntimeError('Studio revision missing')
exec(compile(entry,str(here/'venom_art_r2.py'),'exec'))
mode=sys.argv[-1]
def mesh(label):return bpy.data.objects['PV2 / '+label]
from r4_finish import design
import r3_finish as ornament
design(globals(),mode!='study')
def bounds(obj):
    pts=[obj.matrix_world@Vector(v) for v in obj.bound_box]
    return [Vector(fn(p[i] for p in pts) for i in range(3)) for fn in (min,max)]
oldtrim=mesh('Turned exit liner')
head=mesh('Factory compensator')
front,back=bounds(oldtrim)
oldlength=max(bounds(o)[1].y for o in body)-front.y
# Relative graphic proportions, not measured part sizes.
reach=oldlength*.048
extension=oldlength*.039
centre=mid.copy()
centre.y-=(reach+extension)*.5
oldface=bounds(head)[0].y
brow=mesh('Slide and sights')
# The crown marks, recessed pair of windows and foreground bevels move as a group.
# The added span falls on the flat artwork field before the luminous relief.
for obj in (head,brow,mesh('Copper barrel'),mesh('Chassis'),mesh('Sight bead')):
    for p in obj.data.vertices:
        y,z=p.co.y,p.co.z
        if obj==head or obj==mesh('Sight bead'):
            p.co.y-=reach
        elif obj==brow:
            if y+.566*(z-26.) < -62.31:p.co.y-=reach
        elif obj==mesh('Chassis'):
            if y<-104.:p.co.y-=reach
        elif y<-61.:p.co.y-=reach
    obj.data.update()
# Anchor the independent sight, tracks and paint after the silhouette change.
for o in list(sc.objects):
    if o in body or o==grip or o.type not in ('MESH','FONT','CURVE'):continue
    a,b=bounds(o)
    if b.y<-95:
        o.location.y-=reach
    elif o.type=='FONT' and b.y<-54 and a.y<-99:
        o.location.y-=reach*.27
    elif o.name.startswith('Crown line'):
        for spline in o.data.splines:
            for q in spline.points:
                if q.co.y<-63:q.co.y-=reach
oldtrim.hide_render=True
bpy.context.view_layer.update()

def finish(name,c,metal,rough,wear=.42,coat=.19):
    return surf('R5 / '+name,c,metal,rough,wear,coat)
graph=finish('Blue-black PVD',(.025,.032,.038),.84,.282,.52)
pewter=finish('Smoked pewter',(.052,.065,.068),.82,.325,.52)
moon=finish('Satin titanium',(.164,.188,.182),.84,.284,.42)
patina=finish('Deep verdigris',(.052,.108,.028),.765,.315,.42)
silicate=finish('Jade polish',(.189,.335,.065),.80,.194,.49,.31)
bone=finish('Edge sheen',(.134,.156,.153),.845,.273,.42)
charcoal=finish('Obsidian',(.012,.016,.02),.56,.407,.31,.061)
darkness=finish('Velvet black',(.00082,.001,.0011),.0,.932,0,0)
darkness.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.014
jade=surf('R5 / Mineral thread',(.14,.35,.027),.44,.245,.16,.36,(.095,.41,.006,.36))
art_parts=[]
def add(name,V,F,materials,slots,smooth=None):
    data=bpy.data.meshes.new('R5 • '+name)
    data.from_pydata(V,[],F);data.update()
    ob=bpy.data.objects.new(data.name,data);sc.collection.objects.link(ob)
    for mat in materials:data.materials.append(mat)
    for j,f in enumerate(data.polygons):
        f.material_index=slots[j];f.use_smooth=(smooth[j] if smooth else False)
    art_parts.append(ob)
    return ob
# A sealed, high-resolution fluted sculpture. The material transitions below share vertices.
def cap_art():
    N=288
    radius=(back.x-front.x)*.5
    cz=(front.z+back.z)*.5;cx=(front.x+back.x)*.5
    outer=front.y-reach-extension
    shoulder=oldface-reach
    mats=[graph,pewter,moon,patina,silicate,blackChrome,charcoal,darkness,jade,bone]
    # Sweep through the purely visual silhouette from the overlap lip over
    # the polished rim and into a black, closed optical recess.
    bands=[
       (-.13,.976,0,0),(-.018,.991,0,0),(.013,1.026,0,5),(.037,1.042,0,1),(.065,1.041,0,1),
       (.080,1.029,0,0),(.090,1.013,0,0),(.098,1.014,0,4),(.125,1.014,0,3),(.135,1.033,0,1),
       (.152,1.046,0,1),(.180,1.046,0,0),(.189,1.016,0,0),(.204,1.013,0,0),
       (.221,1.011,.16,1),(.248,1.010,.8,0),(.286,1.010,1,1),
       (.715,1.010,1,1),(.757,1.009,.87,1),(.785,1.009,.19,0),(.799,1.012,0,0),
       (.818,1.013,0,1),(.827,1.040,0,1),(.841,1.053,0,2),(.864,1.053,0,1),
       (.871,1.038,0,0),(.876,1.018,0,0),(.889,1.018,0,4),(.913,1.018,0,8),
       (.920,1.038,0,3),(.928,1.052,0,1),(.953,1.052,0,0),(.976,1.037,0,5),
       (.993,.998,0,9),(1.,.97,0,2),(1.,.93,0,0),(.994,.91,0,0),(.991,.89,0,5),
       (.992,.846,0,1),(.996,.839,0,2),(.996,.807,0,1),(.986,.77,0,0),(.941,.737,0,6),
       (.88,.708,0,6),(.824,.66,0,7),(.79,.515,0,7),(.784,.1,0,7)]
    verts=[];faces=[];ids=[];smooth=[]
    for k,(t,r,amp,material) in enumerate(bands):
        y=shoulder+(outer-shoulder)*t
        for j in range(N):
            a=2*pi*j/N
            local=(j+12)%24-12
            q=max(0,min(1,(8.5-abs(local))/3.65))
            falloff=q*q*(3-2*q)
            rad=radius*(r-amp*falloff*.073)
            verts.append((cx+rad*cos(a),y,cz+rad*sin(a)))
        if k==0:continue
        for j in range(N):
            i=(k-1)*N+j;a=(k-1)*N+(j+1)%N
            faces.append((i,a,a+N,i+N))
            m=material
            if amp>.08:
                q=abs((j+.5+12)%24-12)
                if q<=5.:m=charcoal_slot
                elif q<=8.:m=1 if q<=7 else 5
                elif q<=9.:m=1 if amp>=.8 else 0
            ids.append(m);smooth.append(True)
    ids.append(7);faces.append(tuple(range(len(verts)-N,len(verts))));smooth.append(False)
    add('Terminal / faceted satin',verts,faces,mats,ids,smooth)
    # Inlaid dashes on the dark face. These are purely optical detail at oblique views.
    for j in range(12):
        a=(j+.5)*2*pi/12
        points=[]
        for k in range(8):
            phi=a+(k-3.5)*.011
            points.append((cx+radius*.876*cos(phi),shoulder+(outer-shoulder)*.994,cz+radius*.876*sin(phi)))
        pic('R5 / Satin glint',points,radius*.0082,graph if j%3 else jade)
charcoal_slot=6
cap_art()
# Register a fine, dark transition tile to the new fascia. Only the narrow rim catches the light.
bpy.context.view_layer.update()
def motif(y,z,u,v,slope=.566,r=.188):
    return ornament.rounded([(y+a-slope*b,z+b) for a,b in [(-u,v),(u,v),(u,-v),(-u,-v)]],r,6)
def fascia():
    for sign in (1,-1):
        def base(offset):
            return lambda y,z:sample(brow,y,z,sign)+offset
        params=[(4.50,6.11),(4.362,6.03),(4.215,5.918),(4.043,5.80),(3.928,5.64)]
        panels=[motif(-68.79,24.31,u,v) for u,v in params]
        ornament.plate('R5 / Eclipse bridge',panels,
                 [base(-.065),base(.071),base(.126),base(.054),base(.076)],[blackChrome,pewter,silk,charcoal],sign,cap=graph)
        # Parallel, low-contrast facets inside the panel use the same perspective as the front scallops.
        for j in range(5):
            y=-68.79+(j-2)*1.271
            p=[motif(y,24.31,a,b,.566,.102) for a,b in [(.472,4.91),(.395,4.827),(.213,4.66)]]
            ornament.plate('R5 / Bridge grain',p,[base(.079),base(.108),base(.114)],
                           [black,pewter if j!=4 else patina],sign,cap=charcoal if j!=4 else silicate)
        # A fine bevel line on the front block and alternate metal slashes.
        for j in range(2):
            y=-137.80-reach+2.19*j
            p=[motif(y,19.845,a,b,.70,.071) for a,b in [(.499,3.63),(.388,3.53),(.238,3.42)]]
            ornament.plate('R5 / End stripes',p,[11.90,12.006,11.982],
                            [charcoal,pewter],sign,cap=jade if j else patina)
        # Insert along the lower graphic sweep, tying it to the shoulder.
        lowerMark=[(-132.0,10.61),(-124.02,10.61),(-122.66,8.05),(-130.54,8.05)]
        nested=[inset(lowerMark,-127.33,9.33,u,v) for u,v in [(1.,1.),(.976,.90),(.936,.766)]]
        ornament.plate('R5 / Register',nested,[11.905,12.05,12.011],[graph,pewter],sign,cap=charcoal)
        for j in range(5):
            lane=-130.09+j*1.358
            ornament.badge('R5 / Gauge',ornament.slot(lane,9.33,.579,1.49,.491,.101),12.088,.137,patina if j<4 else silicate,sign,.034)
    # Contoured highlights on the pre-existing twin window. Use the same body artwork.
    sleeve=mesh('Copper barrel')
    satin=finish('Satin green light',(.141,.201,.069),.819,.28,.38,.39)
    sleeve.data.materials[0]=satin
    # Subtle colour variation on the already visible part of the prop.
    for o in list(sc.objects):
        if o.name.startswith('Filigree') and o.type=='CURVE':
            p=o.data.splines[0].points[0].co
            if p[1]<-132 or -119.<p[1]<-110.:o.hide_render=True
    # Crown graphics follow the continuous top band below.
fascia()
# Remove the folded patch of the old display mesh under the lip. Two of
# the old coplanar triangles face the opposite way, producing a white flash.
def tidy_shoulder():
    import bmesh
    me=head.data
    bm=bmesh.new();bm.from_mesh(me)
    Y=oldface-reach+14.174
    patch=[f for f in bm.faces if abs(f.normal.y)>.999 and abs(f.calc_center_median().y-Y)<.015 and max(v.co.z for v in f.verts)>32]
    by={v for f in patch for v in f.verts}
    if len(patch)!=6 or len(by)!=8:raise RuntimeError('Front plate changed. Re-select display facets.')
    def pick(side,x):
        return min(by,key=lambda v:abs(side*x-v.co.x))
    G,H,B,C,D,F,E,A=[pick(side,x) for side,x in [(-1,8.06),(-1,7.98),(-1,5.60),(-1,4.76),(1,4.76),(1,5.60),(1,7.98),(1,8.06)]]
    if len({G,H,B,C,D,F,E,A})!=8:raise RuntimeError('Display seam not identified')
    bmesh.ops.delete(bm,geom=patch,context='FACES_ONLY')
    for e in list(bm.edges):
        if not e.link_faces and all(v in by for v in e.verts):bm.edges.remove(e)
    for v in [C,D]:v.co.z=B.co.z-.118
    n=len(me.materials);me.materials.append(charcoal)
    for corners in [(G,H,B),(H,C,B),(B,C,D),(B,D,F),(F,D,E),(F,E,A)]:
        f=bm.faces.new(corners);f.material_index=n;f.smooth=False
        f.normal_update()
        if f.normal.y>0:f.normal_flip()
    bm.to_mesh(me);bm.free();me.update()
    print('PV2ART crown fold replaced with six connected patches',flush=True)

def spine():
    # Inset lozenge and a single jade thread share the same outer field.
    for obj in list(sc.objects):
        if obj.name.startswith(('Crown line','R5 / Upper pinstripe')):obj.hide_render=True
    z=brow.ray_cast(Vector((0.,-60.,58)),Vector((0.,0.,-1.)))[1].z
    turn=Matrix.Rotation(-pi/2,4,'Y')
    contour=[(-78.67,0.),(-74.74,2.55),(-51.96,2.55),(-46.23,0.),(-51.96,-2.55),(-74.74,-2.55)]
    rim=[ornament.rounded(inset(contour,-62.4,0,k,t),.408) for k,t in [(1,1),(.994,.94),(.974,.833),(.967,.798)]]
    plate=ornament.plate('R5 / Spine satin',rim,[z-.043,z+.079,z+.164,z+.11],[graph,pewter,blackChrome],1,cap=graph)
    plate.matrix_world=turn
    for side in [-1,1]:
        path=[(-76.,0.),(-73.64,side*1.136),(-56.,side*1.136),(-52.45,side*.111)]
        pts=[(side*0.+x,y,z+.122) for y,x in path]
        pic('R5 / Spine gliss',pts,.079,pewter)
    for x,y,finish in [(-70.55,10.05,patina),(-60.08,8.40,silicate)]:
        o=ornament.badge('R5 / Mineral index',ornament.slot(x,0,y,.508,0,.198),z+.218,.16,finish,1,.042)
        o.matrix_world=turn
    for j in range(3):
        y=-53.51+j*1.30
        o=ornament.badge('R5 / Dark tick',ornament.slot(y,0,.44,1.54,.39,.14),z+.173,.148,pewter if j!=2 else olive,1,.036)
        o.matrix_world=turn

tidy_shoulder()
spine()
bpy.context.view_layer.update()

def shoot_study():
    sc.cycles.samples=7
    art('First',(0,centre.y,centre.z),(430,0,0),280,1624,1032)
    art('FaceStudy',(0,-140,21.8),(304,-238,103),90,1060,650,twist=-.052)
    art('BridgeStudy',(10,-72.7,22.5),(420,-93,61),68,924,529)
if mode=='study':
    shoot_study()
else:
    from r5_scene import package
    package(globals())
