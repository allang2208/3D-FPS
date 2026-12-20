# Executed in raven.py's scene. Work in the assembled reference frame until both shells are capped.
plane=-76.32
origin=V((18,plane,174))
# Intersect once; protect toes that project past the section at ground level.
cut=bmesh.ops.bisect_plane(bm,geom=[g for seq in (bm.verts,bm.edges,bm.faces) for g in seq],
 plane_co=origin,plane_no=V((0.,1.,0.)),dist=.00002)
def seam(p):return abs(p.y-plane)<.0001 and p.z>65.
edges=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and all(seam(q.co) for q in e.verts)]
print('Shoulder contour',len(edges),flush=True)
def damage(x,z):
 a=atan2((z-174)*.66,x-18)
 return 3.4*sin(7*a+.34)+1.7*cos(16*a-.72)+2.1*sin(x*.57-z*.29)+.97*sin(2.16*x+z*.63)+.8*cos(z*1.66+x)
def half(side):
 # side +1 is the body (Y > plane); -1 is the detached right wing.
 obj=bm.copy()
 dead=[p for p in obj.verts if not seam(p.co) and ((p.co.y<plane and p.co.z>65.)==(side==1))]
 bmesh.ops.delete(obj,geom=dead,context='VERTS')
 for face in obj.faces:
  if face.material_index!=0 and side==-1:face.material_index=0
 edges=[e for e in obj.edges if e.is_boundary and all(seam(q.co) for q in e.verts)]
 nodes={v for e in edges for v in e.verts}
 # Both edges have identical offsets. Fade the tear along the outer metal skin.
 for p in obj.verts:
  x,y,z=p.co
  if z>65. and abs(y-plane)<19.:
   p.co.y+=damage(x,z)*(1.-abs(y-plane)/19.)
 for e in edges:e.smooth=False
 adjacency={v:[] for v in nodes}
 for e in edges:
  for v in e.verts:adjacency[v].append(e.other_vert(v))
 loops=[]
 while nodes:
  p=nodes.pop();loop=[p]
  while True:
   avail=[q for q in adjacency[loop[-1]] if q in nodes]
   if not avail:break
   q=avail[0];loop.append(q);nodes.remove(q)
  if len(loop)>2:loops.append(loop)
 print('tear rings',side,[len(i) for i in loops],flush=True)
 for border in loops:
  area=sum(a.co.x*b.co.z-b.co.x*a.co.z for a,b in zip(border,border[1:]+border[:1]))
  if side*area<0:border.reverse()
  # Avoid converging triangles and fold-over where separated feathers cross the cut.
  import os,subprocess
  dest=out/'shoulder-contour.json'
  dest.write_text(json.dumps([[pt.co.x,pt.co.z] for pt in border]))
  subprocess.run([os.environ['BW_PYTHON'],str(Path(__file__).with_name('fracture.py')),str(dest)],check=True)
  coords,tris,depth=json.loads(dest.with_suffix('.cap').read_text())
  verts=list(border);tags=[(.46,0.)]*len(verts)
  for (x,z),d in zip(coords[len(border):],depth[len(border):]):
   wav=sin(x*1.31+z*.52)+cos(x*.78-z*1.11)*.6+sin(x*4.8+z*2.9)*.32
   chip=cos(x*.74+sin(z*.58))+sin(z*1.06+.4*x)
   # Vary the thickness of the cast lip. Both fragments follow the same outer rim.
   depth0=d*(1+.14*sin(x*.39+z*.2)+.095*cos(z*.43))
   t=max(0.,depth0-2.65)
   recess=.24*d+16.7*(1-exp(-t*.44))
   wear=max(.035,min(1.,.7+.21*wav+.12*chip-.06*d-.37*t))
   y=plane+damage(x,z)*exp(-.155*d)+side*(recess+(.45*chip+.62*wav)*min(1.,d))
   verts.append(obj.verts.new((x,y,z)))
   tags.append((wear,min(1.,recess/20.)))
  for ids in tris:
   if side<0:ids=ids[::-1]
   ring=[verts[i] for i in ids]
   normal=(ring[1].co-ring[0].co).cross(ring[2].co-ring[0].co)
   axis=max(range(3),key=lambda j:abs(normal[j]))
   tex=[(q.co[(axis+1)%3]/26.,q.co[(axis+2)%3]/26.) for q in ring]
   addface(obj,ring,tex,2 if side==1 else 1,[tags[i] for i in ids],False)
 return obj
body=half(1);wing=half(-1)
# Pose the surviving left wing on the cut copy only. The right root and feet are unchanged.
for vert in body.verts:
 if vert.co.y>61 and vert.co.z>65:
  q=vert.co-V((18,61,179))
  angle=min(1.,q.y/113.)*1.096
  vert.co=Matrix.Rotation(angle,3,'Z')@Matrix.Rotation(.14*angle,3,'X')@q+V((18,61,179))
write(body,'Body',[bronze,eyes,crack])
trans=Matrix.Rotation(.058,3,'X')@Matrix.Rotation(math.radians(-72),3,'Y')
lift=V((0,0,55))
for p in wing.verts:p.co=trans@(p.co-origin)+lift
fallen=write(wing,'Wing',[bronze,crack])
fallen.location=V((38.,-544.,-112.))
(out/'assembly.json').write_text(json.dumps(dict(axis_cm=list(origin),right_wing_baked=[list(row) for row in trans],wing_origin_cm=list(lift),source="Meshy Sky Sentinel",notes="Blender forward X, left Y, up Z. Restore detached wing by inverse transform about shoulder."),indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Raven_Split.blend'),relative_remap=False)
