"""R3 fit landmarks, collision shell and handling coordinates. No final render surfaces in this file."""
from foundation import *
from layout import A, OUT,table
from pathlib import Path
prev=Path(os.environ['DN_R2'])
old=np.load(prev/'Author/Tailoring.npz')
pieces={p['name']:p for p in json.loads((prev/'Author/tailoring.json').read_text())['parts']}
# Lower-resolution collision mannequin for offline cloth only. Retain original for final master.
shells=[]
def hull(g):
    l,n,_=g.shape;idx=np.arange(l*n).reshape(l,n)
    triangles=[]
    for i in range(l-1):
        for j in range(n):
            m=(j+1)%n
            triangles.extend([[idx[i,j],idx[i+1,j],idx[i+1,m]],[idx[i,j],idx[i+1,m],idx[i,m]]])
    for j in range(1,n-1):
        triangles += [[0,j,j+1],[idx[-1,0],idx[-1,j+1],idx[-1,j]]]
    obj=trimesh.Trimesh(vertices=g.reshape(-1,3),faces=triangles,process=False)
    obj.fix_normals();shells.append(obj)
t,a=rings(30,47);hull(surface(1.894-t*1.01,a,-.002))
for side in [1,-1]:
    t,a=rings(14,15)
    z,x,y,rx,ry=keys(t,[(0,1.56,.155,.05,.035,.045),(.14,1.48,.17,.061,.047,.06),(.53,1.25,.259,.055,.04,.04),(.83,1.068,.334,.031,.035,.032),(1,.951,.366,.011,.03,.032)])
    hull(np.stack([x*side+rx*np.sin(a),y-ry*np.cos(a),z],-1))
    z,x,rx,ry=keys(t,[(0,.99,.09,.092,.101),(.4,.641,.09,.06,.066),(.62,.417,.1,.061,.062),(1,.033,.107,.04,.035)])
    hull(np.stack([x*side+rx*np.sin(a),.033-ry*np.cos(a),z],-1))
coll=trimesh.util.concatenate(shells)
np.savez(A/'form.npz',v=coll.vertices,tri=coll.faces.astype(np.int32))
coll=trimesh.util.concatenate([shells[0],shells[2],shells[4]])
with (OUT/'Pattern/Form.obj').open('w') as out:
    np.savetxt(out,coll.vertices[:,[0,2,1]]*[1,1,-1],fmt='v %.7f %.7f %.7f')
    np.savetxt(out,coll.faces+1,fmt='f %i %i %i')
# Dress stand pins govern waist, nape, shoulder and wrist gathers only.
def skirt(t,a,outer):
    psi=a+.049*np.sin(2*a+3*t)+.025*np.cos(a*5+5*t)
    low=((1.-np.cos(a))*.5)**1.9
    front=((1+np.cos(a))*.5)**6
    h=.024+.114*front+.012*np.sin(7*a)+.013*np.cos(3*a+.7)-.016*low
    if outer:h=.405+.141*np.sin(2*a+.9)+.06*np.sin(5*a)+.025*np.sin(11*a+1.)
    z=1.241-(1.241-h)*t
    f=17*psi+.44*np.sin(7*a+t*4)
    crease=(.68*np.sin(f)+.235*np.sin(f*2-.47)+.35*np.cos(11*psi+1.3)+.21*np.sin(26*psi-.5))
    full=(1.241-z)/1.22
    r=(.0038+.017*full**.71)*crease
    upper=surface(np.clip(z,.846,1.25),a,.008+.011*smooth(.02,.22,full)+r)
    train=full**7*(low*.178+.242*crest(a+2.14))
    flare=full**6*.042
    fall=np.stack([(.19+.099*full+flare+r)*np.sin(a)-.23*train,.025-(.129+.105*full+.041*full**5+r)*np.cos(a)+train,z],-1)
    u=smooth(.168,.34,full)[...,None]
    g=upper*(1-u)+fall*u
    if outer:
        w=.007+.016*smooth(.05,.3,full)+t**5*.018
        g[...,0]+=w*np.sin(a);g[...,1]-=w*np.cos(a)
    g[...,2]=z
    return g
blocks={}
for key,part in pieces.items():
    g=old[key].copy()/S;t,a=grid(g.shape[1],len(g),part['closed']);a=a-pi
    if key in ('Gown','Surcoat'):g=skirt(t,a,key=='Surcoat')
    if key=='Sash':
        g[...,0]*=1.088;g[...,1]=.009+(g[...,1]-.009)*1.13
    if key=='Bodice':
        m=1.-.041*smooth(.745,.876,t)
        g[...,0]*=m;g[...,1]=.01+(g[...,1]-.01)*m
    if key=='Yoke':g[...,1]-=.012*np.cos(a)
    if key=='Neck':g[...,2]+=.0025
    if key in ('Veil','Cape'):
        # off-axis single-point back fall, more break over the shoulders
        u=a/pi
        g[...,1]+=.012*smooth(.3,.72,t)*np.sin(12*a+t*1.5)
        g[...,2]-=.052*(1.-u*u)*t**2
        if key=='Veil':g[...,2]+=ridge(u/.28)*.012*t
    if key.startswith('Sleeve'):
        side=1 if key.endswith('L') else -1
        trim=smooth(.68,1,t)
        g=gaussian_filter1d(g,1.25,axis=1,mode='wrap')
        g[...,0]+=side*trim*(.013+.019*np.sin(a))
        g[...,1]+=trim*.017
        g[...,2]-=trim*(.064+.076*crest(a-2.)+.022*np.cos(6*a))
    blocks[key]=g
np.savez(A/'Arrangement.npz',**blocks)
print('Mannequin and pattern placement saved',len(blocks))
