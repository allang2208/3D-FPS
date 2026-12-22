"""Transfer VBD displacement over the FC sewing surface, grade the hems and bind the pieces."""
from foundation import *
from layout import A
from scipy.ndimage import gaussian_filter
from scipy.interpolate import CubicSpline
from pathlib import Path
simulation=np.load(A/'VBD.npz')
native=np.load(A/'SewnFit.npz')
stand=np.load(A/'Arrangement.npz')
old=np.load(Path(os.environ['DN_R2'])/'Author/Tailoring.npz')
R2={p['name']:p for p in json.loads((Path(os.environ['DN_R2'])/'Author/tailoring.json').read_text())['parts']}
def unit(x):
    return x/np.maximum(.00001,np.linalg.norm(x,axis=-1,keepdims=True))
def limit(d,r):
    return d*np.minimum(1.,r/np.maximum(np.linalg.norm(d,axis=2),1.e-8))[...,None]
def blur(q,r,loop):
    return gaussian_filter(q,(r,r,0),mode=('nearest','wrap' if loop else 'nearest','nearest'))
def evalmap(q,t,u,closed):
    if closed:
        w=q.shape[1];q=np.pad(q,((0,0),(2,2),(0,0)),mode='wrap');col=2+u*w
    else:col=u*(q.shape[1]-1)
    return np.stack([map_coordinates(q[...,j],[t*(len(q)-1),col],order=3,mode='nearest') for j in range(3)],axis=-1)
def getdrape(key):
    g=native[key].copy();r,n=g.shape[:2];loop=R2[key]['closed']
    if key in simulation.files:
        flow=simulation[key+'_solved']-simulation[key]
        t,u=grid(n,r,loop);u=u/(2*pi)
        soft=evalmap(blur(flow,.48,loop),t,u,loop)
        dmax=.071 if key in ('Gown','Surcoat') else .044 if key.startswith('Sleeve') else .034
        g+=limit(soft,dmax)*.88
    return g
def edit(key):
    g=getdrape(key);loop=R2[key]['closed'];r,n=g.shape[:2]
    t,a=grid(n,r,loop);a=a-pi
    # Maintain narrow seam allowances in compression and a clean release below them.
    if key in ('Bodice','Sash','Yoke','Neck','Cap','Brow'):
        g=stand[key]+limit(g-stand[key],.0048 if key=='Bodice' else .0017)
        if key=='Bodice':
            g[...,1]-=.003*crest(47*t+2.3*np.sin(a*5)+np.sin(7*t))*np.cos(a)
        if key=='Yoke':
            g[...,2]-=.010*smooth(.93,1,t)
            # Guimpe stays continuous under the folded stock.
            radius=.0046*crest(46.*t+np.sin(6*a)+.6*np.cos(11*a))*smooth(1,.35,t)
            g[...,0]+=np.sin(a)*radius;g[...,1]-=np.cos(a)*radius
        if key=='Neck':
            rr=.0045*crest(31*t+np.sin(2*a+4*t))+.009*smooth(.375,.72,t)
            g[...,0]+=np.sin(a)*rr;g[...,1]-=np.cos(a)*rr
            # Feather the collar into the guimpe instead of sending the horizontal
            # stock edge right through the veil at the lateral clavicle.
            g[...,0]*=1.-.235*smooth(.47,1.,t)*np.sin(a)**2
            g[...,1]-=.023*(.5+.5*np.cos(a))**5*smooth(.74,1.,t)*(1-t)*3.
        if key=='Yoke':
            g[...,0]*=1.-.117*(np.sin(a)**4)
            g[...,1]-=.018*ridge((t-.43)/.34)*np.maximum(0.,np.cos(a))
    if key in ('Gown','Surcoat'):
        g=blur(g,.64,True)
        c=np.cos(a)
        # Smooth pressure valley at the belt. Set both layers from the same waist seam.
        fitted=stand[key].copy()
        rel=smooth(.026,.185,t)
        g=fitted+(g-fitted)*rel[...,None]
        if key=='Surcoat':
            # A separate outer layer, moved along the underlying skirt's radial support
            # only where the native simulation would eat up the lining allowance.
            u=np.arange(n)/n
            under=final['Gown']
            for i in range(n):
                row=under[:,round(i*len(under[0])/n)%len(under[0])]
                order=np.argsort(row[:,2])
                z=g[:,i,2]
                for_at_z=np.stack([np.interp(z,row[order,2],row[order,k]) for k in range(2)],1)
                direct=np.array([np.sin(a[0,i]),-np.cos(a[0,i])])
                shift=((for_at_z-g[:,i,:2])*direct).sum(1)+.007
                g[:,i,:2]+=np.maximum(0,shift[:,None])*direct
        # Bias folds, worn vertical channels and irregular torn ends; fabric slides along
        # the original warp, avoiding a noisy displacement in the whole skirt.
        amp=.0024+.008*t+.005*ridge((t-.18)/.14)
        ridges=amp*(.63*np.sin(22*a+2*np.sin(4*a)+2*t)+.48*np.sin(30*a+t*5+.8*np.cos(5*a)))
        ridges+=.0028*ridge((t-.084)/.09)*np.cos(94*t+np.cos(a*4)*3)
        ridges*=smooth(.026,.096,t)
        front=((1+c)*.5)**6
        g[...,0]+=ridges*np.sin(a);g[...,1]-=ridges*c
        rip=.02*np.sin(13*a+1.1)+.013*np.cos(37*a)+.007*np.sin(66*a+t)
        rip+=.116*crest(11*a+.86*np.sin(4*a))**4+.031*crest(25*a+1)**2
        g[...,2]+=t**9*rip*(.42 if key=='Gown' else .98)
        g[...,2]+=(.023*np.sin(28*a+.6)+.026*np.sin(47*a+.4)+.060*crest(56*a+.47)**2)*t**17
        if key=='Surcoat':
            # Distinct, long biased points with cut-back recesses for a layered silhouette.
            g[...,2]-=(.066*crest(a*5+.77)+.114*crest(7*a-1.1))*t**6
            g[...,0]+=.014*t**4*np.sin(a)
            g[...,1]-=.014*t**4*np.cos(a)
        if key=='Gown':
            g[...,2]+=front*t**6*.033
            rear=(.5-.5*np.cos(a))**2
            pool=smooth(.854,1.,t)*(1.-front**.42)
            g[...,1]+=rear*.142*t**8
            g[...,0]-=.198*rear*t**9
            g[...,0]+=.063*pool*np.sin(a)
            g[...,1]-=.052*pool*np.cos(a)
            foot=.005+.119*front+.015*front*np.sin(a*21)+.014*crest(18*a+.32)+.007*np.sin(9*a)
            g[...,2]=(1.-smooth(.845,.997,t))*g[...,2]+smooth(.845,.997,t)*(foot+(.997-t)*.28)
            g[...,2]+=.01*crest(a*17-t*8)*pool
            # The wet train pools along the stone; maintain curved selvages.
            g+=((blur(g,.58,True)-g)*pool[...,None])
        else:
            g[...,2]=g[...,2]*(1-.47*t**8)+.47*t**8*gaussian_filter1d(g[...,2],1.1,axis=1,mode='wrap')
        g[...,2]=np.maximum(.0048,g[...,2])
    if key.startswith('Sleeve'):
        side=1 if key.endswith('L') else -1
        g=blur(g,.68,True)
        t0=smooth(.36,.77,t);back=crest(a-2.22)
        pinch=.0097*ridge((t-.675)/.16)*crest(70*t+2.4*np.cos(2*a+1.34*t)+.8*np.cos(4*a))
        g[...,0]+=side*np.sin(a)*pinch
        g[...,1]-=np.cos(a)*pinch
        g[...,0]+=side*.014*t0*back
        g[...,2]+=smooth(.925,1,t)*(.014*np.sin(19*a)+.053*crest(9*a+.2))
        # Prop open the outer cuff at the forearm so the two exposed sleeves cannot
        # exchange layer order on the photographed side of the garment.
        cx=side*np.interp(g[...,2],[.944,1.03,1.112,1.207],[.369,.349,.315,.268])
        cy=np.interp(g[...,2],[.944,1.03,1.112,1.207],[.007,.023,.039,.054])
        dx=g[...,0]-cx;dy=g[...,1]-cy
        distance=np.maximum(.006,np.hypot(dx,dy))
        keep=np.interp(g[...,2],[.92,.98,1.048,1.124,1.196],[.059,.063,.07,.078,.08])
        extra=smooth(.865,1.006,g[...,2])*smooth(1.248,1.18,g[...,2])*np.maximum(0,keep-distance)
        g[...,0]+=dx/distance*extra;g[...,1]+=dy/distance*extra
        g[...,0]+=side*.016*smooth(.74,.97,t)*np.sin(a)
        g[...,1]-=.012*smooth(.67,.98,t)*np.cos(a)
        wr=.012*ridge((t-.67)/.245)*crest(54*t+2.15*np.sin(2*a-4*t)+.86*np.sin(6*a))
        g[...,0]+=wr*side*np.sin(a);g[...,1]-=wr*np.cos(a)
        waterfall=(.5+.5*np.cos(a-2.15))**1.3
        g[...,2]-=.091*waterfall*smooth(.75,1,t)
    if key in ('Veil','Cape'):
        g=blur(g,.41,False)
        g=stand[key]+limit(g-stand[key],(.002+.039*smooth(.19,.6,t)))
        delta=.0115*np.sin(9*a+.48*np.cos(8*t))+.004*np.cos(15*a+2*t)
        g[...,1]+=delta*smooth(.25,.8,t)
        if key=='Veil':
            g[...,0]*=1.+.039*ridge((t-.38)/.11)
            g[...,1]+=.033*smooth(.225,.534,t)*np.cos(a*.49)
            g[...,1]-=.016*smooth(.2,.55,t)*np.abs(a/pi)**5
            g[...,0]*=1.+.024*smooth(.2,.52,t)
            g[...,2]+=.007*np.sin(6*a)*t**3
            g[...,0]-=.011*np.sin(a*.53)*np.exp(-((t-.19)/.127)**2)
            # Align the two selvages that meet at the crown.
            count=round(r*.082)
            g[:count,0]=g[:count,-1]=(g[:count,0]+g[:count,-1])*.5
        if key=='Cape':
            g[...,0]*=1.-.093*ridge((t-.175)/.19)
            g[...,2]+=.02*t**7*np.cos(17*a)
    return g
final={}
for k in ['Gown','Surcoat','Bodice','Neck','CuffL','CuffR','SleeveL','SleeveR','Sash','Yoke','Cap','Brow','Cape','Veil']:
    final[k]=edit(k)
# Seat the short collar against the pelerine and the guimpe against the underlying bodice.
# Match their radial envelope over the entire height of the folded return, not just its tips.
for top,base,clear in [('Yoke','Bodice',.0056),('Neck','Yoke',.0048)]:
    g=final[top];inner=final[base];t,a=rings(g.shape[1],len(g))
    if top=='Neck':
        g[:,:,2]+=.019*t**2
        g[:,:,0]*=(1.-.095*t**2)
    for j in range(g.shape[1]):
        k=round(j*inner.shape[1]/g.shape[1]);direction=np.array([np.sin(a[0,j]),-np.cos(a[0,j])])
        height=g[:,j,2];current=g[:,j,:2]@direction
        target=current.copy()
        for kk in range(k-1,k+2):
            section=inner[:,kk%inner.shape[1]]
            hh=section[:,2];order=np.argsort(hh)
            rr=np.interp(height,hh[order],section[order,:2]@direction)
            target=np.maximum(target,np.where(height<hh.max()+.003,rr+clear,current))
        g[:,j,:2]+=((target-current)[:,None]*direction)
    g[:]=blur(g,.54,True)
# Match the waist and give the sash a continuous supporting band on top of the upper dress.
for k in ['Gown','Surcoat']:
    g=final[k];t,a=rings(g.shape[1],len(g))
    target=surface(np.full_like(t,1.246),a,.008+(.004 if k=='Surcoat' else 0))
    g+=((target[0]-g[0])[None,...])*(1.-smooth(0.,.105,t))[...,None]
g=final['Bodice'];t,a=rings(g.shape[1],len(g))
target=surface(np.full_like(t,1.246),a,.008)
g+=(target[-1]-g[-1])[None,...]*smooth(.791,1.,t)[...,None]
# Wrap against the local outward envelope of all three layers. Sample by height and angle.
sa=final['Sash'];t,a=rings(sa.shape[1],len(sa));z=sa[...,2]
for col in range(sa.shape[1]):
    direct=np.array([np.sin(a[0,col]),-np.cos(a[0,col])])
    ref=sa[:,col,:2]@direct;maxr=ref.copy()
    for base in ['Bodice','Gown','Surcoat']:
        v0=final[base]
        j=round(col*v0.shape[1]/sa.shape[1])
        for jj in (j-1,j,j+1):
            section=v0[:,jj%v0.shape[1]]
            h=section[:,2];order=np.argsort(h)
            r=np.interp(z[:,col],h[order],section[order,:2]@direct)
            maxr=np.maximum(maxr,np.where((z[:,col]>=h.min()-.004)&(z[:,col]<h.max()+.004),r+.004,ref))
    sa[:,col,:2]+=(maxr-ref)[:,None]*direct
sa[:]=blur(sa,.76,True)
pleat=.0033*crest(31*t+2.13*np.sin(a-.5)+np.cos(3*a+2*t))+.0019
sa[...,0]+=pleat*np.sin(a);sa[...,1]-=pleat*np.cos(a)
for k,g in final.items():
    par=R2[k]
    region='torso'
    if k.startswith(('Cuff','Sleeve')):region='sleeve'
    if k in ('Gown','Surcoat'):region='skirt'
    if k in ('Brow','Cap'):region='head'
    if k in ('Veil','Cape'):region='veil'
    side=(1 if k.endswith('L') else -1) if region=='sleeve' else 0
    add(k,g,par['material'],par['closed'],region,old[k+'_free'],par['thickness'],side)
np.savez_compressed(A/'Tailoring.npz',**arrays)
np.savez_compressed(A/'Skirt.npz',cage=simulation['Gown_solved'],rest=simulation['Gown'])
(A/'tailoring.json').write_text(json.dumps(dict(parts=parts,bones=bones,scale=S,transfer=counts,rig='Temporary garment fitting, no motion transfer'),indent=2))
print('Bound',len(parts),'pieces from sewn and layered solution')
