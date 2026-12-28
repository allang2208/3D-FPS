"""Resample solved seams on the active A-pose, then gravity and VBD self contact in SI."""
from pathlib import Path
import os,zipfile,json
import numpy as np
from scipy.interpolate import PchipInterpolator,LinearNDInterpolator,NearestNDInterpolator
from scipy.ndimage import gaussian_filter
import warp as wp, newton
out=Path(os.environ['DN_WORK']);d=out/'Pattern';a=out/'Author'
def read(path):return json.loads(path.read_bytes())
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
forms=read(d/'forms.json'); fabrics=read(d/'fabric.json')
joints={i['name']:np.array(i['tf'][:3]) for i in read(a/'rig.json')['bones']}
form=np.load(a/'form.npz'); fc=np.load(d/'mapping.npz')
with zipfile.ZipFile(d/'Afternoon.fcraft')as archive:
    points=np.frombuffer(archive.read('cache/x.f64'),'<f8').reshape(-1,3)
    clock=json.loads(archive.read('cache/state.json'))['time_s']
if clock<=0 or len(points)!=len(fc['uv']) or not np.isfinite(points).all():raise ValueError('Sewing did not finish')
wp.config.kernel_cache_dir=os.environ['WARP_CACHE_PATH']
wp.init();wp.set_device('cpu')
builder=newton.ModelBuilder()
mesh=newton.Mesh((form['v']*.01).astype('f'),np.ascontiguousarray(form['t'][:,::-1]).flatten().astype('i'))
builder.add_shape_mesh(body=-1,xform=wp.transform(wp.vec3(0.,0.,0.),wp.quat(0.,0.,0.,1.)),mesh=mesh)
builder.add_ground_plane()
sizes={'Tunic':(28,40),'Coat':(48,59),'Mantle':(18,52),'Scarf':(10,32),'Sleeve':(26,23),'Leg':(32,24)}
grids={};locks=[];stats={};geometries={};triangles={};stitches={}
for i,(key,p) in enumerate(forms.items()):
    tag=key.split('_')[0];h,n=sizes[tag];closed=tag!='Coat'
    H,S=np.meshgrid(np.linspace(0,1,h),np.linspace(0,1,n,endpoint=not closed),indexing='ij')
    mask=fc['uv'][:,0]==i; uv=fc['uv'][mask,1:]
    def radius(x):return np.linalg.norm(x[:,[0,2]]-[i*.92,0],axis=1)
    delta=np.column_stack((radius(points[mask])-radius(fc['rest'][mask]),points[mask,1]-fc['rest'][mask,1]))*100.
    if closed:
        uv=np.vstack([uv-[0,1],uv,uv+[0,1]]);delta=np.tile(delta,(3,1))
    field=LinearNDInterpolator(uv,delta)(H,S)
    missing=~np.isfinite(field[...,0])
    field[missing]=NearestNDInterpolator(uv,delta)(H[missing],S[missing])
    field=gaussian_filter(field,(.57,.43,0),mode=['nearest','wrap' if closed else 'nearest','nearest'])
    field=np.clip(field,-.46,.46)
    rows=np.array(p['stations']);drop=np.array(p['drop'])
    z,x,y,c=PchipInterpolator(drop/drop[-1],rows)(H).transpose(2,0,1)
    if tag=='Coat':
        gap=.061+.122*np.clip((94-z)/57,0,1)
        ang=(gap*.5+S*(1-gap))*2*np.pi
    else:ang=2*np.pi*S
    sa,ca=np.sin(ang),np.cos(ang)
    cr=.62*np.sin(13*ang+np.sin(3*ang)+1.3*H)+.41*np.sin(19*ang-1.1*H)
    f=field[...,0]
    if tag=='Sleeve':
        side=key[-1];shoulder,elbow,wrist=[joints[k+'_'+side] for k in ['upperarm','lowerarm','hand']]
        u,v=unit(elbow-shoulder),unit(wrist-elbow);m=np.linalg.norm(elbow-shoulder)
        origin=shoulder+np.minimum(z,m)[...,None]*u+np.maximum(z-m,0)[...,None]*v
        blend=np.clip((z-m+6)/12,0,1)[...,None]
        axis=unit((1-blend)*u+blend*v)
        right=unit(np.cross(axis,[0,1,0]));ahead=unit(np.cross(right,axis))
        # Ring direction follows the chest's front-to-left convention.
        f=f*.78+.28*np.sin(4.3*z+2*ang)*np.exp(-((z-m)/7)**2)+.18*cr
        R=sa[...,None]*right+ca[...,None]*ahead
        pos=origin+(x+f)[...,None]*R-axis*field[...,1:]
        fixed=(z<3)|(z>m+np.linalg.norm(wrist-elbow)-4)|(abs(z-m)<1.6)
    else:
        cx=0
        if tag=='Leg':
            sign=1 if key[-1]=='l' else -1
            cx=sign*np.interp(z,[10,31,46,64,76,91],[13.7,12.7,11.9,10.64,9.97,9.42])
            c=np.interp(z,[10,31,46,64,76,82,91],[-.45,-1.25,.45,2.65,2.05,.5,1.4])
            x=np.minimum(x,abs(cx)+.3)
            f=.55*f+.13*cr+.28*np.sin(2*z+.7*ang)*np.exp(-((z-46)/7)**2)
            fixed=(z>72)|(z<33)|(abs(z-46)<2)
        elif tag=='Mantle':
            # Front hem rises, sides round over the upper sleeve, back falls to the high waist.
            z=z+H**2*(ca*5.8+sa*1.35+.9*np.sin(5*ang))
            f=.6*f+(.2+1.06*H)*cr
            fixed=(H<.45)|((abs(sa)>.88)&(H<.8))
        elif tag=='Scarf':
            z=z-2.8*(ca+.3*sa)+.66*np.sin(3*ang+H*3)
            f=.32*f+.57*np.cos(13*H+2*ang)
            fixed=(H<.24)|(H>.8)
        else:
            f=.64*f+(.19+np.clip((96-z)/63,0,1)*1.28)*cr
            if tag=='Coat':z=z+np.clip((55-z)/20,0,1)*(5*ca-1.95*sa+1.07*np.sin(3*ang))
            fixed=(z>99)|((z>86)&(abs(sa)>.82))
        pos=np.stack([cx+(x+f)*sa,c+(y+f)*ca,z+field[...,1]*.52],axis=-1)
    pts=pos*.01
    faces=[]
    for row in range(h-1):
        for j in range(n if closed else n-1):
            r=row*n+j;s=row*n+(j+1)%n
            faces.extend([[r,s,s+n],[r,s+n,r+n]])
    tri=np.array(faces,dtype='i')
    density,ke,bend=fabrics[p['mat']]
    builder.add_cloth_mesh(pos=wp.vec3(0.,0.,0.),rot=wp.quat(0.,0.,0.,1.),scale=1.,vel=wp.vec3(0.,0.,0.),
        vertices=[wp.vec3(*x)for x in pts.reshape(-1,3)],indices=tri.flatten().tolist(),
        density=density,tri_ke=ke*2,tri_ka=ke*1.6,tri_kd=.00031,edge_ke=bend*6,edge_kd=.0015,particle_radius=.0027)
    grids[key]=pts;locks.extend(fixed.ravel().tolist());stitches[key]=field
    triangles[key]=tri
    stats[key]=dict(vertices=h*n,pins=int(fixed.sum()),sewn_nodes=int(mask.sum()),sewn_rms_mm=float(np.mean(delta**2)**.5*10))
np.savez_compressed(a/'SewnFit.npz',**grids);np.savez_compressed(a/'seam_delta_cm.npz',**stitches)
np.savez_compressed(a/'proxy_triangles.npz',**triangles)
builder.color(include_bending=True);model=builder.finalize()
model.soft_contact_ke=2.3e3;model.soft_contact_kd=.085;model.soft_contact_mu=.32
flags=model.particle_flags.numpy();flags[np.array(locks)]=int(newton.ParticleFlags.KINEMATIC)
model.particle_flags=wp.array(flags,dtype=model.particle_flags.dtype)
pipe=newton.CollisionPipeline(model,broad_phase='nxn',soft_contact_gap=.008)
solver=newton.solvers.SolverVBD(model=model,iterations=5,collision_pipeline=pipe,particle_enable_self_contact=True,
    particle_self_contact_margin=.0045,particle_self_contact_gap=.0035,particle_vertex_contact_buffer_size=64,particle_edge_contact_buffer_size=128)
state,new=model.state(),model.state();ctrl=model.control();hist=[]
for step in range(96):
    state.clear_forces();solver.step(state,new,ctrl,None,1/240.);state,new=new,state
    if step in (0,23,47,71,95):
        hist.append(state.particle_q.numpy().copy());print('VBD step',step+1,flush=True)
np.savez_compressed(a/'VBD_history.npz',positions=np.stack(hist),pinned=locks)
j=0
for key,initial in grids.items():
    last=hist[-1][j:j+initial.size//3].reshape(initial.shape);j+=initial.size//3
    if not np.isfinite(last).all():raise RuntimeError('bad VBD output '+key)
    diff=last-initial
    stats[key]['drape_rms_mm']=float(np.mean(diff**2)**.5*1000)
    # Retain gravity and seam folds within a graded fitting allowance, restrain unsupported cape shear.
    limit={'Mantle':.022,'Coat':.028,'Tunic':.011,'Scarf':.005}.get(key,.0065)
    vec=gaussian_filter(diff,[.52,.52,0],mode=['nearest','nearest' if key=='Coat' else 'wrap','nearest'])
    geometries[key]=(initial+vec*np.minimum(1,limit/np.maximum(np.linalg.norm(vec,axis=2,keepdims=True),1.e-7)))*100
np.savez_compressed(a/'draped_cm.npz',**geometries)
(a/'simulation.json').write_text(json.dumps(dict(fc_seconds=clock,steps=96,iterations=5,dt=1/240.,pieces=stats),indent=2))
print('VBD draped',j,'vertices')
