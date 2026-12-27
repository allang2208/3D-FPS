"""Resample the four sewn sleeves, solve fabric contact around each measured arm with Newton VBD."""
from base import *
import zipfile,numpy as np,warp as wp
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator
from scipy.ndimage import gaussian_filter
wp.config.kernel_cache_dir=str(lab/'warp-cache')
import newton
out=work/'SleeveR1'
spec=read(out/'measure.json')
d=out/'Pattern'
native=np.load(d/'PanelMap.npz')
rest=native['rest'];uv=native['uv']
with zipfile.ZipFile(d/'Sleeve.fcraft') as archive:
    points=np.frombuffer(archive.read('cache/x.f64'),'<f8').reshape(-1,3)
    clock=json.loads(archive.read('cache/state.json'))['time_s']
if clock<=0 or len(points)!=len(uv) or not np.isfinite(points).all():raise ValueError('Missing solved positions')
wp.init();wp.set_device('cpu')
build=newton.ModelBuilder()
grid={};pins=[];reports={}
rows=37;n=36
face=[]
for j in range(rows-1):
    for i in range(n):
        a=j*n+i;b=j*n+(i+1)%n
        face.extend([[a,a+n,b+n],[a,b+n,b]])
face=np.array(face,dtype='i')
h,s=np.meshgrid(np.linspace(0.,1.,rows),np.arange(n)/n,indexing='ij')
for i,(key,v) in enumerate(spec.items()):
    mask=uv[:,0]==i
    coords=uv[mask,1:].copy()
    # At seams, average the two sewn sides in continuous cylindrical coordinates.
    centre=np.array([i*.36,0.,0.])
    def radii(p):return np.linalg.norm((p-centre)[:,[0,2]],axis=1)
    delta=np.column_stack([radii(points[mask])-radii(rest[mask]),points[mask,1]-rest[mask,1]])
    coords[:,1]=np.mod(coords[:,1],1.)
    nodes=np.concatenate([coords-[0,1],coords,coords+[0,1]])
    vals=np.tile(delta,(3,1))
    field=LinearNDInterpolator(nodes,vals)(h,s)
    missing=~np.isfinite(field[...,0])
    field[missing]=NearestNDInterpolator(nodes,vals)(h[missing],s[missing])
    field=gaussian_filter(field,[.53,.38,0],mode=['nearest','wrap','nearest'])
    field=np.clip(field,-.0026,.0026)
    r=np.interp(h*v['drop'][-1],v['drop'],v['outer'])*.01
    def tube(rad,z):return np.stack([i*.36+rad*np.cos(s*2*np.pi),rad*np.sin(s*2*np.pi),z],axis=-1)
    z=1.-h*v['drop'][-1]*.01
    form=tube(r-.0055,z)
    fabric=tube(r+field[:,:,0],z+field[:,:,1])
    body=newton.Mesh(form.reshape(-1,3).astype('f'),face.flatten())
    build.add_shape_mesh(body=-1,xform=wp.transform(wp.vec3(0.,0.,0.),wp.quat(0.,0.,0.,1.)),mesh=body)
    build.add_cloth_mesh(pos=wp.vec3(0.,0.,0.),rot=wp.quat(0.,0.,0.,1.),scale=1.,vel=wp.vec3(0.,0.,0.),
        vertices=[wp.vec3(*q)for q in fabric.reshape(-1,3)],indices=face.flatten().tolist(),
        density=v['gsm']*.001,tri_ke=v['stretch'],tri_ka=v['stretch']*.8,tri_kd=.00032,edge_ke=v['bend'],edge_kd=.0015,particle_radius=.0025)
    fixed=(h<.04)|(h>.96)
    grid[key]=fabric;pins.extend(fixed.ravel().tolist())
    reports[key]=dict(particles=rows*n,anchors=int(fixed.sum()),sewing_vertices=int(mask.sum()),sewn_rms_mm=float(np.sqrt(np.mean(delta**2))*1000.))
build.color(include_bending=True)
model=build.finalize()
model.soft_contact_ke=2.3e3;model.soft_contact_kd=.085;model.soft_contact_mu=.32
flags=model.particle_flags.numpy();flags[np.array(pins)]=int(newton.ParticleFlags.KINEMATIC)
model.particle_flags=wp.array(flags,dtype=model.particle_flags.dtype)
pipe=newton.CollisionPipeline(model,broad_phase='nxn',soft_contact_gap=.008)
solver=newton.solvers.SolverVBD(model=model,iterations=6,collision_pipeline=pipe,
    particle_enable_self_contact=True,particle_self_contact_margin=.0045,particle_self_contact_gap=.0035,
    particle_vertex_contact_buffer_size=64,particle_edge_contact_buffer_size=128)
a,b=model.state(),model.state();control=model.control()
hist=[]
for step in range(96):
    a.clear_forces();solver.step(a,b,control,None,1/240.);a,b=b,a
    if step in [0,23,47,71,95]:hist.append(a.particle_q.numpy().copy())
if not np.isfinite(hist[-1]).all():raise RuntimeError('nonfinite VBD')
output={}
for i,(key,x) in enumerate(grid.items()):
    final=hist[-1][i*rows*n:(i+1)*rows*n].reshape(x.shape)
    output[key]=final
    output[key+'_sewn']=x
    reports[key]['vbd_rms_mm']=float(np.sqrt(np.mean((final-x)**2))*1000.)
np.savez_compressed(out/'VBD.npz',**output,steps=np.stack(hist),fixed=pins,tri=face)
save(out/'simulation.json',dict(solver='Newton VBD',step=1/240.,ticks=96,iterations=6,sew_seconds=clock,armatures=reports))
print(reports)
