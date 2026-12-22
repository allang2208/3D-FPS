"""Joint multi-layer VBD cloth solve. All clothing domains share one collision pipeline."""
from layout import *
import warp as wp,numpy as np,json,os
from scipy.ndimage import map_coordinates,gaussian_filter
wp.config.kernel_cache_dir=str(Path(os.environ['GARMENTLAB'])/'warp-cache')
import newton
wp.init();wp.set_device('cpu')
builder=newton.ModelBuilder()
form=np.load(A/'form.npz')
shell=newton.Mesh(form['v'].astype('f'),form['tri'].flatten().astype('i'))
builder.add_shape_mesh(body=-1,xform=wp.transform(wp.vec3(0.,0.,0.),wp.quat(0.,0.,0.,1.)),mesh=shell)
builder.add_ground_plane()
shapes=np.load(A/'SewnFit.npz')
records=[];base=[];pins=[];meshes={}
# material set: pin fraction, particle density, warp, bending stiffness (SI).
for key,rows,n,locked,density,ke,bend in [
    ('Bodice',19,44,.97,.26,1080,.0004),
    ('Gown',40,96,.135,.37,1260,.00026),('Surcoat',33,84,.14,.31,1010,.00021),
    ('CuffL',14,20,1.,.23,1150,.00031),('CuffR',14,20,1.,.23,1150,.00031),
    ('SleeveL',31,44,.35,.273,835,.00014),('SleeveR',31,44,.35,.273,835,.00014),
    ('Cape',21,37,.28,.211,936,.000129),('Veil',32,45,.31,.166,728,.000073)]:
    grid=shapes[key]
    ring=key not in ('Cape','Veil')
    x=np.arange(n)*(grid.shape[1]/n) if ring else np.linspace(0,grid.shape[1]-1,n)
    idx=np.meshgrid(np.linspace(0,len(grid)-1,rows),x,indexing='ij')
    G=np.stack([map_coordinates(grid[:,:,k],idx,order=1,mode='nearest') for k in range(3)],-1)
    if key=='Veil':G[0]=G[0]*.12+G[1]*.88
    if key.startswith('Sleeve'):G[0]=G[0]*.55+G[1]*.45
    tri=[]
    for j in range(rows-1):
        for i in range(n if ring else n-1):
            a=j*n+i;b=j*n+(i+1)%n
            tri.extend([[a,a+n,b+n],[a,b+n,b]])
    tri=np.asarray(tri,dtype='i')
    if not ring or key.endswith('R'):tri=tri[:,::-1]
    # A slight dimensional relaxation in the weft introduces seam puckering without
    # relying on long-range isotropic shrinkwrap.
    builder.add_cloth_mesh(pos=wp.vec3(0.,0.,0.),rot=wp.quat(0.,0.,0.,1.),scale=1.,
      vel=wp.vec3(0.,0.,0.),vertices=[wp.vec3(*x) for x in G.reshape(-1,3)],indices=tri.ravel().tolist(),
      density=density,tri_ke=ke,tri_ka=ke*.78,tri_kd=.00028,edge_ke=bend,edge_kd=.0015,particle_radius=.003)
    mask=np.broadcast_to((np.arange(rows)/(rows-1)<locked)[:,None],(rows,n)).copy()
    if key.startswith('Cuff') or key=='Bodice':mask[:]=True
    if key.startswith('Sleeve'):
        # The front cuff is picked up by wrist gathers, rear hangs freely.
        mask[-2:,int(.37*n):int(.56*n)]=True
    base.append(G.reshape(-1,3));pins.extend(mask.ravel().tolist())
    records.append(dict(name=key,grid=[rows,n],fixed=int(mask.sum()),density=density,stretch=ke,bending=bend,closed=ring))
    meshes[key]=G
builder.color(include_bending=True)
model=builder.finalize()
model.soft_contact_ke=2.3e3;model.soft_contact_kd=.085;model.soft_contact_mu=.32
flags=model.particle_flags.numpy();flags[np.array(pins,dtype=bool)]=int(newton.ParticleFlags.KINEMATIC)
model.particle_flags=wp.array(flags,dtype=model.particle_flags.dtype)
pipe=newton.CollisionPipeline(model,broad_phase='nxn',soft_contact_gap=.008)
solver=newton.solvers.SolverVBD(model=model,iterations=5,collision_pipeline=pipe,
    particle_enable_self_contact=True,particle_self_contact_margin=.0045,particle_self_contact_gap=.0035,
    particle_vertex_contact_buffer_size=64,particle_edge_contact_buffer_size=128)
a,b=model.state(),model.state();control=model.control()
steps=96
history=[]
for k in range(steps):
    a.clear_forces();solver.step(a,b,control,None,1/240.)
    a,b=b,a
    if k in (0,23,47,71,95):
        history.append(a.particle_q.numpy().copy());print('VBD step',k+1,flush=True)
if not np.isfinite(history[-1]).all():raise RuntimeError('Non-finite VBD output')
np.savez_compressed(A/'VBD_history.npz',positions=np.stack(history),initial=np.vstack(base),pinned=np.array(pins))
j=0;result={}
for item in records:
    k=item['name'];g=meshes[k];m=len(g.reshape(-1,3));solved=history[-1][j:j+m].reshape(g.shape);j+=m
    result[k]=g;result[k+'_solved']=solved
np.savez_compressed(A/'VBD.npz',**result)
(A/'simulation.json').write_text(json.dumps(dict(author='Newton 1.9 SolverVBD',device='cpu',steps=steps,step_seconds=1/240,iterations=5,self_contact_m=.0045,particles=len(pins),layers=records),indent=2))
print('Saved',j,'particles',len(records),'layers')
