"""Carry solved FashionCraft edge displacements onto the Kaitlin envelope in a shared VBD field."""
import os,json,zipfile
from pathlib import Path
import numpy as np
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator,PchipInterpolator
from scipy.ndimage import gaussian_filter
import warp as wp
import newton
root=Path(os.environ['DN_WORK']);a=root/'Author';d=root/'Pattern'
read=lambda f:json.loads(f.read_bytes())
forms=read(d/'forms.json');fc=np.load(d/'mapping.npz')
with zipfile.ZipFile(d/'Afternoon.fcraft') as z:
    sewn=np.frombuffer(z.read('cache/x.f64'),'<f8').reshape(-1,3)
    time=json.loads(z.read('cache/state.json'))['time_s']
if time<=0 or len(sewn)!=len(fc['uv']):raise RuntimeError('Missing FashionCraft drape')
f=np.load(a/'form.npz');wp.config.kernel_cache_dir=os.environ['WARP_CACHE_PATH']
wp.init();wp.set_device('cpu')
builder=newton.ModelBuilder()
def faces(r,c):
    u=np.arange((r-1)*c).reshape(-1,c);v=np.roll(u,-1,axis=1)
    return np.stack([np.stack([u,v,v+c],2),np.stack([u,v+c,u+c],2)],-2).reshape(-1,3).astype('i')
def surface(v,t):
    m=newton.Mesh(np.ascontiguousarray(v.reshape(-1,3)*.01,dtype='f'),np.ascontiguousarray(t.flatten(),dtype='i'))
    builder.add_shape_mesh(body=-1,xform=wp.transform(wp.vec3(0.,0.,0.),wp.quat(0.,0.,0.,1.)),mesh=m)
surface(f['v'],f['t'][:,::-1]);surface(f['scarf'],faces(*f['scarf'].shape[:2]))
body=np.load(root.parents[1]/'Garments/R3/Author/form.npz')
surface(body['v'],body['t'][:,::-1]);builder.add_ground_plane()
rw,rh,rim,zc=read(a/'measure.json')['visor']
q=np.linspace(0,2*np.pi,72,endpoint=False)
oval=np.array([[(rw+s)*np.sin(q),np.full_like(q,rim+dy),zc+(rh+s)*np.cos(q)]for s,dy in [(-.15,.36),(.40,.18),(.48,-.32),(.3,-1.7)]])
surface(oval.transpose(0,2,1),faces(len(oval),len(q))[:,::-1])
initial={};result={};stats={};fields={};pins=[];proxy={}
for i,(name,spec) in enumerate(forms.items()):
    crown=name=='Crown';rows,n=(34,64) if crown else (19,48)
    H,S=np.meshgrid(np.linspace(0,1,rows),np.arange(n)/n,indexing='ij')
    take=fc['uv'][:,0]==i;uv=fc['uv'][take,1:]
    def radius(x):return np.linalg.norm(x[:,[0,2]]-[i*.92,0.],axis=1)
    m=sewn[take];orig=fc['rest'][take]
    diff=100*np.stack([radius(m)-radius(orig),m[:,1]-orig[:,1]],axis=-1)
    coords=np.vstack([uv-[0,1],uv,uv+[0,1]]);values=np.tile(diff,(3,1))
    dr=LinearNDInterpolator(coords,values)(H,S);missing=~np.isfinite(dr[:,:,0])
    dr[missing]=NearestNDInterpolator(coords,values)(H[missing],S[missing])
    dr=np.clip(gaussian_filter(dr,[.45,.44,0],mode=['nearest','wrap','nearest']),-.52,.52)
    fields[name]=dr;arc=np.array(spec['drop'])
    b,x,y,centre=PchipInterpolator(arc/arc[-1],np.array(spec['stations']))(H).transpose(2,0,1)
    phi=S*2*np.pi;sn,cs=np.sin(phi),np.cos(phi)
    if crown:
        # Keep the opening round and calm. Shape fullness toward the lower folds and the rear seam.
        factor=.45+.55*np.sin(H*np.pi)
        side=(.6-.4*cs)*np.exp(-((H-.34)/.46)**2)
        flute=.68*np.sin(7*phi+H*3+.45*np.sin(4*phi))+.39*np.cos(11*phi-6*H)
        depth=factor*dr[:,:,0]+side*flute
        depth+=np.exp(-((H-.42)/.36)**2)*(.72*np.sin(22*H+3*cs)-.63*np.cos(13*H+7*phi))*(1-cs)*.49
        shift=(2.65*cs-.65+sn*.45)*np.exp(-(H/.26)**2)
        peak=1.35*np.maximum(cs,0.)**10*np.exp(-(H/.47)**2)
        pts=np.stack([(x+depth)*sn+.55*H**2,b+shift+dr[:,:,1]*factor,centre+(y+depth)*cs+peak],-1)
        fix=(H<.094)|(H>.94)|((cs>.72)&(H<.68))
    else:
        depth=.55*dr[:,:,0]+.46*np.sin(17*H-1.7*sn+cs)*np.sin(H*np.pi)
        pts=np.stack([(x+depth)*sn,centre+(y+depth)*cs,b+.55*dr[:,:,1]-(1.52*cs+.46*sn)*H],-1)
        fix=(H<.14)|(H>.85)
    t=faces(rows,n)
    if crown:t=t[:,::-1].copy()
    proxy[name]=t
    builder.add_cloth_mesh(pos=wp.vec3(0.,0.,0.),rot=wp.quat(0.,0.,0.,1.),scale=1.,vel=wp.vec3(0.,0.,0.),
        vertices=[wp.vec3(*u) for u in pts.reshape(-1,3)*.01],indices=t.flatten().tolist(),density=.44 if crown else .24,
        tri_ke=1040,tri_ka=850,tri_kd=.00032,edge_ke=.00031 if crown else .000135,edge_kd=.0015,particle_radius=.0026)
    initial[name]=pts;pins.extend(fix.ravel())
    stats[name]=dict(sewn_vertices=len(m),particles=rows*n,anchors=int(fix.sum()),fc_rms_mm=float(np.mean(diff**2)**.5*10))
np.savez_compressed(a/'sewn_cm.npz',**initial);np.savez_compressed(a/'seam_transfer.npz',**fields)
np.savez_compressed(a/'proxy_triangles.npz',**proxy)
builder.color(include_bending=True);model=builder.finalize()
model.soft_contact_ke=2400;model.soft_contact_kd=.09;model.soft_contact_mu=.36
flags=model.particle_flags.numpy();flags[np.array(pins)]=int(newton.ParticleFlags.KINEMATIC)
model.particle_flags=wp.array(flags,dtype=model.particle_flags.dtype)
pipe=newton.CollisionPipeline(model,broad_phase='nxn',soft_contact_gap=.008)
solver=newton.solvers.SolverVBD(model=model,iterations=6,collision_pipeline=pipe,particle_enable_self_contact=True,
   particle_self_contact_margin=.0045,particle_self_contact_gap=.0035,particle_vertex_contact_buffer_size=64,particle_edge_contact_buffer_size=128)
s,t=model.state(),model.state();controls=model.control();history=[]
for i in range(96):
    s.clear_forces();solver.step(s,t,controls,None,1/240.);s,t=t,s
    if i in [0,23,47,71,95]:history.append(s.particle_q.numpy().copy())
np.savez_compressed(a/'history.npz',steps=np.stack(history),anchors=pins)
offset=0
for key,base in initial.items():
    end=offset+base.size//3;solved=history[-1][offset:end].reshape(base.shape)*100;offset=end
    if not np.isfinite(solved).all():raise RuntimeError(key)
    vec=gaussian_filter(solved-base,[.54,.48,0],mode=['nearest','wrap','nearest'])
    limit=1.02 if key=='Crown' else .53
    result[key]=base+vec*np.minimum(1.,limit/np.maximum(np.linalg.norm(vec,axis=-1,keepdims=True),1.e-6))
    stats[key]['gravity_rms_mm']=float(np.mean((solved-base)**2)**.5*10)
np.savez_compressed(a/'draped_cm.npz',**result)
(a/'drape.json').write_text(json.dumps(dict(steps=96,step_seconds=1/240,iterations=6,sewn_seconds=time,forms=stats),indent=2))
print(stats)
