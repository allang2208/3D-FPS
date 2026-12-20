import bpy as b,bmesh,os,numpy as np,math,sys,random,json
from pathlib import Path
from math import pi,tau,cos,sin,sqrt,atan2,exp
from mathutils import Vector,Matrix,Quaternion
Z=Path(__file__).resolve().parent.parent
P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo08'
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=base/'SourceAssets/Weapons'/Z.name;dest=A/'Photo08';rev=base.parent/'ArtReviews'/Z.name/'Photo08'
b.ops.wm.open_mainfile(filepath=str(A/'Photo07/S12K_Photo07.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;sc.frame_set(1)
old=b.data.objects['Saiga12K_SurfaceRebuilt']
def islands(bm):
 seen=set()
 for v in bm.verts:
  if v in seen:continue
  bag=[v];seen.add(v)
  for w in bag:
   for e in w.link_edges:
    t=e.other_vert(w)
    if t not in seen:seen.add(t);bag.append(t)
  xyz=np.array([v.co[:] for v in bag])
  yield bag,xyz.min(0),xyz.max(0),{f.material_index for v in bag for f in v.link_faces}

# S12K art department. All coordinates refer to the existing viewmodel.
rng=random.Random(80)
args=sys.argv[sys.argv.index('--')+1:]
tiny='--proof' in args
def group(title):
 c=b.data.collections.new('08 | '+title);sc.collection.children.link(c);return c
hull=group('01   Receiver and cover')
left=group('02   Left profile and proof marks')
front=group('03   Fore-end and rib')
furn=group('04   Moulded furniture')
end=group('05   Barrel finish')
trim=group('06   Accents')
studio=group('07   Photographic stage')
view=group('08   Viewmodel poses')
# Keep only the approved V7 independent magazine, shade, bolt and selector assembly.
for c in list(b.data.collections):
 if c.name.startswith(('S12K - design','03  |','06 |')):
  c.hide_render=True;c.hide_viewport=True
for ob in list(sc.objects):
 if ob.type in ('LIGHT','CAMERA') or ob.name.startswith(('07 | rear stud','07 | receiver stud','07 | rear flush pin','07 | pivot neighbour')):
  ob.hide_render=True;ob.hide_set(True)
 if ob.name.startswith('05 |') and ob.type=='EMPTY':continue
 if ob.name.startswith('07 | handling wear'):ob.hide_render=True;ob.hide_set(True)
bm=bmesh.new();bm.from_mesh(old.data);cut=[]
# Preserve only the original moving trigger, guard, release, and cartridge highlights.
for i,(vs,lo,hi,ids) in enumerate(islands(bm)):
 if i in (66,67,10,11,12,15) or ids & {9,13,14}:continue
 cut+=vs
bmesh.ops.delete(bm,geom=cut,context='VERTS');bm.to_mesh(old.data);bm.free()
old.data.update();old.name='08 | Retained V7 trigger group'
def mesh(name,v,faces,mat,c,soft=True,bevel=0,mi=None):
 me=b.data.meshes.new(name);me.from_pydata(v,[],faces)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(me);bm.free();me.update()
 o=b.data.objects.new(name,me);c.objects.link(o)
 for m in mat if isinstance(mat,(tuple,list)) else [mat]:me.materials.append(m)
 if mi is not None:me.polygons.foreach_set('material_index',mi)
 if soft:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
 if bevel>0:
  md=o.modifiers.new('Edge roll','BEVEL');md.width=bevel;md.segments=4;md.harden_normals=True;md.limit_method='ANGLE';md.angle_limit=.38;md.use_clamp_overlap=True
  md=o.modifiers.new('Broad faces','WEIGHTED_NORMAL');md.keep_sharp=True;md.weight=65
 return o
def loft(name,rows,m,c,smooth=True,bev=0,closed=True,wrap=False,faceset=None):
 n=len(rows[0]);f=[];idx=[]
 for j in range(len(rows) if wrap else len(rows)-1):
  s=j*n;r=((j+1)%len(rows))*n
  for k in range(n):
   i=(k+1)%n;f.append((s+k,s+i,r+i,r+k));idx.append(faceset(j,k)if faceset else 0)
 if closed and not wrap:
  f.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))]);idx.extend([0,0])
 return mesh(name,[p for row in rows for p in row],f,m,c,smooth,bev,idx if faceset else None)
def panel(name,x1,x2,yz,m,c,bev=.026):
 return loft(name,[[(x,y,z)for y,z in yz]for x in (x1,x2)],m,c,True,bev)
def block(name,p,d,m,c,bv=.031):
 x,y,z=p;X,Y,H=[v*.5 for v in d]
 return panel(name,x-X,x+X,[(y-Y,z-H),(y+Y,z-H),(y+Y,z+H),(y-Y,z+H)],m,c,bv)
def lathe(name,center,axis,pr,m,c,n=72,bev=0,wrap=False,face=None):
 x,y,z=center
 def point(a,u,v):return (x+a,y+u,z+v) if axis==0 else (x+u,y+a,z+v) if axis==1 else (x+u,y+v,z+a)
 rows=[[point(a,r*cos(tau*j/n),r*sin(tau*j/n))for j in range(n)]for a,r in pr]
 return loft(name,rows,m,c,True,bev,True,wrap,face)
def pin(name,pt,axis,r,thick,m,c,bev=.015,n=48):
 return lathe(name,pt,axis,[(-thick/2,r),(thick/2,r)],m,c,n,bev)
def line(name,pts,radius,m,c,closed=False,smooth=False):
 cu=b.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=12;cu.bevel_depth=radius;cu.bevel_resolution=3;cu.use_fill_caps=True
 if smooth:
  s=cu.splines.new('BEZIER');s.bezier_points.add(len(pts)-1)
  for a,p in zip(s.bezier_points,pts):a.co=p;a.handle_left_type='AUTO';a.handle_right_type='AUTO'
 else:
  s=cu.splines.new('POLY');s.points.add(len(pts)-1)
  for a,p in zip(s.points,pts):a.co=(*p,1.)
 s.use_cyclic_u=closed
 cu.materials.append(m);ob=b.data.objects.new(name,cu);c.objects.link(ob);return ob
def ease(x,a=0.,z=1.):
 t=max(0.,min(1.,(x-a)/(z-a)));return t*t*(3-2*t)
def step(x,t):return math.copysign(abs(x)**t,x)
def oval(t,k):return step(cos(t),k),step(sin(t),k)
def smoothkeys(table,sub=7):
 tab=np.array(table);v=tab[:,1:];dt=np.diff(tab[:,0]);m=np.diff(v,axis=0)/dt[:,None]
 dn=np.vstack([m[:1],np.where(m[1:]*m[:-1]<=0.,0.,2*m[1:]*m[:-1]/np.where(abs(m[1:]+m[:-1])<1e-9,1,m[1:]+m[:-1])),m[-1:]])
 rows=[]
 for j,d in enumerate(dt):
  for t in np.arange(sub)/sub:
   z=ease(t);x=(1.-z)*v[j]+z*v[j+1]+d*t*(1.-t)*((1-t)*dn[j]-t*dn[j+1])
   rows.append((tab[j,0]+d*t,*x))
 return rows+[tuple(tab[-1])]
def sdist(u,v,x,y,r):
 a=abs(u)-x+r;h=abs(v)-y+r
 return math.hypot(max(0,a),max(0,h))+min(max(a,h),0)-r
def mark(txt,pt,size,m,c,sign=1,weight=False,slant=0.,tracking=1.08):
 cu=b.data.curves.new('Characters','FONT');cu.body=txt
 ft='arialbd.ttf' if weight else 'arial.ttf'
 cu.font=b.data.fonts.load('C:/Windows/Fonts/'+ft,check_existing=True);cu.align_x='CENTER';cu.align_y='CENTER';cu.size=size;cu.space_character=tracking;cu.resolution_u=9;cu.extrude=.0012;cu.bevel_depth=.001;cu.bevel_resolution=2
 obj=b.data.objects.new('08 | '+txt,cu);c.objects.link(obj)
 obj.location=pt;obj.rotation_mode='QUATERNION';obj.rotation_quaternion=Matrix(((0,0,sign),(sign,0,0),(0,1,0))).to_quaternion()@Quaternion((0,0,1),slant);cu.materials.append(m)
 return obj

def coat(name,shade,metal,rough,grain=.18,wear=.17,orient=(1.,1.,1.),floor=False):
 m=b.data.materials.new('08 | '+name);m.use_nodes=True
 nt=m.node_tree;n=nt.nodes;bs=n.get('Principled BSDF')
 def new(cls):return n.new('ShaderNode'+cls)
 def put(a,key,v):
  if isinstance(v,b.types.NodeSocket):nt.links.new(v,a.inputs[key])
  else:a.inputs[key].default_value=v
 def mathf(op,a,y,cl=False):
  d=new('Math');d.operation=op;put(d,0,a);put(d,1,y);d.use_clamp=cl;return d.outputs[0]
 def mul(a,y):return mathf('MULTIPLY',a,y)
 def plus(a,y):return mathf('ADD',a,y)
 def lim(a,scale,t):return mathf('ADD',mul(a,scale),-scale*t,True)
 def mix(x,y,z):
  d=new('MixRGB');put(d,0,z);put(d,1,x);put(d,2,y);return d.outputs[0]
 def color(f):return tuple(v*f for v in shade)+(1.,)
 tex=new('TexCoord').outputs['Object']
 def noise(scale,vec=(1.,1.,1.),detail=3,rough=.61):
  v=new('VectorMath');v.operation='MULTIPLY';put(v,0,tex);put(v,1,vec)
  a=new('TexNoise');put(a,'Vector',v.outputs[0]);put(a,'Scale',scale);put(a,'Detail',detail);put(a,'Roughness',rough);return a.outputs['Fac']
 soft=noise(.65,orient,4);pore=noise(12.,(1.,.88,.91),3.7,.68)
 mid=noise(3.3,orient,3.8);small=noise(57.,(1.,1.,1.),1.6,.62)
 streak=noise(19.5,(1.,.018,1.),2.8)
 fleck=mul(lim(streak,10.25,.638),lim(mid,6.,.458))
 point=new('NewGeometry').outputs['Pointiness']
 polish=mul(lim(point,12.0,.504),mul(wear,plus(.23,pore)))
 scratches=mul(mul(fleck,.69),wear)
 patina=noise(7.,(.69,.51,1.),4.3,.64)
 fineWear=mul(lim(plus(streak,patina),5.7,1.314),mul(lim(soft,6.,.331),wear))
 mask=plus(polish,plus(fineWear,scratches))
 tint=mix(color(.27),color(1.74),plus(mul(soft,.62),mul(mid,.38)))
 tint=mix(tint,color(.36),mul(lim(soft,6,.503),.22))
 tint=mix(tint,(.31,.296,.262,1)if metal>.24 else (.116,.098,.079,1),mask)
 put(bs,'Base Color',tint);put(bs,'Metallic',metal)
 rr=plus(rough,plus(mul(plus(pore,-.5),.485),mul(plus(soft,-.5),.221)))
 put(bs,'Roughness',plus(rr,plus(mul(mask,-.193),mul(plus(mid,-.5),.267))))
 ht=plus(mul(pore,.73),plus(mul(small,.27),mul(streak,.13 if metal>.24 else .018)))
 if floor:
  # Skewed cross weave in the two principal directions on the fabric.
  def weave(axis):
   q=new('TexWave');q.wave_type='BANDS';q.bands_direction=axis;put(q,'Vector',tex);put(q,'Scale',3.8 if axis=='Y' else 4.2);put(q,'Distortion',1.12);put(q,'Detail',2.);return q.outputs[0]
  ht=plus(mul(ht,.71),mul(weave('Y'),weave('Z')))
 bump=new('Bump');put(bump,'Height',plus(ht,mul(fleck,-.105)));put(bump,'Strength',grain if floor else (grain*1.83 if metal>.24 else grain*1.15));put(bump,'Distance',.051 if metal>.24 else .051);put(bs,'Normal',bump.outputs[0])
 if metal<.2:put(bs,'Specular IOR Level',.33)
 if floor:put(bs,'Sheen Weight',.15)
 for i,node in enumerate(n):
  if node not in (bs,n.get('Material Output')):node.location=(-1940+235*(i//8),510-253*(i%8))
 return m
metal=coat('Dark oxide over pressed steel',(.028,.031,.035),.702,.382,.21,.299,(1.,.64,1.))
blue=coat('Blued cover',(.027,.032,.039),.79,.349,.154,.335,(1.,.41,1.))
black=coat('Satin graphite',(.017,.020,.023),.66,.413,.147,.148)
plate=coat('Parkerised',(.034,.037,.04),.68,.443,.21,.22)
rim=coat('Edge rub',(.116,.117,.117),.79,.33,.12,.105)
bright=coat('Exposed steel',(.211,.199,.182),.91,.307,.098,.16)
recess=coat('Recess',(.004,.0045,.0055),.44,.676,.12,.024)
pinmat=coat('Pin heads',(.022,.024,.027),.81,.312,.152,.24)
resin=coat('Stock polymer',(.013,.014,.015),.056,.454,.427,.121)
shell=coat('Glass filled nylon',(.013,.014,.016),.05,.441,.411,.114)
rubber=coat('Butt plate',(.0105,.0115,.012),.002,.68,.49,.028)
inset=coat('Grip field',(.012,.014,.016),.016,.514,.304,.075)
teeth=coat('Die checkering',(.017,.018,.019),.02,.429,.286,.026)
logo=coat('Pressed lettering',(.008,.009,.011),.44,.395,.081,.083)
ink=coat('Faded phosphate print',(.104,.096,.079),.54,.489,.118,.071)
# Original right receiver paint includes the thin worn arc.
arc=b.data.materials['07 | Black receiver lacquer']
old.data.materials[0]=metal;old.data.materials[16]=blue;old.data.materials[9]=metal
def rivet(sign,x,y,z,r,style='domed',c=left):
 h=sign*x
 def disc(n,rad,dep,th,ma,bev=.01):return pin(n,(sign*(h+dep),y,z),0,rad,th,ma,c,bev,56)
 disc('Seat',r*1.05,.003,.028,recess)
 if style=='domed':
  seq=[(.0,.98),(.052,.98),(.141,.95),(.257,.827),(.315,.683),(.365,.48),(.394,.25),(.4,.045)]
  lathe('Rounded rivet',(x,y,z),0,[(sign*a*r,r*j)for a,j in seq],pinmat,c)
 elif style=='hole':
  lathe('Recessed bushing',(x,y,z),0,[(sign*e*r,f*r)for e,f in [(-.01,.98),(.11,1.),(.21,.94),(.237,.83),(.244,.67),(.208,.591),(.127,.55),(0.,.55)]],(black,metal,rim),c,64,0,True,lambda a,b:2 if a==2 or a==5 else 1 if a==3 else 0)
  disc('Interior',r*.56,.023,.028,recess)
 else:
  disc('Pin',r*.94,.03,.067,metal if style=='flush' else pinmat,.013)
  if style=='slot':
   o=block('Slot',(sign*(h+.065),y,z),(.006,r*1.36,r*.23),recess,c,.0016);o.location=(sign*(h+.065),y,z);o.data.transform(Matrix.Translation(-o.location));o.rotation_euler.x=.245
  if style=='flat':disc('Press mark',r*.82,.06,.012,rim,.004)

# Receiver silhouette shared by both sides. New highlights along the folded edge.
receiver=panel('Bent receiver shell',-1.12,1.28,[(-18.64,1.61),(-16.9,1.59),(-7.83,1.068),(1.17,.65),(7.95,.479),(7.95,4.72),(7.75,4.823),(-18.64,4.823)],arc,hull,.059)
# The selector burnish belongs only on the selector side.
receiver.data.materials.append(metal)
for f in receiver.data.polygons:
 if f.normal.x>-.9:f.material_index=1
# Shallow recess around the front panel on each side.
for s in (-1,1):
 x=.08+s*1.2
 panel('Front shoulder',x-s*.027,x+s*.168,[(-18.708,3.176),(-12.395,3.176),(-12.164,3.223),(-11.982,3.324),(-11.83,3.518),(-11.785,3.701),(-11.785,4.612),(-16.377,4.859),(-16.617,6.25),(-17.15,6.543),(-18.678,6.543)],plate,hull,.038)
 panel('Radiused casing end',x+s*.167,x+s*.239,[(-18.747,3.27),(-18.502,3.297),(-18.446,6.229),(-18.755,6.353)],black,hull,.024)
 line('Folded lower lip',[(x,-7.39,1.091),(x,1.55,.68),(x,7.723,.52)],.021,black,hull)
 panel('Grip block',-.534,.694,[(.918,.743),(4.26,.57),(4.48,.159),(2.675,.021),(.99,.16)],black,hull,.064) if s==-1 else None
# V7 lettering and pointers remain in their original frame.
rivet(-1,-1.12,3.877,2.817,.203,'hole',hull)
rivet(-1,-1.12,5.971,1.402,.202,'hole',hull)
rivet(-1,-1.12,6.569,3.971,.245,'domed',hull)
rivet(-1,-1.12,3.99,1.422,.163,'flush',hull)
panel('Satin side catch',-1.251,-1.099,[(5.15,2.55),(5.192,2.323),(5.372,2.249),(6.902,2.229),(7.026,2.36),(7.026,2.897),(6.919,3.044),(5.39,3.035),(5.207,2.936)],rim,hull,.046)
rivet(-1,-1.255,5.57,2.654,.215,'hole',hull)
# Single swept crown with an underside return. A shorter raised edge over the sliding shade.
def sealed_section(t):
 # t is y, decreasing toward muzzle. Reduce the height at the rolled rear.
 d=ease(t,5.37,7.66)
 w=1.272-.055*d;mid=6.437-1.135*d;top=8.102-1.728*d
 low=4.615+.014*sin(t*.188)+.128*d
 cut=1.-ease(t,-.24,.15)
 bottom=low+(6.608-low)*cut
 pts=[]
 for off in [0.,.091]:
  r=w-off;a=mid-.005*off
  right=[(.08-r+.062,bottom+.012),(.08-r+.016,bottom+.016),(.08-r,bottom+.058),(.08-r,max(a,bottom+.082))]
  arcpts=[]
  for ang in np.linspace(pi,0,138):
   m=max(0.,min(1.,(-cos(ang)-.45)*2))
   z=a+(top-a-off)*sin(ang)
   band=abs(cos(ang))
   z+=.039*(1-ease(band,.635,.75))*(1-ease(t,5.17,6.787))+.027*exp(-((band-.77)/.045)**2)
   if m>0:z+=m*max(0.,bottom+.083-a)*(1-sin(ang))
   arcpts.append((.08+r*cos(ang),z))
  leftpts=[(.08+r,low+.67),(.08+r,low+.149),(.08+r-.018,low+.093),(.08+r-.053,low+.032),(.08+r-.11,low+.006)]
  # The formed open edge ends flush at the window.
  arr=right[:3]+arcpts+leftpts
  if off:
   arr=[(x,z+.026 if i<3 or i>=len(arr)-4 else z)for i,(x,z) in enumerate(arr)]
   arr.reverse()
  pts.extend(arr)
 return [ (x,t,z) for x,z in pts ]
ys=sorted(set([-16.662,-16.633,-16.58,-16.45,-15.98,-15.43,-14.37,-12.2,-9.9,-8.,-5.,-1.,-.52]+list(np.linspace(-.27,.165,23))+[.315,.62,1.,2.,3.,4.,5.]+list(np.linspace(5.37,7.64,56))))
cover=loft('Continuous formed top cover',[sealed_section(t) for t in ys],blue,hull)
# Sheet-metal return visible at the rear and low rear release button.
endring=sealed_section(7.638)[:146];panelpts=[(x,z)for x,y,z in endring]
loft('Rolled rear closure',[[(x,y,z)for x,z in panelpts]for y in (7.53,7.712)],blue,hull,True,.024)
panel('Rear latch aperture',-.496,.656,[(7.686,5.21),(7.728,5.218),(7.728,5.921),(7.69,5.947)],recess,hull,.019)
block('Release button',(.08,7.784,5.565),(.918,.302,.534),plate,hull,.081)
for j in range(4):
 block('Thumb press groove',(.08,7.934,5.404+.098*j),(.727,.019,.041),black,hull,.009)
for s in [-1,1]:
 x=.08+1.278*s
 panel('Rolled side ledge',x-s*.03,x+s*.023,[(.314,4.691),(7.46,4.729),(7.46,4.817),(.314,4.824)],black,hull,.022)
 pin('Cover button',(.08+s*1.278,-16.114,6.956),0,.142,.085,pinmat,hull,.019)
# The player-facing side has its own pressing, stampings, and raised rail.
panel('Left upper reinforcement',1.239,1.381,[(-16.688,4.567),(-11.641,4.564),(-11.265,4.808),(-11.13,5.642),(-11.742,6.462),(-16.696,6.51)],metal,left,.048)
panel('Left side seal',1.246,1.356,[(-11.591,4.527),(6.691,4.527),(7.446,4.786),(7.438,4.867),(-11.414,4.823)],black,left,.034)
panel('Low carriage',1.264,1.504,[(-7.112,1.984),(-6.819,2.229),(-4.412,2.626),(-4.11,2.773),(-3.851,2.81),(3.91,2.81),(4.385,2.647),(4.608,2.383),(4.608,2.041),(4.449,1.848),(4.214,1.77),(-.916,1.55),(-1.148,1.451),(-2.294,1.45),(-2.41,1.931),(-3.565,2.021),(-6.558,1.408),(-6.891,1.443),(-7.114,1.622)],black,left,.058)
panel('Rail | swept foot',1.48,1.659,[(-6.838,2.577),(-6.578,2.847),(-4.59,2.932),(-4.174,3.19),(3.996,3.19),(4.105,2.945),(3.913,2.454),(.1,2.43),(-.729,1.873),(-2.296,1.859),(-2.502,2.33),(-3.451,2.392),(-4.263,2.23),(-6.633,1.852)],plate,left,.049)
panel('Rail | bevel crown',1.604,1.787,[(-6.58,2.632),(-6.51,2.852),(3.613,3.26),(3.75,3.191),(3.75,2.689),(.227,2.536),(-.315,2.03),(-1.168,1.99),(-1.168,2.515),(-2.141,2.477),(-2.31,2.035),(-2.884,2.0),(-3.155,2.323),(-6.532,2.199)],black,left,.042)
panel('Rail | return',1.71,1.849,[(-6.613,2.67),(-6.545,2.991),(3.585,3.388),(3.698,3.33),(3.689,3.069)],metal,left,.026)
line('Rail | runout',[(1.85,-6.458,2.979),(1.85,3.562,3.379)],.009,rim,left)
rivet(1,1.668,-1.615,2.135,.273,'hole')
for y,z,x,rad,style in [(4.119,2.24,1.5,.313,'domed'),(-6.732,1.831,1.573,.281,'domed'),(-3.133,1.921,1.56,.234,'flat'),(.143,1.553,1.522,.225,'flat'),(5.969,1.496,1.28,.22,'domed'),(6.461,3.979,1.28,.245,'domed'),(6.149,2.654,1.28,.402,'hole'),(-16.552,2.387,1.28,.272,'domed'),(-17.688,2.311,1.28,.282,'domed'),(-12.164,2.576,1.28,.22,'domed')]:
 rivet(1,x,y,z,rad,style)
letterdark=coat('Impression',(.005,.0055,.007),.4,.585,.14,.09)
def engr(txt,x,y,z,size,angle=0):
 mark(txt,(x+.0028,y,z-.012),size,rim,left,1,False,angle)
 mark(txt,(x+.007,y,z),size,letterdark,left,1,False,angle)
engr('САЙГА-12К',1.448,-14.994,3.878,.565)
engr('12 / 76',1.28,-14.287,2.46,.325)
engr('00 4 7 1 7',1.381,-13.921,5.298,.387)
engr('MADE  IN  RUSSIA   BY   IZHMASH',1.28,-2.992,3.943,.354,.013)
engr('2010',1.28,-9.049,2.243,.352)
engr('18,3',1.28,-10.108,3.066,.267)
engr('ПРОБА',1.28,-9.134,3.858,.197)
def proof(y,z,r,num):
 pts=[(1.285,y+r*cos(tau*i/num+pi/2),z+r*sin(tau*i/num+pi/2))for i in range(num)]
 line('Stamped seal',pts,.012,letterdark,left,True)
proof(-10.925,2.343,.303,33);proof(-8.369,3.049,.37,24);proof(-10.524,3.879,.334,3)
engr('РС',1.28,-10.925,2.348,.211);engr('И',1.28,-8.359,3.04,.374)
for s in [-1,1]:
 x=.08+s*1.31
 rivet(s,x,-17.684,5.812,.289,'flush',hull)

# Sculpted fore-end with a depressed, cross-cut grip field. No floating applique.
forekeys=[(18.565,1.35,6.76,1.316),(18.601,1.312,6.838,1.363),(18.75,1.271,6.937,1.39),(19.,1.204,6.957,1.393),(19.48,1.103,6.937,1.393),(20.,1.075,6.919,1.393),(21.,1.075,6.854,1.393),(22.6,1.075,6.765,1.393),(23.6,1.075,6.684,1.393),(24.06,1.075,6.652,1.393)]
forekeys+=[(i,1.075,6.645,1.393)for i in np.linspace(24.16,36.5,73)]
forekeys+=[(37.2,1.091,6.692,1.393),(38.1,1.129,6.811,1.389),(39.,1.21,6.87,1.371),(39.7,1.421,6.708,1.33),(40.29,1.91,6.359,1.306),(40.82,2.496,5.728,1.258),(41.,2.729,5.36,1.214),(41.07,2.854,5.155,1.104)]
def frontrow(l,z1,z2,xr,off=0):
 row=[]
 for t in np.arange(184)*tau/184:
  xx,zz=oval(t,.537)
  z=z1+(z2-z1)*(.5+.5*zz)
  u=l-30.26;v=z-3.656
  gap=sdist(u,v,6.192,1.168,1.133)
  shape=.183*(1.-ease(gap,-.094,.031))+.042*(1.-ease(abs(gap-.015),0,.092))
  shoulder=.161*ease(z,4.91,6.668)*ease(l,18.69,23.)*(1.-ease(l,37.,40.55))
  toe=.025*ease(l,19,22)*(1-ease(l,38,40))*(1-ease(abs(z-2.01),0,.55))
  row.append((.08+xx*(xr+off-shape-shoulder-toe),-l,z+off*zz))
 return row
loft('Handguard | smooth die with recessed flanks',[frontrow(*p)for p in smoothkeys(forekeys,6)],shell,front)
def diamond(name,loc,span,size,c,rise,grid,baseMat=teeth):
 vs=[];fs=[];mi=[]
 for i in range(-grid[0],grid[0]+1):
  for j in range(-grid[1],grid[1]+1):
   u=(i+.5*(j%2))*size[0];v=j*size[1]/2
   if not span(u,v):continue
   start=len(vs)
   for width,depth in [(1.,0.),(.83,rise*.25),(.214,rise)]:
    a=size[0]*width*.496;h=size[1]*width*.496
    for du,dv in [(-a,0),(0,h),(a,0),(0,-h)]:vs.append(loc(u+du,v+dv,depth))
   for p in [start,start+4]:
    for k in range(4):
     q=(k+1)%4
     fs.append((p+k,p+q,p+q+4,p+k+4));mi.append(0 if p==start else 1)
   fs.extend([(start+8,start+9,start+10,start+11),(start+3,start+2,start+1,start)]);mi.extend([1,0])
 return mesh(name,vs,fs,[inset,baseMat],c,False,0,mi)
def frame(name,loc,wh,r,levels,m,c):
 rows=[]
 for inset0,d in levels:
  xx=wh[0]-inset0;yy=wh[1]-inset0;rr=max(.012,r-inset0);row=[]
  for i in range(4):
   s=1 if i in (0,3)else -1;sy=1 if i<2 else -1
   for t in np.linspace(i*pi/2,(i+1)*pi/2,16):
    row.append(loc((xx-rr)*s+rr*cos(t),(yy-rr)*sy+rr*sin(t),d))
  rows.append(row)
 return loft(name,rows,m,c,True,0)
for sign in [-1,1]:
 def surface(u,v,dep):return (.08+sign*(1.182+dep),-30.26-u,3.656+v)
 frame('Oval recessed surround',surface,(6.173,1.159),1.145,[(0,-.05),(.031,.1),(.055,.117),(.077,.114),(.095,.059),(.119,.042)],black,front)
 frame('Lowered stipple bed',surface,(6.036,1.019),1.012,[(0,-.054),(.01,.038),(.024,.070),(.045,.075)],inset,front)
 diamond('Fore-end | bias knurl',lambda u,v,h:surface(u+.28*v,v,.067+h),lambda u,v:sdist(u+.28*v,v,5.86,.886,.873)<-.01,(.37,.171),front,.083,(18,11))
 # Understated die codes, seam and flush fastening.
 rivet(sign,.08+sign*1.372,-19.722,3.784,.122,'flush',front)
 for l in (19.183,39.424):
  i=min(forekeys,key=lambda v:abs(v[0]-l));row=frontrow(l,i[1],i[2],i[3],.006)
  if l<21. and sign<0:line('Rear transition seam',row,.02,black,front,True)
# Front sling eyelet, stamped plate and reeded washer
pin('Fore-end screw',(.08,-37.45,1.087),2,.395,.117,metal,front,.031)
pin('Eye swivel',(.08,-37.45,.951),2,.214,.215,black,front,.046)
line('Sling retainer',[(-.14,-37.45,.82),(-.85,-37.45,.825),(-1.026,-37.432,.588),(-.801,-37.35,.256),(.91,-37.35,.256),(1.16,-37.43,.587),(.99,-37.45,.819),(.22,-37.45,.82)],.085,black,front,False,True)
# Dark barrel profile and fine finish on the end cap.
lathe('Barrel | eased profile',(.08,0,3.953),1,[(-59.337,.972),(-55.216,.981),(-54.7,1.034),(-52,1.056),(-43.21,1.077),(-42.95,1.088),(-42.714,1.111),(-41.,1.131),(-39.55,1.131)],blue,end,128,.021)
def collar(name,l0,l1,r,m,roll=.029,c=end,z=3.953):
 return pin(name,(.08,-(l0+l1)*.5,z),1,r,l1-l0,m,c,roll,112)
collar('Shoulder',40.36,41.642,1.235,black)
collar('Seat | radiused',41.603,42.137,1.224,metal)
collar('Light break',42.122,42.183,1.183,rim,.013)
collar('Shoulder | turned',42.181,42.711,1.124,black)
collar('End collar',54.512,55.019,1.259,metal)
collar('Relief',55.014,55.211,1.174,recess)
collar('Moulding',55.149,56.646,1.266,black)
for i in range(120):
 a=tau*i/120
 o=block('Straight knurl',(.08+1.264*cos(a),-55.904,3.953+1.264*sin(a)),(.047,1.217,.031),metal,end,.011)
 o.location=(.08+1.264*cos(a),-55.904,3.953+1.264*sin(a));o.data.transform(Matrix.Translation(-o.location));o.rotation_euler.y=-a
collar('End ring',56.602,56.736,1.277,plate,.023)
collar('Recess under rim',56.717,56.785,1.206,recess,.008)
lathe('Rolled nose',(.08,0,3.953),1,[(-56.757,1.209),(-56.798,1.241),(-59.235,1.241),(-59.346,1.222),(-59.422,1.134),(-59.422,.963),(-59.371,.91),(-59.101,.91)],(black,metal,rim),end,120,.015,False,lambda j,k:2 if j in [3,5] else 0 if j==6 else 1)
collar('Black end',59.322,59.327,.982,recess,.001)
# Narrow sporting rib with cutaways and a bead. Viewmodel sight line stays unchanged.
lathe('Upper cover | tapered tube',(.08,0,6.656),1,[(-40.354,.015),(-40.349,.81),(-40.281,1.088),(-40.056,1.23),(-39.78,1.324),(-38.17,1.369),(-37.734,1.346),(-37.411,1.239),(-37.167,1.187),(-22.667,1.185),(-21.319,1.207),(-21.,1.287),(-20.63,1.352),(-17.976,1.373),(-17.216,1.278),(-16.359,1.265)],blue,front,109,.029)
for j,r in [(16.673,1.365),(16.804,1.42),(17.862,1.434),(21.074,1.303),(37.373,1.249),(39.881,1.356)]:
 collar('Rolled bands',j,j+.092,r,black,.023,front,6.656)
panel('Rib ramp',-.609,.769,[(-19.588,7.382),(-19.512,8.144),(-18.37,8.793),(-16.54,8.793),(-16.238,8.452),(-16.16,7.533)],black,front,.055)
for s in [-1,1]:
 pin('Rib seat',(.08+s*.714,-17.359,7.87),0,.217,.095,metal,front,.024)
for y in [21.2,26.016,30.83,35.645,39.25]:
 panel('Rib bridge',-.345,.505,[(-y-.972,7.744),(-y-.858,8.01),(-y-.508,8.44),(-y+.526,8.44),(-y+.902,7.93),(-y+.914,7.737)],plate,front,.035)
block('Rib | tapered edges',(.08,-28.341,8.55),(1.088,23.237,.37),black,front,.071)
for s in [-1,1]:
 block('Matte track edge',(.08+s*.503,-28.36,8.741),(.078,23.094,.092),plate,front,.021)
for j in range(145):
 block('Matte rib',(.08,-18.564-j*.141,8.733),(.867,.094,.055),metal,front,.023)
pin('Bead seat',(.08,-39.622,8.774),2,.31,.121,metal,front,.022)
pin('Blade',(.08,-39.622,8.951),2,.134,.324,black,front,.036)
pin('Bead face',(.08,-39.496,9.022),1,.063,.026,ink,front,.01)
block('Rear base',(.08,-17.483,8.81),(1.624,1.188,.298),metal,front,.054)
for s in [-1,1]:
 block('Notch',(.08+s*.484,-17.396,9.129),(.558,.679,.545),black,front,.045)
 for i in range(6):block('Anti-glare cut',(.08+s*.485,-17.05,8.986+.066*i),(.443,.022,.018),plate,front,.006)
 rivet(s,.08+s*.817,-17.517,8.798,.138,'slot',front)

# Shaped buttstock with two different moulds and a separate, dovetailed heel.
def stockrow(y,lo,hi,w):
 path=[]
 for a in np.arange(164)*tau/164:
  x,z=oval(a,.524)
  z=lo+(.5+.5*z)*(hi-lo)
  shift=y-19.22
  if x<0:gap=sdist(shift,z-(1.482-.122*shift),7.26,.527,.469);depth=.231
  else:gap=sdist(shift+1.16,z-(1.651-.129*shift),8.219,.964+.047*shift,.228);depth=.235
  carved=depth*(1-ease(gap,-.228,.032))+.016*exp(-(gap/.034)**2)
  cheek=.082*ease(y,12,18)*ease(z,1,2.39)
  path.append((.08+x*(w+cheek-carved),y,z))
 return path
ks=[(7.872,.596,4.38,1.047),(8.058,.487,4.506,1.143),(8.9,.445,4.476,1.178),(9.63,.383,4.435,1.18),(11.,.194,4.162,1.119),(13.7,-.302,3.829,1.053),(14.26,-.411,3.795,1.04),(15.146,-.704,3.934,1.068),(16.356,-1.07,4.345,1.129),(17.,-1.261,4.41,1.139),(19.,-1.93,4.451,1.146),(21.9,-2.93,4.538,1.175),(24.,-3.655,4.589,1.215),(27.,-4.689,4.71,1.248),(28.,-4.981,4.763,1.26),(29.893,-5.007,4.784,1.26),(30.056,-4.952,4.732,1.236)]
loft('Buttstock | dished cheek',[stockrow(*p)for p in smoothkeys(ks,19)],resin,furn)
def stockcap(name,rows,mat):
 return loft(name,[[(.08+step(cos(t),.51)*w,y,z+step(sin(t),.51)*h)for t in np.arange(100)*tau/100]for y,w,h,z in rows],mat,furn)
stockcap('Buttstock | spacer',[(29.926,1.24,4.818,-.111),(29.975,1.261,4.875,-.111),(30.067,1.275,4.879,-.111),(30.117,1.225,4.834,-.111)],black)
stockcap('Rubber heel',[(30.072,1.223,4.793,-.111),(30.125,1.269,4.871,-.111),(30.2,1.291,4.873,-.111),(30.807,1.312,4.791,-.115),(30.981,1.267,4.71,-.117),(31.071,1.186,4.625,-.119),(31.086,.947,4.437,-.118)],rubber)
for i in range(29):
 z=-4.21+.291*i
 w=1.282*(1.-(abs(z+.12)/4.796)**3.93)**.257
 for s in [-1,1]:
  x=.08+s*w
  block('Shoulder pad | radial mould',(x,30.746,z),(.069,.479,.122),inset,furn,.031)
 block('Heel | traction ridge',(.08,31.035,z),(w*1.743,.142,.124),inset,furn,.047)
for z in (2.871,-3.1):
 pin('Cap well',(.08,31.121,z),1,.244,.019,recess,furn,.006)
 pin('Fastener',(.08,31.137,z),1,.119,.034,metal,furn,.008)
stockcap('Buttstock | dark seal',[(7.86,1.127,1.976,2.501),(8.04,1.16,2.086,2.51),(8.212,1.193,2.099,2.5),(8.27,1.15,2.028,2.5)],black)
# Three rolled external hinge knuckles on the left.
for z,h in [(1.179,1.003),(2.518,1.602),(3.902,1.078)]:
 pin('Knuckle',(1.261,7.99,z),2,.364,h,metal,furn,.052)
pin('Hinge cap',(1.261,7.99,4.446),2,.293,.134,black,furn,.035)
for z in [1.745,3.36]:pin('Burnish band',(1.261,7.99,z),2,.321,.115,rim,furn,.022)
rivet(1,1.266,9.38,2.557,.431,'hole',furn)

# Slim swivel and dark wire loop, seated at the stock neck.
rivet(-1,-1.095,9.59,2.09,.454,'hole',furn)
pin('Sling swivel',(-1.287,9.591,2.133),2,.174,1.031,metal,furn,.051)
line('Swivel loop',[(-1.376,9.459,2.489),(-1.527,9.113,3.424),(-1.466,8.535,3.636),(-1.439,8.393,2.09),(-1.468,8.533,.903),(-1.476,8.951,.904),(-1.443,9.522,1.687)],.099,black,furn,False,True)
# Rear handgrip. Two-sided, recessed lozenges integrated into the mould.
gr=[(-9.22,3.972,4.448,.334),(-9.167,3.838,4.94,.606),(-8.91,3.59,6.887,.99),(-8.723,3.532,7.451,1.08),(-8.49,3.448,7.638,1.126),(-8.201,3.483,7.569,1.104),(-7.858,3.63,7.526,1.04),(-7.259,3.591,7.448,1.036),(-6.23,3.328,7.221,1.036),(-5.,2.966,6.794,1.036),(-3.,2.326,6.117,1.036),(-2.,1.89,5.842,1.036),(-1.543,1.249,5.803,1.04),(-1.234,.972,5.857,1.045),(-.582,.946,6.219,1.064),(-.329,.91,6.34,1.113),(.356,.872,6.492,1.133),(.526,.894,6.466,1.108),(.651,1.,6.393,1.033)]
def griprow(z,y1,y2,w):
 row=[]
 for a in np.arange(104)*tau/104:
  x,t=oval(a,.57)
  y=y1+(y2-y1)*(.5+.5*t)
  v=z+5.076;u=y-4.952+.304*v
  gap=sdist(u,v,1.224,2.749,.17)
  row.append((.08+x*(w-.056*(1-ease(gap,-.033,.048))),y,z))
 return row
loft('Pistol grip | rolled palm swell',[griprow(*r) for r in smoothkeys(gr,12)],resin,furn)
for s in [-1,1]:
 def gripplane(u,v,z):return (.08+s*(.981-.064*(u/1.16)**4+z),4.952+u-.304*v,v-5.076)
 frame('Grip | mould boundary',gripplane,(1.231,2.746),.166,[(0,-.124),(.025,.076),(.063,.081),(.097,.035),(.118,.024)],inset,furn)
 diamond('Pistol grip | fine lozenges',lambda u,v,h:gripplane(u,v,.044+h),lambda u,v:abs(u)<.987 and abs(v)<2.53,(.227,.24),furn,.065,(10,22))
 mark('2 / 1',(.08+s*1.043,4.061,-1.224),.331,logo,furn,s,False,s*.044)
# Moulded capacity medallion on the same high-resolution box as V7.
for s in (-1,1):
 x=.08+s*1.006
 mark('12', (x,-14.377,-1.34),.343,inset,trim,s,True)


# Restore the small, dark shape changes visible in close views.
# Raised steel return around rear, cover tabs and polished hinge pin edges.
block('Rear lip',(.08,7.68,4.829),(2.38,.314,.183),black,hull,.055)
for s in [-1,1]:
 x=.08+s*1.27
 panel('Fold at back',x-s*.245,x+s*.007,[(7.10,4.708),(7.56,4.654),(7.815,4.881),(7.815,5.35),(7.54,5.353),(7.51,4.933)],blue,hull,.035)
 rivet(s,x,7.596,5.098,.095,'flush',hull)
 # Triangular shoulder and round captive pin on the old magazine catch.
 panel('Lower folded tab',.08+s*.389,.08+s*.773,[(-6.89,1.105),(-6.678,.172),(-6.403,-.008),(-5.472,-.047),(-5.115,.241),(-5.08,.968)],metal,hull,.046)
 rivet(s,.08+s*.774,-5.84,.482,.241,'hole',hull)
 panel('Rib side stamp',.08+s*.723,.08+s*.748,[(-18.178,7.845),(-18.212,8.422),(-17.902,8.672),(-16.901,8.672),(-16.766,8.539),(-16.766,7.915)],plate,front,.007)
 rivet(s,.08+s*.749,-17.377,8.383,.206,'slot',front)
 # Return polish along the folded rib and the bottom of the receiver.
 line('Barrel shroud highlight',[(.08+s*.521,-38.112,8.775),(.08+s*.521,-20.167,8.775)],.0079,rim,front)
 line('Lower seam',[(.08+1.196*s,-15.615,1.589),(.08+s*1.196,-9.51,1.257)],.022,metal,hull)
pin('Slotted stock catch',(1.277,9.38,2.557),0,.357,.085,black,furn,.027)
rivet(1,1.322,9.38,2.557,.315,'slot',furn)
# Coaxial turned lip around the front cap. Cylindrical pins and checkered rear pad.
collar('Front ring | light line',58.759,58.808,1.25,metal,.011)
collar('Front ring | fine return',58.821,58.947,1.251,black,.026)
# Low-relief detail on the release face.
panel('Paddle | dark lip',-.373,.533,[(-7.421,-1.821),(-7.372,-2.032),(-7.149,-2.069),(-7.024,-2.034),(-7.011,-1.332),(-7.389,-1.285)],black,hull,.047)
for j in range(5):
 block('Paddle texture',(.08,-7.014,-1.908+.118*j),(.794,.079,.053),metal,hull,.018)
for s in (-1,1):
 h=.08+s*1.20
 for i,j in [(4.711,1.386),(5.052,3.421)]:
  if s==-1 and i>5.:continue
  rivet(s,h,i,j,.108,'flush',hull)
 # Small moulded proof stamp on the high part at the toe of the magazine.
 x=.08+1.003*s
 for j in [-1,0,1]:
  v=-2.009+j*.094
  line('Mould seal',[(x,-15.103,v),(x,-14.735,v+.079)],.017,teeth,trim)
# Brush wear is kept on real contact edges instead of distributed uniformly.
for s in [-1,1]:
 for j in range(82):
  y=rng.uniform(-16.27,5.54)
  if s<0 and -.31<y<.26:continue
  z=(6.646 if y<0 and s<0 else 4.738)
  if s>0:z=4.784
  if s>0 and y<-11.6:continue
  x=.08+s*1.272
  if z<5.:x=.08+s*1.304
  if z>6.6:x=.08+s*1.265
  length=rng.uniform(.028,.221)
  z+=rng.uniform(-.008,.008)
  line('Dry edge',[(x,y,z),(x,y+length*.45,z+.002),(x,y+length,z-.002)],rng.uniform(.003,.008),rim,hull)
 # Longitudinal finish variations on the high portions of the crown.
 for j in range(72):
  y=rng.uniform(-16.5,4.85);ang=rng.choice([.55,.721,1.08,1.258])+rng.gauss(0,.115)
  x=.08+s*1.272*cos(ang);z=6.437+(8.102-6.437)*sin(ang)
  z+=.039*(1-ease(cos(ang),.635,.75))+.027*exp(-((cos(ang)-.77)/.045)**2)
  if s<0 and y<-.11:z+=max(0.,min(1.,(cos(ang)-.45)*2))*(6.608+.083-6.437)*(1-sin(ang))
  length=.013+.286*rng.random()**2
  line('Rubbed steel',[(x,y,z),(x,y+length*.61,z+rng.uniform(-.007,.006)),(x,y+length,z-.001)],rng.uniform(.002,.0069),rim if j%5 else plate,hull)
# Paired moulding lines and the tail hardware at the side of the stock.
for s in [1,-1]:
 rivet(s,.08+1.246*s,28.856,-2.37,.176,'hole',furn)
 row=stockrow(29.764,-5.002,4.773,1.266)
 if s==1:line('Buttstock | inset heel joint',row,.019,black,furn,True)
rivet(1,1.118,24.655,.68,.131,'flush',furn)

# Project arm meshes, deformed offline by the approved AKM_R2 samples.
def hands():
 before=set(b.data.objects)
 b.ops.import_scene.fbx(filepath=str(A/'Game07/V9.fbx'),use_anim=False,use_custom_normals=False,ignore_leaf_bones=True,use_image_search=False)
 deps=[o for o in b.data.objects if o not in before]
 donor=next(o for o in deps if o.type=='MESH' and o.data.shape_keys)
 me=donor.data
 ids=sorted({v for f in me.polygons if f.material_index in [4,5] for v in f.vertices})
 table={v:i for i,v in enumerate(ids)}
 ref=np.array([tuple(me.vertices[k].co)for k in ids])
 faces=[];uv=[]
 for p in me.polygons:
  if p.material_index not in [4,5]:continue
  faces.append([table[i]for i in p.vertices])
  uv.extend([tuple(me.uv_layers[0].data[i].uv)for i in p.loop_indices])
 weights={}
 for k,i in enumerate(ids):
  for entry in me.vertices[i].groups:
   key=donor.vertex_groups[entry.group].name
   if entry.weight>0:weights.setdefault(key,[]).append((k,entry.weight))
 skin=b.data.materials.new('V9 | Review hands');skin.use_nodes=True
 tree=skin.node_tree;nd=tree.nodes;bs=nd['Principled BSDF']
 def image(name):
  t=nd.new('ShaderNodeTexImage');t.image=b.data.images.load(str(P/'SourceAssets/BareSkinV9M4_20261017/Textures'/('T_M4SkinV9_'+name+'.png')),check_existing=True)
  if name!='Colour':t.image.colorspace_settings.name='Non-Color'
  return t.outputs[0]
 def split(s):
  n=nd.new('ShaderNodeSeparateColor');tree.links.new(s,n.inputs[0]);return n.outputs
 tone=nd.new('ShaderNodeMixRGB');tone.blend_type='MULTIPLY';tone.inputs[0].default_value=1.;tone.inputs[2].default_value=(.77,.67,.60,1.)
 tree.links.new(image('Colour'),tone.inputs[1]);tree.links.new(tone.outputs[0],bs.inputs['Base Color'])
 tree.links.new(split(image('Masks'))[1],bs.inputs['Roughness'])
 nc=split(image('Normal'));green=nd.new('ShaderNodeMath');green.operation='SUBTRACT';green.inputs[0].default_value=1.;tree.links.new(nc[1],green.inputs[1])
 comb=nd.new('ShaderNodeCombineColor')
 for i,res in enumerate((nc[0],green.outputs[0],nc[2])):tree.links.new(res,comb.inputs[i])
 normal=nd.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.66
 tree.links.new(comb.outputs[0],normal.inputs['Color']);tree.links.new(normal.outputs['Normal'],bs.inputs['Normal'])
 bs.inputs['Subsurface Weight'].default_value=.22;bs.inputs['Subsurface Radius'].default_value=(.29,.106,.063);bs.inputs['Specular IOR Level'].default_value=.325
 meshes={}
 for name in ['idle0','inspect126','inspect396']:
  matrices=np.load(W/(name+'.npz'));arr=np.zeros_like(ref)
  for bn,inf in weights.items():
   mat=matrices[bn];ii,w=zip(*inf);ii=np.array(ii)
   arr[ii]+=(ref[ii]@mat[:3,:3].T+mat[:3,3])*np.asarray(w)[:,None]
  ob=mesh('V9 | '+name,arr,faces,skin,view)
  layer=ob.data.uv_layers.new(name='V9_UV0');layer.data.foreach_set('uv',np.array(uv,dtype=np.float32).ravel())
  # Weld the FBX seam after assigning per-corner V9 UVs.
  bm=bmesh.new();bm.from_mesh(ob.data)
  bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00062)
  bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(ob.data);bm.free();ob.data.update()
  md=ob.modifiers.new('Skin continuity','SUBSURF');md.levels=1;md.render_levels=1
  meshes[name]=ob;ob.hide_render=True;ob.hide_set(True)
 for ob in deps:b.data.objects.remove(ob,do_unlink=True)
 return meshes
arms=hands()

# Matched lighting for the two full sides, then an independent viewmodel environment.
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.39
sc.render.engine='CYCLES';sc.render.film_transparent=False
prefs=b.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for device in prefs.devices:device.use=device.type=='OPTIX'
sc.cycles.device='GPU' if any(q.use for q in prefs.devices) else 'CPU'
sc.cycles.max_bounces=6;sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=3
sc.cycles.samples=10 if tiny else 36;sc.cycles.use_denoising=True
sc.cycles.adaptive_threshold=.032 if tiny else .012
sc.render.use_persistent_data=True;sc.render.use_border=False;sc.render.use_crop_to_border=False
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_depth='8';sc.render.filter_size=1.00
sc.render.use_simplify=False
def environment(label,f,power):
 world=b.data.worlds.new(label);world.use_nodes=True
 tree=world.node_tree;nodes=tree.nodes
 path=Path(b.utils.system_resource("DATAFILES"))/"studiolights/world"/(f+'.exr')
 a=nodes.new('ShaderNodeTexEnvironment');a.image=b.data.images.load(str(path),check_existing=True)
 tree.links.new(a.outputs[0],nodes['Background'].inputs[0]);nodes['Background'].inputs[1].default_value=power
 return world
indoor=environment('08 | Product studio','studio',.219);outdoor=environment('08 | First person','forest',.465)
outdoor.use_fake_user=True
# Keep the horizon stationary while the gun turns in hand.
nt=outdoor.node_tree
env=next(n for n in nt.nodes if n.type=='TEX_ENVIRONMENT')
rotate=nt.nodes.new('ShaderNodeVectorRotate');rotate.rotation_type='EULER_XYZ'
tc=nt.nodes.new('ShaderNodeTexCoord')
nt.links.new(tc.outputs['Generated'],rotate.inputs[0])
nt.links.new(rotate.outputs[0],env.inputs[0])
def area(name,p,target,power,tint,w,h):
 d=b.data.lights.new(name,'AREA');d.shape='RECTANGLE';d.energy=power;d.color=tint;d.size=w;d.size_y=h
 obj=b.data.objects.new(name,d);studio.objects.link(obj);obj.location=p;obj.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler();return obj
softbox=[area('North strip',(25,8,39),(0,-11,1),53800,(.823,.911,1.),52,16),
 area('Counter light',(11,-48,28),(0,-7,0),27300,(1.,.864,.68),18,4),
 area('Long edge',(13,-25,-31),(0,-11,0),15300,(.646,.814,1.),37,7),
 area('Front book',(48,34,11),(0,-6,2),17900,(1.,.951,.88),25,15),
 area('Grazing fill',(48,-11,5),(0,-15,3),4300,(.94,.95,1.),22,10),
 area('Broad edge behind muzzle',(26,-39,-7),(0,-6,1),6600,(.928,.85,.79),14,6),
 area('Raking strip',(15,44,-12),(0,2,0),9410,(1.,.86,.675),22,5)]
envlights=[area('Inspection fill',(-24,7,11),(0,-6,2),7300,(.794,.867,1.),16,13),
 area('Sun through canopy',(-22,-42,60),(0,-10,1),66000,(1.,.818,.577),26,15),
 area('Skylight',(36,17,19),(0,-12,2),28700,(.672,.831,1.),25,23),
 area('Highlight near thumb',(14.,-4.,27.),(0,-6,2),4400,(.92,.91,.79),11,3),
 area('Return at grip',(26,-51,5),(0,-14,4),13300,(.95,.872,.728),22,6)]
# Woven field mat. All double-sided frames use the same layout, flipped about the item.
canvas=coat('Woven loden case',(.077,.073,.057),0,.799,.48,0.,(1.,.86,1.),True)
tape=coat('Binding',(.056,.054,.041),0,.718,.395,0.,(1.,1.,.66),True)
thread=coat('Wax thread',(.182,.155,.112),0,.674,.23,.013)
def blankwall():
 return block('Canvas',(0,-9,0),(.59,160,118),canvas,studio,.241)
back=blankwall()
belts=[]
for i in (-47,22.3):
 o=block('Webbing',(0,i,0),(.18,4.6,101),tape,studio,.071);o.location=(0,i,0);o.data.transform(Matrix.Translation(-o.location));o.rotation_euler.x=.22;belts.append(o)
 for y in [-2.09,2.09]:
  for j in range(-58,58):
   z=.446*j
   o=block('Linen',(0,i+y*cos(.22)-z*sin(.22),y*sin(.22)+z*cos(.22)),(.051,.038,.283),thread,studio,.016)
   o.location=(0,i+y*cos(.22)-z*sin(.22),y*sin(.22)+z*cos(.22));o.data.transform(Matrix.Translation(-o.location));o.rotation_euler.x=.22;belts.append(o)
def camera(name,pt,look,up,lens,focus,stop):
 obj=b.data.objects.new(name,b.data.cameras.new(name));studio.objects.link(obj)
 cd=obj.data;cd.lens=lens;cd.sensor_width=36.;cd.clip_start=.088;cd.clip_end=1500.
 cd.dof.use_dof=True;cd.dof.focus_distance=focus;cd.dof.aperture_fstop=stop;cd.dof.aperture_blades=9
 obj.location=pt;z=-(Vector(look)-Vector(pt)).normalized();x=Vector(up).cross(z).normalized();y=z.cross(x)
 obj.rotation_euler=Matrix((x,y,z)).transposed().to_euler()
 return obj
cams={}
for s,name in [(1,'Left'),(-1,'Right')]:
 cams[name]=camera(name,(s*153,-12.4,17.6),(0,-14.09,-4.17),(0,0,1),54.5,154.32,.21)
def pov(name,pose,lens,target,stop):
 data=np.load(W/(pose+'.npz'));eye=Vector(data['eye']);goal=Vector(target)
 cams[name]=camera(name,eye,goal,Vector(data['up']).lerp(Vector((0,0,1)),.36 if name=='Inspect' else .125 if name=='Return' else .0),lens,(eye-goal).length,stop)
pov('Idle','idle0',23.,(1.,-7.7,5.01),.224)
pov('Inspect','inspect126',30.,(.08,-5.47,4.97),.233)
pov('Return','inspect396',32.,(.08,-4.25,5.63),.198)
cams['Foreend']=camera('Fore-end detail',(-30.,-22.,22.),(0,-29.88,5.14),(0,0,1),46.,35.54,.164)
cams['Detail']=camera('Detail',(40.,4.45,13.93),(0,-3.907,2.892),(0,0,1),47.,41.86,.185)
cams['ReverseDetail']=camera('ReverseDetail',(-40.,.435,14.75),(0,-3.92,3.123),(0,0,1),46.,41.53,.164)
def show(ob,ok):
 ob.hide_set(not ok);ob.hide_render=not ok
def setview(name):
 sc.camera=cams[name];fps=name in ('Idle','Inspect','Return')
 s=1 if name in ('Left','Detail')else -1
 for o in softbox:
  o.location.x=abs(o.location.x)*s
  o.rotation_euler=(Vector((0,-12,2))-o.location).to_track_quat('-Z','Y').to_euler()
  show(o,not fps)
 for o in envlights:show(o,fps)
 back.location.x=-s*2.369;show(back,not fps)
 for o in belts:
  o.location.x=-s*(1.985 if o.name.startswith('Webbing') else 1.884);show(o,not fps)
 for k,o in arms.items():show(o,k=={'Idle':'idle0','Inspect':'inspect126','Return':'inspect396'}.get(name))
 sc.world=outdoor if fps else indoor
 if fps:
  correct=Matrix.Rotation(1.12,3,'Z')@cams['Idle'].rotation_euler.to_matrix()@cams[name].rotation_euler.to_matrix().transposed()
  rotate.inputs['Rotation'].default_value=correct.to_euler()
 sc.view_settings.exposure=.116 if fps else .18
 sc.render.resolution_x,sc.render.resolution_y=(3840,1512)if name in ('Left','Right')else (2880,1620)
 sc.render.resolution_percentage=42 if tiny else 100
 sc.render.filepath=str((W if tiny else rev)/('S12K_'+name+'08.png'))
 b.context.view_layer.update()
def render(name):
 setview(name);print('SHOT',name,flush=True)
 b.ops.render.render(write_still=True)
if not tiny:
 sc['Review']='Blender visual model. S12K V8. Independent meshes and pose snapshots; use the gallery for the production shots.'
 sc['Camera_Sources']='Viewmodel basis in WPN_root space. Base AKM_R2 V9, no accessories. Idle 0, inspect 126 and 396 at 120 Hz. Review lens.'
 sc['Unit_note']='Authored in Blender scene units inherited from Photo07.'
 # Save a clean modelling workspace centred on the item.
 for ob in list(b.context.selected_objects):ob.select_set(False)
 b.context.view_layer.objects.active=receiver
 setview('Left');b.ops.file.pack_all()
 for screen in b.data.screens:
  for a in screen.areas:
   if a.type=='VIEW_3D':
    a.spaces.active.region_3d.view_perspective='CAMERA'
    a.spaces.active.overlay.show_overlays=False
 b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo08.blend'),compress=True)
for k in args:
 if k in cams:render(k)
