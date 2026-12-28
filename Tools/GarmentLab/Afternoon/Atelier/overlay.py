"""Reconstruct new layers from their sewn positions; bind to the same-side fitted support."""
from pathlib import Path
import sys,os,json,zipfile,numpy as np
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator
from scipy.ndimage import gaussian_filter
import warp as wp,newton
root=Path(os.environ['DN_WORK']);a=root/'Author';d=root/'Overlays/Pattern'
ref=root.parent/'R4/Author'
lab=Path(os.environ['GARMENTLAB'])
sys.path.insert(0,str(lab/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
if not rwt.available():raise RuntimeError(rwt.load_error)
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from loom import unit
hem_cut=globals().get('hem_cut',False)
def open_seam(p):return hem_cut and p.shape[1]==109
def faces(p):
    r,n=p.shape[:2];u=np.arange((r-1)*n).reshape(-1,n);v=np.roll(u,-1,1)
    if open_seam(p):u=u[:,:-1];v=v[:,:-1]
    return np.stack([np.stack([u,v,v+n],-1),np.stack([u,v+n,u+n],-1)],axis=2).reshape(-1,3).astype('i')
def normal(p):
    du=np.gradient(p,axis=1) if open_seam(p) else np.roll(p,-1,1)-np.roll(p,1,1)
    return unit(np.cross(du,np.gradient(p,axis=0)))
def read(f):return json.loads(f.read_bytes())
forms=read(d/'forms.json');blocks=np.load(a/'drape_blocks.npz');fc=np.load(d/'mapping.npz')
under=np.load(globals().get('support_cut',ref/'tailored.npz'));rig=read(a/'rig.json')
with zipfile.ZipFile(d/'Afternoon.fcraft')as f:
    sewn=np.frombuffer(f.read('cache/x.f64'),'<f8').reshape(-1,3)
    seconds=json.loads(f.read('cache/state.json'))['time_s']
if seconds<=0 or len(sewn)!=len(fc['uv']):raise ValueError('Incomplete seam cache')
wp.config.kernel_cache_dir=os.environ['WARP_CACHE_PATH'];wp.init();wp.set_device('cpu')
builder=newton.ModelBuilder()
def support(v,t):
    shell=newton.Mesh(np.ascontiguousarray(v.reshape(-1,3)*.01,dtype='f'),np.ascontiguousarray(t.flatten(),dtype='i'))
    builder.add_shape_mesh(body=-1,mesh=shell,xform=wp.transform(wp.vec3(0.,0.,0.),wp.quat(0.,0.,0.,1.)))
body=np.load(a/'form.npz')
support(body['v'],body['t'][:,::-1]);builder.add_ground_plane()
for key in (['Leg_l','Leg_r'] if hem_cut else ['Mantle','Scarf','Sleeve_l','Sleeve_r']):support(under[key],faces(under[key]))
initial={};locks=[];stats={};fields={}
for i,(name,spec) in enumerate(forms.items()):
    p=blocks[name];h,w=p.shape[:2];is_shawl=name=='Shawl'
    H,S=np.meshgrid(np.linspace(0.,1.,h),np.arange(w)/(w-1 if open_seam(p) else w),indexing='ij')
    take=fc['uv'][:,0]==i;uv=fc['uv'][take,1:]
    refv=fc['rest'][take];actual=sewn[take]
    radius=lambda q:np.linalg.norm(q[:,[0,2]]-[i*.92,0],axis=1)
    vals=np.column_stack([radius(actual)-radius(refv),actual[:,1]-refv[:,1]])*100
    if not open_seam(p):
        uv=np.vstack([uv-[0,1],uv,uv+[0,1]]);vals=np.tile(vals,(3,1))
    field=LinearNDInterpolator(uv,vals)(H,S)
    void=~np.isfinite(field[:,:,0])
    field[void]=NearestNDInterpolator(uv,vals)(H[void],S[void])
    fields[name]=field
    field=np.clip(gaussian_filter(field,(.63,.42,0),mode=['nearest','nearest' if open_seam(p) else 'wrap','nearest']),-.36,.39)
    angle=2*np.pi*S
    if hem_cut:
        full=.087+.056*np.cos(16*angle+H)*np.sin(np.pi*H)
        fixed=(H<.12)
    elif is_shawl:
        # Relax the free edge opposite the clasp on the wearer's right.
        full=.26+.45*np.sin(H*np.pi)**2+.3*np.sin(3*angle+3*H)
        pin=np.exp(-(np.arctan2(np.sin(angle+.31),np.cos(angle+.31))/.18)**2)
        full+=.38*np.cos(H*12.5+angle*2+1.65*np.sin(angle))*(1-pin)
        fixed=(H<.13)|((H>.48)&(pin>.82))|((H<.23)&(np.cos(angle)<-.32))
    else:
        full=.061+.094*np.cos(8*H+angle*2)
        fixed=(H<.14)|(H>.85)
    N=normal(p)
    out=p+N*(full+field[:,:,0]*.7)[...,None]+unit(np.gradient(p,axis=0))*field[:,:,1:]*.47
    initial[name]=out;locks.extend(fixed.ravel())
    builder.add_cloth_mesh(pos=wp.vec3(0.,0.,0.),rot=wp.quat(0.,0.,0.,1.),scale=1.,vel=wp.vec3(0.,0.,0.),
        vertices=[wp.vec3(*q)for q in out.reshape(-1,3)*.01],indices=faces(out).flatten().tolist(),
        density=.41 if is_shawl else .31,tri_ke=1080,tri_ka=830,tri_kd=.00028,edge_ke=.00032 if is_shawl else .00022,edge_kd=.0015,particle_radius=.0025)
    stats[name]=dict(particles=h*w,anchors=int(fixed.sum()),sewing_vertices=int(take.sum()),sewn_mm_rms=float(np.mean(vals**2)**.5*10))
np.savez_compressed(a/'sewn_layers.npz',**initial)
np.savez_compressed(a/'fashioncraft_displacement_cm.npz',**fields)
builder.color(include_bending=True);model=builder.finalize()
model.soft_contact_ke=2370;model.soft_contact_kd=.09;model.soft_contact_mu=.38
flags=model.particle_flags.numpy();flags[np.array(locks)]=int(newton.ParticleFlags.KINEMATIC)
model.particle_flags=wp.array(flags,dtype=model.particle_flags.dtype)
pipe=newton.CollisionPipeline(model,broad_phase='nxn',soft_contact_gap=.007)
solver=newton.solvers.SolverVBD(model=model,iterations=6,collision_pipeline=pipe,particle_enable_self_contact=True,
    particle_self_contact_margin=.0045,particle_self_contact_gap=.0035,particle_vertex_contact_buffer_size=64,particle_edge_contact_buffer_size=128)
s,t=model.state(),model.state();ctl=model.control();hist=[]
for step in range(96):
    s.clear_forces();solver.step(s,t,ctl,None,1/240.);s,t=t,s
    if step in (0,23,47,71,95):hist.append(s.particle_q.numpy().copy())
np.savez_compressed(a/'drape_history.npz',steps=np.stack(hist),fixed=locks)
offset=0;result={}
for name,p in initial.items():
    end=offset+p.size//3;live=hist[-1][offset:end].reshape(p.shape)*100;offset=end
    if not np.isfinite(live).all():raise RuntimeError('Nonfinite drape')
    delta=gaussian_filter(live-p,(.7,.73,0),mode=['nearest','nearest' if open_seam(p) else 'wrap','nearest'])
    limit=.52 if hem_cut else 1.23 if name=='Shawl' else .31
    fitted=p+delta*np.minimum(1.,limit/np.maximum(1.e-7,np.linalg.norm(delta,axis=2,keepdims=True)))
    base=blocks[name];N=normal(base)
    reserve=.055 if name=='Shawl' else .026
    fitted+=np.maximum(0,reserve-np.sum((fitted-base)*N,-1))[...,None]*N
    # Constrained transfer from the assembled surface preserves the original
    # clavicle and wrist corrective weights; never bind a cuff to nearby fingers.
    k=forms[name]['base'];q=under[k];source=under[k+'_w'].reshape(-1,6,2)
    ids=np.unique(source[:,:,0].astype(int));sw=np.zeros((len(source),len(ids)),dtype='f')
    for row,h in enumerate(source):
        for b,v in h:
            if v>0:sw[row,np.searchsorted(ids,int(b))]+=v
    ok,match=rwt.find_matches_closest_surface(q.reshape(-1,3),faces(q),normal(q).reshape(-1,3),fitted.reshape(-1,3),
        normal(fitted).reshape(-1,3),sw,1.19**2 if name=='Shawl' or hem_cut else .44**2,70.,False)
    if not ok.any():raise RuntimeError(name+' no skin anchors')
    mix=rwt.inpaint(fitted.reshape(-1,3),faces(fitted),match,ok,False) if not ok.all()else match
    mix=np.maximum(mix,0)
    top=np.argsort(-mix,axis=1)[:,:6]
    strength=np.take_along_axis(mix,top,axis=1);strength/=np.maximum(1e-9,strength.sum(1,keepdims=True))
    if not np.isfinite(strength).all() or np.any(strength.sum(1)<.99):raise RuntimeError('Missing mapped weights')
    weights=np.zeros((len(mix),6,2));weights[:,:top.shape[1]]=np.stack([ids[top],strength],-1)
    result[name]=fitted;result[name+'_w']=weights.reshape(*p.shape[:2],6,2)
    stats[name].update(surface=int(ok.sum()),inpaint=int((~ok).sum()),vbd_mm_rms=float(np.mean((live-p)**2)**.5*10))
np.savez_compressed(a/'layers.npz',**result)
(a/'overlays.json').write_text(json.dumps(dict(fashioncraft_seconds=seconds,step_seconds=1/240,steps=96,iterations=6,sections=stats),indent=2))
print(stats)
