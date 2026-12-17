"""Fit interchangeable cosmetic pads against the visible stock surface of each game skin."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from parts import *
from seats import body, high
C=.00035
domains={'OT':(-.279,-.151),'EX':(-.301,-.174),'RL':(-.303,-.182)}
def base_profile(key,trees):
 x0,x1=domains[key]
 samples=json.loads((work/(key+'_surface.json')).read_text())
 stations=[samples[str(x)] for x in range(-310,-141,2) if x0*1000-1<=x<=x1*1000+1]
 top=max(max(x['top']) for x in stations)
 # The hard surface behind each side lip sets its own depth.
 width=max(max(x['ys'][88+int(top-20):]) for x in stations)
 return (x0,x1,(top+.10)*.001,(width+.22)*.001)
def station(x,a,b):return a+(b-a)*x
def smooth(x):
 x=max(0.,min(1.,x));return x*x*(3-2*x)

def liner(trees,profile,material):
 # Follow the upper skin in both directions; the sides are covered by the turned lip.
 x0,x1,top,width=profile
 vs=[];fs=[]
 rows=70;cols=20
 for z in (0,1):
  for i in range(rows+1):
   x=station(i/rows,x0+.007,x1-.007)
   for j in range(cols+1):
    y=C+min(.012,.8*width)*(j/cols*2-1)
    surface=max(high(trees,x+dx,y+dy)[0] for dx,dy in ((0,0),(-.0009,0),(.0009,0),(0,-.0005),(0,.0005)))
    vs.append((x,y,top+.0013 if z else min(top,surface+.00008)))
 step=cols+1;N=step*(rows+1)
 for i in range(rows):
  for j in range(cols):
   k=i*step+j;f=[k,k+1,k+step+1,k+step]
   fs.extend([f,[a+N for a in f[::-1]]])
  for j in (0,cols):
   k=i*step+j;fs.append([k,k+step,k+step+N,k+N])
 for i in (0,rows):
  for j in range(cols):
   k=i*step+j;fs.append([k,k+1,k+1+N,k+N])
 m=bpy.data.meshes.new('Liner')
 m.from_pydata(vs,[],fs)
 bm=bmesh.new();bm.from_mesh(m);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free()
 m.materials.append(material);m.update()
 uv=m.uv_layers.new(name='UVMap')
 for f in m.polygons:
  a,b=[k for k in range(3) if k!=np.abs(f.normal).argmax()]
  for i in f.loop_indices:
   v=m.vertices[m.loops[i].vertex_index].co;uv.data[i].uv=(v[a]/.03,v[b]/.03)
 ob=bpy.data.objects.new('Bed',m);bpy.context.scene.collection.objects.link(ob)
 return ob

def native(profile):
 # Re-skin the original factory saddle and soft-pad grids; preserve the hardware and their UV islands.
 a,b,top,W=profile
 o=take(stock,'SM_ASH12_CheekRest')
 m=o.data
 for i,old in enumerate(m.materials):
  primary=bpy.data.materials.get(old.name.split('.')[0])
  if primary:m.materials[i]=primary
 v=coords(m);g=chunks(m)
 for group in g:
  if len(group)<1000:
   side=1 if v[group,1].mean()>0 else -1
   center=v[group,0].mean()
   v[group,0]+=(a+b)*.5-center*.16
   v[group,1]+=C+side*(W+.00028-.0201)
   v[group,2]+=top-.0027
   continue
  ids=sorted(group)
  if len(ids)!=2*69*41:raise RuntimeError('Factory surface topology changed')
  soft=v[ids,2].max()>.015
  for n,ix in enumerate(ids):
   layer,r=divmod(n,69*41);i,j=divmod(r,41)
   k=min(j,40-j);side=1. if j<=20 else -1.
   # Full-width pad rolls over the two outside shoulders.
   margin=.004 if soft else 0.
   x=station(i/68.,a+margin,b-margin)
   taper=smooth(min(i,68-i)/5.)
   x+=(1.-taper)*.005*min(1.,(20-k)/8.)*(1 if i<34 else -1)
   depth=.016 if not soft else .013
   if k<=7:
    y=W;z=top-depth*(1-k/7.)-.00027;ny,nz=1.,0.
   elif k<=12:
    q=(k-7)*math.pi/10;ny,nz=math.cos(q),math.sin(q)
    y=W-.00027*(1-ny);z=top-.00027*(1-nz)
   else:
    y=(W-.00027)*(20-k)/8;z=top;ny,nz=0.,1.
   base=.00245+.00105*nz
   rise=(base+.000035 if soft else 0.)+layer*((.0013+.002*nz) if soft else base)*(.54+.46*taper)
   v[ix]=[x,C+side*(y+ny*rise),z+nz*rise]
 m.vertices.foreach_set('co',v.astype('f').ravel());m.update()
 if m.has_custom_normals:
  activate(o);bpy.ops.mesh.customdata_custom_splitnormals_clear()
 return [o]

def shell(style,profile):
 a,b,top,W=profile
 eclipse=style=='EX'
 o=take(ex if eclipse else rl,'06  Comb' if eclipse else '11  Pillow')
 original_material(o,'EclipseTrim' if eclipse else 'RoseMedal')
 m=o.data;v=coords(m);groups=chunks(m)
 olda,oldb=v[:,0].min(),v[:,0].max()
 v[:,0]=a+(v[:,0]-olda)*(b-a)/(oldb-olda)
 height=.009 if eclipse else .0068
 zref=-.03816 if eclipse else -.03674
 bottom=-.06686 if eclipse else -.06944
 outer=W+.0045
 for i,ix in enumerate(groups):
  ys=v[ix,1]-C
  z=v[ix,2]
  if ys.min()<0<ys.max():
   # Crown and backing: compress only the buried core and retain the bevel layers.
   central=(i==11 if eclipse else i in (12,20))
   if central:
    v[ix,1]=C+ys*((W+.00084)/.0203)
    v[ix,2]=top+.00042+(z-bottom)/(zref-bottom)*(height-.00042)
   else:
    v[ix,1]=C+ys*((W+.00355)/(.02451 if eclipse else .0232))
    v[ix,2]=top+height+(z-zref)*.94
  else:
   side=1 if ys.mean()>0 else -1
   y0=.01888 if eclipse else .01836
   y1=.02683 if eclipse else .02483
   v[ix,1]=C+side*(W+(abs(ys)-y0)*.0045/(y1-y0))
   v[ix,2]=top+height+(z-zref)*(height+.0186)/(zref-bottom)
 m.vertices.foreach_set('co',v.astype('f').ravel());m.update()
 obs=[o]
 if eclipse:
  red=mat('EclipseScarlet','be293b',.49,.29)
  steel=mat('EclipseTitanium','646572',.86,.26)
  weave=mat('EclipseWeave','282934',.18,.48)
  center=(a+b)/2
  obs.extend([box((center,C,top+height-.00045),(b-a-.012,2*W+.003,.0019),.0008,steel),
              box((center,C,top+height+.00048),(b-a-.014,2*W+.0017,.00145),.00058,red),
              box((center,C,top+height+.00152),(b-a-.017,2*W,.0024),.00115,weave)])
  # Framed enamel dash and three recessed crimson ticks in each graphite side panel.
  for sign in (-1,1):
   y=C+sign*(outer-.00007)
   obs.append(box((center-.002,y,top-.0060),(.037,.00082,.0041),.00038,steel))
   obs.append(box((center-.002,y+sign*.00042,top-.0060),(.0358,.00058,.0032),.00026,weave))
   obs.append(box((center-.006,y+sign*.0007,top-.0060),(.024,.00045,.0010),.00020,red))
   for j in range(3):
    obs.append(box((center+.009+.00215*j,y+sign*.00068,top-.0060),(.0011,.00053,.0024),.00019,red,.43))
 return obs

def fit():
 surfaces={k:body(k) for k in domains}
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.context.preferences.filepaths.save_version=0
 seal=mat('EclipseGasket','1b1b21',.10,.63)
 info=[];offsets={}
 for base,trees in surfaces.items():
  profile=base_profile(base,trees)
  for style in ('OT','EX','RL'):
   if base=='OT' and style=='OT':continue
   key='SM_ASH_Pad_'+style+'_'+base
   obs=native(profile) if style=='OT' else shell(style,profile)
   obs.append(liner(trees,profile,seal))
   o=label(join(obs),key)
   # The fit uses the real cosmetic surface. No numeric lifts are needed at runtime.
   vertices=coords(o.data);m=o.data;m.calc_loop_triangles();tri=np.empty(3*len(m.loop_triangles),np.int32)
   m.loop_triangles.foreach_get('vertices',tri);tri=tri.reshape(-1,3)
   shelltree=BVHTree.FromPolygons(vertices,tri,all_triangles=True)
   crossings={k:len(tree.overlap(shelltree)) for k,tree in trees if tree.overlap(shelltree)}
   gaps=[]
   for x in np.linspace(profile[0]+.012,profile[1]-.012,12):
    for y in (C,C-.010,C+.010):
     z=high(trees,x,y)[0]
     point=shelltree.ray_cast((x,y,z-.0002),(0.,0.,1.),.03)[0]
     if point:gaps.append((point.z-z)*1000.)
   offsets[key]=dict(profile=profile,crossings=crossings,samples=len(gaps),gaps=[min(gaps),max(gaps)] if gaps else [])
   print('FIT',key,offsets[key],flush=True)
   if crossings or len(gaps)!=36 or max(gaps)>.26 or min(gaps)<-.01:raise RuntimeError('Resolve fit: '+key)
   info.append(save_fbx(o));o.hide_set(True)
 (work/'pads.json').write_text(json.dumps(info,indent=2))
 (work/'Records/contact.json').write_text(json.dumps(offsets,indent=2))
 bpy.ops.wm.save_as_mainfile(filepath=str(pkg/'PadFamily.blend'),compress=True,relative_remap=False)
if __name__=='__main__':fit()
