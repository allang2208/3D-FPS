"""Build an unposed, editable game prop from the current project M1911. All additions are exterior artwork."""
import bpy,bmesh,math,numpy as np,json,os,sys
from pathlib import Path
from mathutils import Vector,Matrix
from math import sin,cos,pi
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
A=np.load(job/'original.npz');src=json.loads((job/'origin.json').read_text())
sc=bpy.context.scene
names=['Crown','Chassis','Walnut','Magazine']
cols=[]
for name in names:
    c=bpy.data.collections.new('N9 | '+name);sc.collection.children.link(c);cols.append(c)
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def make(label,vertices,polys,group=0,finish=1,bone='WPN_Slide',width=0,angle=35,segments=2):
    me=bpy.data.meshes.new(label);me.from_pydata(vertices,[],polys);me.update()
    o=bpy.data.objects.new(label,me);cols[group].objects.link(o)
    o['bind']=bone;o['atlas']=group;o['finish']=finish
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0004)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free()
    if width:bevel(o,width,angle,segments)
    return o
def apply(o,m):
    select([o]);bpy.ops.object.modifier_apply(modifier=m.name)
def bevel(o,size,angle=35,count=2):
    mod=o.modifiers.new('Milled edges','BEVEL')
    mod.width=size;mod.segments=count;mod.limit_method='ANGLE';mod.angle_limit=math.radians(angle)
    mod.use_clamp_overlap=True;mod.harden_normals=False
    apply(o,mod)
def extrude(key,loop,a,b,axis=0,**kwargs):
    def pt(t,u,v):
        if axis==0:return (t,u,v)
        if axis==1:return (u,t,v)
        return (u,v,t)
    n=len(loop)
    return make(key,[pt(t,u,v) for t in (a,b) for u,v in loop],[list(range(n))[::-1],list(range(n,n*2))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],**kwargs)
def capsule(y,z,r,half,slant=0):
    out=[]
    for j in range(2):
        for i in range(9):
            theta=pi*(j+i/8)
            dz=half*(1-2*j)+sin(theta)*r
            out.append((y+cos(theta)*r+dz*slant,z+dz))
    return out
def arc(key,c,A,B,profile,count=48,**kwargs):
    c=np.array(c);u=np.array(A);v=np.array(B);normal=np.cross(u,v)
    verts=[];faces=[];rings=[]
    for r,h in profile:
        rings.append(list(range(len(verts),len(verts)+(1 if r==0 else count))))
        if r==0:verts.append(c+h*normal)
        else:verts.extend([c+h*normal+r*(cos(i*2*pi/count)*u+sin(i*2*pi/count)*v) for i in range(count)])
    for i,ring in enumerate(rings):
        b=rings[(i+1)%len(rings)]
        if len(b)==len(ring)==1:continue
        for j in range(count):
            k=(j+1)%count
            face=(ring[j%len(ring)],ring[k%len(ring)],b[k%len(b)],b[j%len(b)])
            faces.append(list(dict.fromkeys(face)))
    return make(key,verts,faces,**kwargs)
def side(key,sign,pt,pr,n=48,**kwargs):
    return arc(key,pt,[0,sign,0],[0,0,1],pr,n,**kwargs)
def diff(target,cutters):
    if len(cutters)>1:
        select(cutters);bpy.ops.object.join()
    obj=cutters[0]
    m=target.modifiers.new('Cut details','BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=obj
    apply(target,m)
    bpy.data.objects.remove(obj,do_unlink=True)
def headoff(n):
    if 'WoodPanel' in n:return 2,10
    if n.startswith('Magazine'):return 3,13
    if n in ('Detail7','Detail9'):return 3,14 if n=='Detail7' else 15
    if n=='Slide':return 0,1
    if n=='Frame':return 1,2
    if n=='Barrel_Rebuilt' or n=='ChamberHood':return 0,3
    if n in ('ChamberRearShadow','Bore_ShadowInsert'):return 0,7
    if n.startswith('GripScrew'):return 2,4
    if n=='Trigger':return 1,5
    if n=='Hammer':return 1,4
    if n in ('ThumbSafety','SlideStop','MagRelease'):return 1,6
    if n in ('MuzzleBushing','RecoilPlug','Detail34','Detail35','Detail30','Detail38'):return 0,4
    return 1,2
# IDs: 1 bluing, 2 frame, 3 stainless, 4 turned black, 5 satin, 6 controls,
# 7 recess, 8 champagne brass, 9 ceramic, 10 walnut, 11 phosphate, 12 polymer,
# 13 drawn magazine, 14 brass cartridge, 15 copper, 16 sight amber.
renames={'Detail7':'Cartridge_Case','Detail9':'Cartridge_Nose','Detail21':'Catch_End','Detail23':'Safety_Pin','Detail24':'Backstrap_Pin','Detail25':'Pivot_Head','Detail26':'Pivot_Rear','Detail27':'Rear_Axis','Detail30':'Face_Insert','Detail31':'Frame_Pin_A','Detail32':'Frame_Pin_B','Detail34':'Rear_Stud','Detail35':'Backplate','Detail37':'Detent_Housing','Detail38':'Rear_Plug'}
old={}
for n,info in src['parts'].items():
    if n in ['FrontSight','RearSight']:continue
    bone=info['group'][0]
    if n=='GripSafety':bone='N9_GripSafety'
    if n=='Detail25':bone='WPN_SlideRelease'
    group,finish=headoff(n)
    ob=make(renames.get(n,n),A[n].tolist(),A[n+'_f'].tolist(),group,finish,bone)
    # A recessed grip shoulder and slimmer beaded cover. No interleaving at the metal/wood junction.
    if n=='RightWoodPanel':
        for v in ob.data.vertices:
            z=v.co.z
            if z>.45:v.co.z=.45+.684*(z-.45)
    if n in ('Detail23','Detail37'):
        for v in ob.data.vertices:
            p=v.co
            if n=='Detail37':
                p.x=11.60+.876*(p.x-11.60);p.z=10.23+.808*(p.z-10.015)
                p.y=-.86+(p.y+1.2)*.966
            else:
                p.y=-2.55+(p.y+2.94)*.944
                p.z=10.23+(p.z-10.18)*.80
            p.x-=.16 if n=='Detail23' else 0
    ob.data.update()
    old[n]=ob;ob['source_part']=n
def cut_profile(o,body):
    diff(o,body)
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.dissolve_limit(bm,angle_limit=.0006,verts=list(bm.verts),edges=list(bm.edges))
    bm.to_mesh(o.data);bm.free();o.data.update()
# Pair of forward grasp panels, echoing the machined rear cuts.
cuts=[]
for s in (-1,1):
    for i in range(8):
        y=-134.8+3.06*i
        cuts.append(extrude('Flute tool',capsule(y,27.65,.81,5.19,.125),s*12.19,s*14.5,width=.14))
cut_profile(old['Slide'],cuts)
cuts=[side('Recess tool',1,(0,y,z),[(0,-7),(r+.33,-7),(r+.33,-4.18),(r,-3.82),(r,3.82),(r+.33,4.18),(r+.33,7),(0,7)],28) for y,z,r in [(-14.15,-6.45,1.92),(-12.93,-13.25,1.78),(-14.15,-20.2,1.87)]]
cut_profile(old['Trigger'],cuts)
# Dark coining and a rim at both ends of each pivot.
for j,(x,y,z,r) in enumerate([(-12.79,-37.63,8.65,2.17),(-12.8,44.18,8.03,2.08),(-12.5,53.77,2.75,1.28),(13.05,-35.41,8.48,2.04)]):
    side('Axis inset %d'%j,1 if x>0 else -1,(x,y,z),[(r,-.35),(r,.055),(r-.15,.18),(r-.25,.19),(r-.32,.08),(.03,.085),(.03,-.2)],36,group=1,finish=4,bone='WPN_SlideRelease' if j in (0,3) else 'WPN_root')
# Replace small sight facsimiles. Keep the accepted contour heights. Sculpt a recessed U-notch.
def bracket(cx,cz,r,depth,n=10):
    return [(cx+cos(pi+j*pi/n)*r,cz+sin(pi+j*pi/n)*depth) for j in range(n+1)]
extrude('Rear sight dovetail',[(-7.16,39.85),(7.16,39.85),(7.16,40.4),(6.68,41.37),(6.68,42.01),(-6.68,42.01),(-6.68,41.37),(-7.16,40.4)],26.87,35.05,1,finish=11,width=.15)
profile=[(-7.04,40.55),(7.04,40.55),(7.04,43.65),(5.95,44.98),(1.95,44.98)]+bracket(0,43.78,1.95,1.06)[::-1]+[(-1.95,44.98),(-5.95,44.98),(-7.04,43.65)]
extrude('Rear sight blade',profile,29.0,35.11,1,finish=11,width=.11)
for s in (-1,1):
    pt=(4.33*s,35.08,43.42)
    arc('Sight bezel '+str(s),pt,[0,0,1],[1,0,0],[(.91,-.2),(.94,.04),(.83,.14),(.71,.14),(.68,.08),(.68,-.2)],32,finish=4)
    arc('Rear ceramic '+str(s),pt,[0,0,1],[1,0,0],[(0,-.1),(.69,-.1),(.69,.07),(.58,.125),(0,.13)],32,finish=9)
    for i in range(5):
        z=40.79+i*.313
        extrude('Rear leaf %d %d'%(s,i),[(35.03,z),(35.19,z+.065),(35.19,z+.127),(35.03,z+.18)],.45*s,6.64*s,0,finish=11)
extrude('Front post',[(-151.19,41.29),(-139.8,41.29),(-139.8,44.02),(-140.22,44.37),(-147.52,44.37)],-1.38,1.38,finish=11,width=.125)
arc('Front sight bezel',(0,-139.8,43.29),[0,0,1],[1,0,0],[(.96,-.35),(.96,.02),(.85,.13),(.67,.13),(.63,-.2)],32,finish=8)
arc('Front sight enamel',(0,-139.8,43.29),[0,0,1],[1,0,0],[(0,-.13),(.69,-.13),(.69,.10),(.54,.17),(0,.19)],32,finish=16)
# Rear texture bands on raised contact areas. Conform to the accepted surfaces.
from mathutils.bvhtree import BVHTree
def ridges(key,obj,axis,beg,end,rows,span,width,rise):
    # axis is outward normal, u,v are transverse and length respectively.
    mesh=obj.data;tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons])
    u,v=[k for k in range(3) if k!=axis]
    vec=Vector((0,0,0));vec[axis]=1
    vs=[];fs=[]
    for t in np.linspace(beg,end,rows):
        pts=[]
        for x in np.linspace(span[0],span[1],6):
            p=Vector((0,0,0));p[u]=x;p[v]=t;p[axis]=160
            at,no,_,_=tree.ray_cast(p,-vec)
            if not at:break
            pts.append(at)
        if len(pts)!=6:continue
        i=len(vs)
        for j,p in enumerate(pts):
            for h,d in [(-width,-rise),(-width*.58,rise*.68),(width*.48,rise*.68),(width,-rise)]:
                q=p+vec*d;q[v]+=h;vs.append(q)
            if j:
                for k in range(4):fs.append((i+4*j+k-4,i+4*j+(k+1)%4-4,i+4*j+(k+1)%4,i+4*j+k))
        fs.extend([(i,i+1,i+2,i+3),(i+23,i+22,i+21,i+20)])
    if not vs:raise ValueError('Missing support for '+key)
    make(key,vs,fs,1,6,obj['bind'])
ridges('Hammer serrations',old['Hammer'],2,53.54,63.35,10,(-3.62,3.62),.34,.39)
ridges('Grip safety ledges',old['GripSafety'],1,-39.84,-31.36,8,(-4.28,4.28),.39,.27)
arc('Recoil face lip',(0,-154.75,10.495),[1,0,0],[0,0,1],[(4.61,-.14),(4.64,.045),(4.78,.165),(4.97,.165),(5.06,.04),(5.06,-.15)],56,finish=4)
arc('Crown burnish',(0,-155.88,28.98),[1,0,0],[0,0,1],[(5.83,-.09),(5.86,.07),(6.12,.21),(6.39,.21),(6.52,.08),(6.52,-.09)],80,finish=3,bone='WPN_Barrel')
arc('Crown recess',(0,-155.88,28.98),[1,0,0],[0,0,1],[(6.55,-.09),(6.56,.054),(6.71,.054),(6.76,-.09)],80,finish=4,bone='WPN_Barrel')
# Low glare comb, conformal to the crowned top in the supplied model.
srcmesh=old['Slide'].data
tree=BVHTree.FromPolygons([v.co for v in srcmesh.vertices],[p.vertices[:] for p in srcmesh.polygons])
vs=[];fs=[]
for k in range(-4,5):
    ix=len(vs)
    for j,y in enumerate([-136.,-135.25,-129.,-113.,-94.,-78.,-64.,-56.95,-56.21]):
        for dx,dz in [(-.208,-.1),(-.115,.089),(.115,.089),(.208,-.1)]:
            xx=k*.694+dx
            pt,no,_,_=tree.ray_cast(Vector((xx,y,82)),Vector((0,0,-1)))
            vs.append((xx,y,pt[2]+(dz if j not in (0,8) else -.14+dz*.55)))
        if j:
            for t in range(4):fs.append((ix+4*j-4+t,ix+4*j-4+(t+1)%4,ix+4*j+(t+1)%4,ix+4*j+t))
    fs.extend([(ix,ix+1,ix+2,ix+3),(ix+35,ix+34,ix+33,ix+32)])
make('Crown comb',vs,fs,0,11,'WPN_Slide')
ridges('Slide stop milling',old['SlideStop'],0,7.45,10.3,5,(-15.4,-5.1),.237,.235)
ridges('Safety shelf',old['ThumbSafety'],0,8.71,10.38,4,(36.43,41.4),.185,.23)
# Bright rimmed grip escutcheons with a clipped, bifurcated D monogram.
for s in (-1,1):
    pt=(s*15.04,32.26,-43.05)
    def seal(name,prof,mat,steps=64):
        return side(name+(' L' if s<0 else ' R'),s,pt,prof,steps,group=2,bone='WPN_root',finish=mat)
    seal('Rosette',[(6.73,-.89),(6.73,-.064),(6.31,.23),(6.07,.3),(5.98,.26),(5.89,.10),(5.74,.10),(5.54,.272),(5.34,.272),(5.05,.04),(5.05,-.62)],8)
    seal('Onyx field',[(0,-.62),(5.24,-.62),(5.24,.095),(4.85,.143),(0,.143)],11)
    seal('Engraved circle',[(4.83,.114),(4.79,.173),(4.68,.173),(4.64,.114)],8)
    # Split wing insignia, dark spar through a swept N.
    shape=[(-3.83,1.72),(-1.37,2.95),(1.18,-.41),(1.24,2.86),(2.56,2.11),(2.06,-2.69),(1.21,-2.69),(-1.24,.66),(-1.48,-2.32),(-2.59,-1.73),(-2.43,1.63)]
    for j,p in enumerate([shape,[(-3.87,.96),(-2.87,1.31),(-3.08,-.41)],[(2.95,1.64),(4.04,1.19),(2.82,-.35)]]):
        extrude('Gilt sign %d %d'%(s,j),[(pt[1]+s*x,pt[2]+z) for x,z in p],pt[0]+s*.11,pt[0]+s*.36,0,group=2,finish=8,bone='WPN_root',width=.04)
    for i in range(16):
        ang=i*pi/8
        q=[(pt[1]+r*cos(t),pt[2]+r*sin(t)) for r,t in [(5.64,ang-.009),(5.96,ang-.009),(5.96,ang+.009),(5.64,ang+.009)]]
        extrude('Bead tick %d %d'%(s,i),q,pt[0]+s*.02,pt[0]+s*.195,group=2,finish=4,bone='WPN_root')
    for i,(y,z) in enumerate([(18.596,-3.43),(46.76,-83.08)]):
        side('Escutcheon %d %d'%(s,i),s,(s*14.92,y,z),[(4.32,-1.01),(4.32,.04),(4.18,.145),(4.01,.145),(3.86,.06),(3.75,-.04),(3.75,-.8)],48,group=2,bone='WPN_root',finish=4)
        side('Screw collar %d %d'%(s,i),s,(s*14.92,y,z),[(3.87,-.48),(3.87,.10),(3.80,.154),(3.7,.154),(3.654,.04),(3.654,-.38)],48,group=2,bone='WPN_root',finish=8)
# Sculpted, radiused foot follows the magazine's rolled base line.
def bumper(key,section,finish):
    p=[];f=[]
    for level,(top,dx,dy,y0,y1) in enumerate(section):
        r=min(dx,3.75)
        n=0
        for corner in range(4):
            x=(dx-r)*(1 if corner in (0,3) else -1)
            y=(y1-r if corner<2 else y0+r)
            for k in range(8):
                t=(corner+k/7)*pi*.5
                yy=y+sin(t)*r
                p.append((x+cos(t)*r,yy,-96.1+(yy-39.5)*.151+top))
                n+=1
        if level:
            for k in range(n):
                a=level*n+k;b=level*n+(k+1)%n
                f.append((a,b,b-n,a-n))
    f+=[list(range(n)),list(range(len(p)-n,len(p)))[::-1]]
    return make(key,p,f,3,finish,'WPN_SOCKET_Magazine')
bumper('Floorplate reveal',[(.59,7.34,0,19.52,59.45),(.14,7.89,0,19.26,59.96),(-.26,7.89,0,19.26,59.96),(-.52,7.54,0,19.4,59.81)],4)
bumper('Magazine shoe',[(-.35,7.39,0,19.53,59.66),(-.86,8.03,0,18.44,60.45),(-2.15,8.35,0,17.02,60.96),(-2.65,8.06,0,16.81,60.86),(-3.18,7.51,0,17.1,60.18),(-3.32,7.1,0,17.45,59.89)],12)
for s in (-1,1):
    p=(-3.27,6.18)
    pts=[(s*x,y) for x,y in [(4.4,25.5),(5.0,26.2),(5.0,52.45),(4.4,53.12),(3.87,52.45),(3.87,26.2)]]
    ob=extrude('Heel tread %d'%s,pts,-3.64,-3.23,axis=2,group=3,bone='WPN_SOCKET_Magazine',finish=12,width=.13)
    for v in ob.data.vertices:v.co.z+=-96.1+(v.co.y-39.5)*.151
    ob.data.update()
# Finish game topology before UV projection. Normals follow broad flats.
def cleanup(o):
    m=o.data
    bm=bmesh.new();bm.from_mesh(m)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.00025)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(m);bm.free()
    m.update()
    m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
    m.set_sharp_from_angle(angle=math.radians(44.))
    m.uv_layers.new(name='UVMap')
    mod=o.modifiers.new('Weighted finish','WEIGHTED_NORMAL');mod.keep_sharp=True;mod.weight=42
    apply(o,mod)
for c in cols:
    for ob in c.objects:cleanup(ob)
print('Sculpted',[(c.name,len(c.objects),sum(len(o.data.polygons) for o in c.objects)) for c in cols],flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(job/'Body.blend'),compress=True)
