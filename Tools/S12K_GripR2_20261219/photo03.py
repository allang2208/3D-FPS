"""S12K editorial model, third study. Rebuild the fore-end relief and curved magazine pad.
Work on the Photo02 authoring scene without changing the shipped mesh or animation."""
import bpy as b,bmesh,os,math,sys,random
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos,sqrt,exp
T=Path(__file__).resolve().parent
F=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/T.name;V=F.parent/'ArtReviews'/T.name
W=T.parents[1]/'Work'/T.name/'Photo03'
dest=A/'Photo03';review=V/'Photo03'
for p in (W,dest,review):p.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(A/'Photo02'/'S12K_Photo02.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;obj=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.cycles.device='GPU';prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
if not any(d.use for d in prefs.devices):sc.cycles.device='CPU'
random.seed(2518)
proof='--proof' in sys.argv
sc.cycles.samples=10 if proof else 68
sc.cycles.adaptive_threshold=.014 if proof else .008
sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.render.use_file_extension=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_depth='8'
sc.render.filter_size=1.03
sc.render.film_transparent=False
# Retain the V2 stock and receiver finish. Isolate the granular mould response of the handguard.
handguard=obj.data.materials[8].copy()
handguard.name='S12 | fine shell'
for n in handguard.node_tree.nodes:
 if n.type=='BUMP':n.inputs['Strength'].default_value*=.78
obj.data.materials[8]=handguard
parts={}
for key in ('Fore-end','Magazine'):
 c=b.data.collections.new('03  |  '+key+'  |  moulded relief');sc.collection.children.link(c);parts[key]=c
# Retire only the old disconnected trim islands in this copy. The parent shell and material slots stay intact.
bm=bmesh.new();bm.from_mesh(obj.data);bm.verts.ensure_lookup_table()
seen=set();cut=[]
for v in bm.verts:
 if v in seen:continue
 if not any(f.material_index in {8,10} for f in v.link_faces):continue
 stack=[v];seen.add(v);mesh=[]
 while stack:
  a=stack.pop();mesh.append(a)
  for e in a.link_edges:
   z=e.other_vert(a)
   if z not in seen:stack.append(z);seen.add(z)
 mids={f.material_index for a in mesh for f in a.link_faces}
 xmax=max(a.co.x for a in mesh);xmin=min(a.co.x for a in mesh)
 zmax=max(a.co.z for a in mesh);zmin=min(a.co.z for a in mesh)
 if xmin<-.5 and xmax>.5:continue
 if mids=={8} and zmin>2.7 and zmax<4.6 and len(mesh)<210:cut.extend(mesh)
 if mids=={10} and len(mesh)==96 and -.4<zmin<1.2:cut.extend(mesh)
 if mids=={10} and zmax<-1.9 and zmin>-12.1 and len(mesh)<500:cut.extend(mesh)
print('Trim vertices retired',len(cut))
bmesh.ops.delete(bm,geom=cut,context='VERTS');bm.to_mesh(obj.data);bm.free()
for item in list(sc.objects):
 if item.name.startswith('Inset shadow') or (item.type=='FONT' and item.data.body=='12 / 76'):
  item.hide_render=True;item.hide_set(True)
# Custom polymer: independent mould grain, burnished high points and low-sheen recesses.
def material(label,colour,rough,grain,rate,wash=.0):
 m=b.data.materials.new('S12 | '+label);m.use_nodes=True
 t=m.node_tree;nodes=t.nodes;bs=nodes['Principled BSDF'];link=t.links.new
 def node(name):return nodes.new('ShaderNode'+name)
 def put(n,k,v):
  if isinstance(v,b.types.NodeSocket):link(v,n.inputs[k])
  else:n.inputs[k].default_value=v
 def op(code,a,c,clip=False):
  n=node('Math');n.operation=code;put(n,0,a);put(n,1,c);n.use_clamp=clip;return n.outputs[0]
 def add(a,c):return op('ADD',a,c)
 def prod(a,c):return op('MULTIPLY',a,c)
 def mx(a,c,v):
  n=node('MixRGB');put(n,0,v);put(n,1,a);put(n,2,c);return n.outputs[0]
 def rgba(val):return tuple(colour[i]*val for i in range(3))+(1.,)
 tc=node('TexCoord').outputs['Object']
 def noise(f,k=3,r=.60):
  n=node('TexNoise');put(n,0,tc);n.inputs['Scale'].default_value=f;n.inputs['Detail'].default_value=k;n.inputs['Roughness'].default_value=r;return n.outputs[0]
 pores=noise(rate);small=noise(rate*2.86,2.8,.69);pebble=noise(6.7,3.1,.61);mottle=noise(.74,4.8,.69)
 sr=op('ADD',prod(mottle,3.7),-1.46,True)
 worn=prod(op('ADD',prod(add(pebble,pores),2.45),-2.37,True),wash)
 tone=mx(rgba(.63),rgba(1.43),sr)
 tone=mx(tone,rgba(1.56),prod(pebble,.29))
 finish=mx(tone,(.164,.147,.125,1),worn)
 put(bs,'Base Color',finish);put(bs,'Metallic',.016);put(bs,'Specular IOR Level',.342)
 put(bs,'Roughness',add(rough,add(prod(add(small,-.5),.45),add(prod(add(mottle,-.5),.22),prod(worn,-.47)))))
 bump=node('Bump');put(bump,'Strength',grain);put(bump,'Distance',.107)
 put(bump,'Height',add(prod(pores,.51),add(prod(small,.29),prod(pebble,.23))))
 put(bs,'Normal',bump.outputs[0])
 for i,x in enumerate(nodes):
  if x not in (bs,nodes['Material Output']):x.location=(-1650+(i//7)*245,700-i%7*286)
 return m
recess=material('Shadow inside channel',(.005,.0056,.0065),.64,.185,23,.003)
rim=material('Moulded graphite perimeter',(.013,.0145,.016),.479,.33,17,.031)
body=material('Glass-filled charcoal',(.021,.0225,.023),.477,.5,17,.031)
grip=material('Elastomer',(.016,.0175,.018),.543,.48,14,.017)
ridge=material('High surface',(.0163,.018,.019),.488,.427,16,.026)
wear=material('Satin edge',(.019,.0205,.021),.435,.37,21,.059)
check=material('Grain tops',(.017,.018,.018),.463,.346,21,.027)
chalk=material('Pressed marking',(.276,.253,.207),.52,.23,20,.012)
palette=[recess,rim,body,grip,ridge,wear,check, chalk]
# Contour loops have equal cardinality at every depth. Circular corners and rolling
# shoulders cast actual shadows across the smaller cut pattern.
def contour(cx,cy,w,h,rad,steps=7,splits=1):
 rad=min(rad,w*.499,h*.499)
 pts=[]
 for k in range(4):
  sx=1 if k in (0,3) else -1;sy=1 if k in (0,1) else -1
  x=cx+(w*.5-rad)*sx;y=cy+(h*.5-rad)*sy
  for j in range(steps+1):
   theta=(k+j/steps)*pi/2
   pts.append((x+rad*cos(theta),y+rad*sin(theta)))
  px,py=pts[-1]
  for j in range(1,splits):
   if k in (0,2):pts.append((px+j/splits*(w-2*rad)*(-sx),py))
   else:pts.append((px,py+j/splits*(h-2*rad)*(-sy)))
 return pts
class Press:
 def __init__(self,family,transform,side):
  self.family=family;self.transform=transform;self.side=side
  self.verts=[];self.faces=[];self.ids=[];self.smooth=[]
 def face(self,ids,m,smooth=False):
  self.faces.append(ids if self.side>0 else ids[::-1]);self.ids.append(m);self.smooth.append(smooth)
 def band(self,pts,material=0):
  prev=None
  for path,lift,mid,ss in pts:
   base=len(self.verts);n=len(path)
   self.verts.extend(self.transform(x,y,lift) for x,y in path)
   if prev is None:self.face(list(reversed(range(base,base+n))),material)
   else:
    for i in range(n):
     j=(i+1)%n
     self.face([prev+i,prev+j,base+j,base+i],mid,ss)
   prev=base
  self.face(list(range(base,base+n)),material)
 def rounded(self,cx,cy,w,h,r,levels,border_fill,slant=0,steps=6,splits=1):
  rings=[]
  for inset,lift,m in levels:
   path=contour(cx,cy,w-2*inset,h-2*inset,max(.009,r-inset),steps,splits)
   if slant:path=[(u+slant*(v-cy),v) for u,v in path]
   rings.append((path,lift,m,True))
  self.band(rings,border_fill)
 def lozenge(self,x,y,w,h,d,z,m=6):
  # Staggered, individually bevelled truncated peaks. Microscopic height variance
  # softens the highlight without introducing a noisy displacement silhouette.
  base=len(self.verts)
  grid=[(1,.0),(.916,.19),(.556,.84),(.425,1)]
  for k,(scale,v) in enumerate(grid):
   for x1,y1 in [(1,0),(0,1),(-1,0),(0,-1)]:
    self.verts.append(self.transform(x+w*scale*x1*.5,y+h*scale*y1*.5,z+v*d))
   if k:
    a=base+4*(k-1)
    for i in range(4):
     j=(i+1)%4;self.face([a+i,a+j,a+j+4,a+i+4],m if k>1 else 3,k==3)
  self.face([base+12,base+13,base+14,base+15],m)
  self.face([base+3,base+2,base+1,base],3)
 def commit(self,name):
  me=b.data.meshes.new(name);me.from_pydata(self.verts,[],self.faces);me.update()
  for m in palette:me.materials.append(m)
  me.polygons.foreach_set('material_index',self.ids);me.polygons.foreach_set('use_smooth',self.smooth)
  so=b.data.objects.new(name,me);parts[self.family].objects.link(so)
  return so

def dress(side):
 near=side==-1;tag=' / Camera side' if near else ' / Reverse'
 # The side inset of the original fore-end is a narrow stadium. Reuse its exact
 # centre in mesh space and keep the pattern inside the radiused boundary.
 def fore(u,v,lift):return (.08+side*(1.147+lift),-30.26-u,3.656+v)
 p=Press('Fore-end',fore,-side)
 p.rounded(0,0,12.116,2.138,1.055,[(0,-.081,0),(0,.054,0),(.018,.077,1),(.058,.094,1),(.094,.090,2),(.125,.052,1),(.166,.05,0)],0,steps=20,splits=6)
 p.rounded(0,0,11.797,1.798,.89,[(0,.046,0),(.016,.081,1),(.033,.089,3)],3,steps=18)
 p.commit('Fore-end | double recessed lip'+tag)
 # A low continuous stippled bed with narrow swept ribs. Both ends follow the original slot.
 for i in range(-6,7):
  center=i*.833
  end=abs(i)==6
  ht=1.52 if not end else 1.27
  width=.395 if not end else .36
  tilt=.47 if not end else .31
  p.rounded(center,0,width,ht,.185,[(0,.084,0),(.014,.11,1),(.037,.139,1),(.082,.173,4),(.113,.182,4),(.127,.182,4)],4,tilt,steps=8,splits=4)
 p.commit('Fore-end | low sweep ribs'+tag)
 p=Press('Fore-end',fore,-side)
 for i in range(-6,6):
  for j in range(-7,8):
   v=j*.093
   c=(i+.5)*.833
   for k in [-1,0,1]:
    if (k+j)%2==1:continue
    u=c+v*.47+k*.105
    if abs(u)>4.95 and abs(v)>.35:continue
    if min(abs(u-ii*.833-v*(.47 if abs(ii)!=6 else .31)) for ii in [i,i+1])<.28:continue
    p.lozenge(u,v,.191,.175,.053+random.uniform(-.004,.004),.085)
 p.commit('Fore-end | fine die checkering'+tag)
 # Blend the polymer neck into the main shell without the legacy flat strip overlap.
 def neck(u,v,lift):
  return (.08+side*(1.051+lift),-12.23-u+v*.192,v)
 p=Press('Magazine',neck,-side)
 p.rounded(0,.055,7.02,1.918,.143,[(0,-.161,1),(.015,-.027,1),(.07,.018,2),(.12,.022,2)],2,steps=8,splits=6)
 for j,y in enumerate((-.562,.065,.692)):
  p.rounded(0,y,6.657,.332,.146,[(0,.005,1),(.021,.061,1),(.067,.108,4),(.104,.134,2),(.125,.136,2)],2,steps=8,splits=7)
 p.commit('Magazine | rounded shoulder flutes'+tag)
 # Follow the existing curved detachable magazine as a continuous wrap.
 def magazine(u,v,lift):
  a=u/6.60+.5;t=v/9.54+.5
  depth=1.164+t*(10.64-1.99*a)
  y=9.372+depth*.182+.01135*depth*depth+6.79*a
  return (.08+side*(1.046+lift),-y,-depth)
 p=Press('Magazine',magazine,side)
 p.rounded(0,0,6.50,9.47,.556,[(0,-.18,0),(.008,-.017,0),(.023,.011,2),(.061,.036,2),(.109,.041,2),(.189,.041,2),(.221,.027,1),(.249,.018,1),(.289,.014,3)],3,steps=10,splits=23)
 p.rounded(0,-3.49,4.01,1.18,.225,[(0,.003,3),(.058,.032,2),(.112,.042,1),(.127,.045,2)],2,steps=9,splits=12)
 p.commit('Magazine | continuous curved emboss'+tag)
 p=Press('Magazine',magazine,side)
 # Low-profile horizontal reinforcing ribs, tapering ends and broad radiused shoulders.
 for idx in range(6):
  y=-2.52+idx*1.312
  w=5.704-.07*abs(idx-2)
  # Transverse ribs taper into the shell, without a discontinuity at the old centre seam.
  levels=[(0,.008,1),(.028,.039,1),(.059,.081,2),(.106,.118,2),(.145,.134,4),(.166,.137,4)]
  hoops=[]
  for inset,lift,mi in levels:
   path=contour(0,y,w-2*inset,.512-2*inset,.248-inset,10,20)
   # Gentle continuous crown through the middle of each land.
   path=[(x,v-.096*(1.-(x/(w*.5))**2))for x,v in path]
   hoops.append((path,lift,mi,True))
  p.band(hoops,4)
 for x in [-2.804,2.804]:
  p.rounded(x,-3.565,.129,1.129,.064,[(0,.005,0),(.024,.035,1),(.044,.04,2)],1,steps=6)
 p.commit('Magazine | swept ribs'+tag)
 p=Press('Magazine',magazine,side)
 for j in range(5):
  v0=-2.52+(j+.5)*1.312
  for i in range(-3,4):
   v=v0+i*.095
   for l in range(-12,13):
    u=(l+.5*(i%2))*.226
    if abs(u)>2.679:continue
    p.lozenge(u,v-.096*(1.-(u/2.83)**2),.219,.184,.056+random.uniform(-.005,.005),.009)
 # Wrapped shoulder fields either side of the stamp.
 for s in (-1,1):
  for i in range(-5,6):
   for j in range(3):
    u=s*(2.138+j*.19+.091*(i%2))
    p.lozenge(u,-3.567+i*.093,.163,.164,.044,.002)
 p.commit('Magazine | tactile diamond rows'+tag)
 if near:
  cu=b.data.curves.new('Magazine mark','FONT');cu.body='12 / 76';cu.size=.488;cu.extrude=.003;cu.align_y='CENTER';cu.align_x='CENTER';cu.space_character=1.24
  cu.font=b.data.fonts.get('Consolas Regular') or b.data.fonts.load('C:/Windows/Fonts/consola.ttf',check_existing=True)
  o=b.data.objects.new('Magazine | restrained calibre mark',cu);parts['Magazine'].objects.link(o)
  o.location=magazine(0,-3.49,.047);o.rotation_mode='QUATERNION';o.rotation_quaternion=(Matrix.Rotation(-.043,3,'X')@Matrix(((0,0,-1),(-1,0,0),(0,1,0)))).to_quaternion()
  cu.materials.append(chalk)
for flank in [-1,1]:dress(flank)

hero=sc.camera
def shot(name,center,ray,distance,twist,lens,fstop):
 o=hero.copy();o.data=hero.data.copy();o.name=name;sc.collection.objects.link(o)
 d=Vector(ray).normalized();o.location=Vector(center)+d*distance
 o.rotation_mode='QUATERNION'
 o.rotation_quaternion=d.to_track_quat('Z','Y')@Matrix.Rotation(twist,3,'Z').to_quaternion()
 o.data.lens=lens;o.data.dof.focus_distance=distance;o.data.dof.aperture_fstop=fstop
 return o
guard=shot('03 | Fore-end macro',(-1.17,-30.2,3.6),(-1.,.33,.46),48.,-.267,86.,.142)
mag=shot('03 | Magazine macro',(-1.061,-14.19,-5.37),(-1.,-.41,.27),52.,-.195,75.,.129)
def light(name,pt,target,power,w,h,tint):
 l=b.data.lights.new(name,'AREA');l.energy=power;l.shape='RECTANGLE';l.size=w;l.size_y=h;l.color=tint
 o=b.data.objects.new(name,l);sc.collection.objects.link(o);o.location=pt;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
spec=light('Macro | strip reflection',(-10,-26,25),(-1.,-25.,0),1190,24,4.3,(.872,.922,1.))
spec.hide_render=True
def render(o,name,x,y):
 sc.camera=o
 sc.render.resolution_x=x;sc.render.resolution_y=y
 sc.render.filepath=str((W if proof else review)/('S12K_'+name+'03.png'))
 b.ops.render.render(write_still=True)
if not proof:
 sc.camera=hero;sc.render.resolution_x=3840;sc.render.resolution_y=2160
 sc.render.filepath=str(review/'S12K_Factory03.png')
 b.ops.file.pack_all()
 b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo03.blend'),compress=True)
render(hero,'Factory',1600 if proof else 3840,900 if proof else 2160)
spec.hide_render=False
render(guard,'Foreend',1456 if proof else 3024,728 if proof else 1512)
render(mag,'Magazine',1112 if proof else 2560,960 if proof else 2210)
