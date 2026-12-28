"""Reopen just the skirt and the vented lower coat from the approved R8 pattern."""
import os,sys,shutil,json,runpy
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter1d
kit=Path(__file__).resolve().parents[1]
root=Path(os.environ['DN_WORK']);a=root/'Author';old=root.parent/'R8'
sys.path.insert(0,str(kit))
from loom import unit
def ease(v):
    v=np.clip(v,0,1)
    return v*v*(3-2*v)
def bell(x):return np.exp(-x*x)
def axes(p,closed):
    return np.meshgrid(np.linspace(0,1,len(p)),np.linspace(0,1,p.shape[1],endpoint=not closed),indexing='ij')
def face(p,closed):
    d=np.roll(p,-1,1)-np.roll(p,1,1) if closed else np.gradient(p,axis=1)
    return unit(np.cross(d,np.gradient(p,axis=0)))
def refine(p,shape,closed):
    h,s=axes(np.empty(shape[:2]),closed)
    x=s*(p.shape[1] if closed else p.shape[1]-1)
    if closed:
        p=np.pad(p,((0,0),(3,3),(0,0)),mode='wrap');x+=3
    return np.stack([map_coordinates(q,[h*(len(p)-1),x],order=3,mode='nearest')for q in p.transpose(2,0,1)],2)
starts={'Tunic':38,'Coat':51}
specs={}
def sculpt(key,p):
    closed=key=='Tunic'
    h,s=axes(p,closed);phi=s*2*np.pi
    wave=np.sin(phi);front=np.maximum(np.cos(phi),0.)
    delta=np.zeros_like(p)
    N=face(p,closed)
    if closed:
        # Deepest at the leading centre panel. The two side folds die out under the coat.
        t=ease((h-.22)/.76)
        phase=14.*phi+.13*np.sin(phi*3.0+.8)+.22*np.sin(h*4.+phi)
        ridge=(.5+.5*np.cos(phase))**1.55
        rise=t*(.31+1.36*ridge+.18*np.sin(5*phi+.82))*front**3.5
        delta+=rise[...,None]*N
        delta[:,:,2]-=t*front**4*(2.55+2.45*bell(wave/.348)+.48*ridge)
        delta[:,:,0]+=.45*t*wave*front**4
    else:
        # Bring the outer tips toward the knees without making a wider bell.
        t=ease((h-.31)/.68);outside=np.minimum(s,1-s)
        lead=bell(outside/.158)
        ripples=np.cos(15*phi+.88*h+.4*np.sin(4*phi))+.37*np.sin(25*phi-1.4*h)
        rise=t*(.41+.42*ripples+.31*np.sin(6*phi+.65))*ease((.26-outside)/.25)
        rise+=t*(1-lead)*(.39+.4*np.cos(12*phi+1.4*h)+.32*np.sin(17*phi-2*h))
        delta+=N*rise[...,None]
        delta[:,:,0]-=np.sign(p[:,:,0])*t*2.52*bell(outside/.057)
        delta[:,:,1]+=t*lead*(.46+.21*np.sin(4.3*phi+1.1*h))
        delta[:,:,2]-=t*(lead*(3.25+1.45*np.cos(5*phi))+.53*np.sin(7*phi-.46))
        # Shape the back into two folded tails with a shallow central upturn.
        delta[:,:,2]+=4.14*ease((h-.61)/.39)*bell((s-.5)/.045)
        delta[:,:,1]-=.98*t*bell((s-.5)/.081)
    return p+delta
def draft():
    for k in ('Author','Game','Logs','Pattern','Maps','Overlays/Pattern','Overlays/Logs'):
        (root/k).mkdir(exist_ok=True,parents=True)
    for f in ('rig.json','form.npz','measure.json','motion.json','atlas.json'):
        shutil.copy2(old/'Author'/f,a/f)
    shutil.copy2(old/'Pattern/forms.json',root/'Pattern/forms.json')
    # Keep every unaffected map byte-identical. Only the two cloth charts will be rebaked.
    for f in (old/'Game').glob('*.png'):shutil.copy2(f,root/'Game'/f.name)
    initial=dict(np.load(old/'Author/tailored.npz'))
    blocks={};support={'Leg_'+side:initial['Leg_'+side] for side in 'lr'}
    for k,j in starts.items():
        p=sculpt(k,initial[k][j:])
        blocks[k]=p
        support[k]=p;support[k+'_w']=initial[k+'_w'][j:]
        nr,nc=p.shape[:2];closed=k=='Tunic'
        samples=p[np.rint(np.linspace(0,nr-1,6 if closed else 9)).astype(int)]
        sweep=np.diff(samples,axis=1) if not closed else np.roll(samples,-1,1)-samples
        gap=0. if closed else .176
        radius=np.linalg.norm(sweep,axis=-1).sum(1)/(np.pi*2*(1.-gap))
        radius=gaussian_filter1d(radius,.76)
        tape=np.linalg.norm(np.diff(samples,axis=0),axis=-1).mean(1)
        vertical=np.r_[0,np.cumsum(np.sqrt(np.maximum(.81,tape**2-np.diff(radius)**2)))]
        drop=np.r_[0,np.cumsum(np.hypot(np.diff(vertical),np.diff(radius)))]
        specs[k]=dict(stations=np.stack([vertical,radius,radius,vertical*0],1).tolist(),
                      drop=drop.tolist(),outer=radius.tolist(),panels=8 if closed else 10,
                      mat='Twill' if closed else 'Linen',ease=1.018 if closed else 1.026,gap=gap,base=k)
    np.savez_compressed(a/'drape_blocks.npz',**blocks)
    np.savez_compressed(a/'support.npz',**support)
    (root/'Overlays/Pattern/forms.json').write_text(json.dumps(specs,indent=2))
def finish():
    from finish_weights import interpolate
    low=dict(np.load(old/'Author/tailored.npz'));high=dict(np.load(old/'Author/high.npz'))
    sewn=np.load(a/'layers.npz');support=np.load(a/'support.npz')
    for key,j in starts.items():
        closed=key=='Tunic'
        q=low[key];p=support[key];h,s=axes(p,closed)
        # Use the settled shape on the free side of each seam. Above it the R8 layers are fixed.
        mix=ease((h-(.2 if closed else .32))/.47)
        target=p+(sewn[key]-p)*(.39*mix[...,None])
        if not closed:
            # Round the two compressed side folds and make room under the R8 book bag.
            x,y,z=target.transpose(2,0,1)
            release=ease((h-.236)/.467)*ease(np.minimum(s,1-s)*31.)
            target+=(gaussian_filter1d(target,1.62,axis=1,mode='nearest')-target)*(.685*release[...,None])
            bag=ease((x-14)/6)*ease((y-5)/7)*bell((z-77.9)/5.64)*ease((h-.15)/.26)
            x-=1.14*bag;y-=.876*bag
            # A pair of converging tailored folds defines the back without flaring sideways.
            z+=.23*np.cos(s*22*np.pi)*release
            y-=.54*release*(bell((s-.442)/.025)+bell((s-.558)/.025))
            if (a/'bias.json').is_file() and 'neutral' not in sys.argv:
                proposal=json.loads((a/'bias.json').read_bytes())
                y-=proposal.get('relief',0.)*ease((h-.39)/.45)*ease((.362-abs(s-.5))/.19)
        delta=target-q[j:]
        full=np.zeros_like(q);full[j:]=delta
        low[key]=q+full
        low[key+'_w'][j:]=interpolate(low[key+'_w'][j:],sewn[key+'_w'],.43*mix)
        if not closed:
            # Size the lower binding against the stored stance and movement envelopes.
            names=[k['name']for k in json.loads((a/'rig.json').read_bytes())['bones']]
            trim=low[key+'_w'][j:]
            settings=json.loads((a/'bias.json').read_bytes()) if (a/'bias.json').is_file() and 'neutral' not in sys.argv else {'amount':0.,'length':.55}
            strength=settings['amount']*ease((h-settings['length'])/.35)*ease((.437-abs(s-.5))/.16)
            for side in 'lr':
                src=names.index('calf_'+side);dst=names.index('thigh_'+side)
                ids=trim[:,:,:,0]
                weights=trim[:,:,:,1]
                amount=(weights*(ids==dst)).sum(axis=2)*strength*(ids==src).any(axis=2)
                weights+=((ids==src).astype(float)-(ids==dst).astype(float))*amount[:,:,None]
        hi=high[key]+refine(full,high[key].shape,closed)
        h,s=axes(hi,closed);phi=2*np.pi*s
        fall=ease((h-.73)/.2)
        # Broad tension changes with the cut; only the thread-level relief lives in normals.
        fine=.023*np.cos(45*phi+.8*np.sin(12*h+4*phi))+.018*np.sin(119*h+2.4*np.sin(15*phi))
        fine+=.079*bell((h-.982)/.0037)-.042*bell((h-.967)/.0039)
        high[key]=(hi+face(hi,closed)*(fine*fall)[...,None]).astype('f')
    np.savez_compressed(a/'tailored.npz',**low)
    np.savez_compressed(a/'high.npz',**high)
if __name__=='__main__':
    if sys.argv[1]=='draft':draft()
    if sys.argv[1]=='finish':finish()
    if sys.argv[1]=='solve':
        runpy.run_path(str(kit/'Atelier/overlay.py'),init_globals=dict(support_cut=a/'support.npz',hem_cut=True))
        finish()
