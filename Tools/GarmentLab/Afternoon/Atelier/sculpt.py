"""Fitted garment to high-frequency turnbacks. Preserve original seams, body anchors and clearance blocks."""
import os,sys,numpy as np,json
from pathlib import Path
from scipy.ndimage import gaussian_filter,map_coordinates
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import root,a,g,charts,unit
fitted=root.parent/'R4/Author'
original=np.load(globals().get('support_cut',fitted/'tailored.npz'));layers=np.load(a/'layers.npz')
result={};high={}
def smooth(t):
    v=np.clip(t,0,1)
    return v*v*(3.-2*v)
def ring(x):return np.concatenate((x,x[:,:1]),1)
def normal(p,closed):
    tangent=np.roll(p,-1,1)-np.roll(p,1,1) if closed else np.gradient(p,axis=1)
    return unit(np.cross(tangent,np.gradient(p,axis=0)))
def uv(p,closed):
    return np.meshgrid(np.linspace(0,1,len(p)),np.linspace(0,1,p.shape[1],endpoint=not closed),indexing='ij')
def supersample(p,closed,factor):
    scale=(factor*(len(p)-1)+1,factor*(p.shape[1] if closed else p.shape[1]-1)+(0 if closed else 1))
    H,S=np.meshgrid(np.linspace(0,len(p)-1,scale[0]),np.linspace(0,p.shape[1] if closed else p.shape[1]-1,scale[1],endpoint=not closed),indexing='ij')
    if closed:p=np.pad(p,((0,0),(3,3),(0,0)),mode='wrap');S+=3
    return np.stack([map_coordinates(q,[H,S],order=3,mode='nearest') for q in p.transpose(2,0,1)],2)
def relief(p,key,closed):
    H,S=uv(p,closed);angle=S*2*np.pi
    x,y,z=p.transpose(2,0,1)
    segments={'Shawl':8,'Coat':8,'Tunic':6,'Mantle':8,'Scarf':4}.get(key,4)
    d=np.abs((S*segments+.5)%1-.5)
    edge=np.minimum(H,1-H)
    height=.016*np.sin(198*H+3*np.cos(14*angle))+.012*np.cos(61*angle+2.9*np.sin(33*H))
    height+=.057*np.exp(-(d/.020)**2)-.034*np.exp(-((d-.039)/.016)**2)
    if key=='Coat':
        height+=.092*np.cos(angle*31+H*11+1.4*np.sin(H*14))*smooth((H-.47)/.36)
        height+=.053*np.sin(z*3.2+angle*2)*np.exp(-((z-106.)/12)**2)
        height+=.08*np.exp(-((np.minimum(S,1-S)-.022)/.0038)**2)
    if key in ('Shawl','Mantle','Scarf'):
        height+=.074*np.sin(41*H+5*angle+np.sin(9*angle))*np.exp(-((H-.72)/.36)**2)
        height+=.063*np.exp(-((edge-.03)/.014)**2)
    if key.startswith('Sleeve'):
        height+=.127*np.cos(132*H+2*np.sin(3*angle)+angle)*np.exp(-((H-.58)/.134)**2)
    if key.startswith('Leg'):height+=.113*np.sin(112*H+1.6*np.sin(3*angle)+angle)*np.exp(-((H-.804)/.15)**2)
    return (p+normal(p,closed)*height[...,None]).astype('f')
for name in [*charts,'Shawl','Turn_l','Turn_r']:
    table=layers if name in layers else original
    p=table[name].copy();wt=table[name+'_w'].copy()
    closed=name!='Coat'
    H,S=uv(p,closed);angle=2*np.pi*S
    N=normal(p,closed);x,y,z=p.transpose(2,0,1)
    if name=='Mantle':
        # Scalloped bias hem. Only the lower portion is loose; the fitted yoke stays in place.
        wave=smooth((H-.37)/.63)
        sweep=1.95*np.sin(angle+.41)+.79*np.sin(4*angle+1.3)+.38*np.sin(7*angle)
        drape=wave*(.26+.38*np.sin(9*angle+3.1*H)+.16*np.sin(16*angle-2.13*H))
        p+=N*drape[...,None]
        if 'overhang' not in globals():p[:,:,2]-=(1.72+1.46*np.sin(angle)**2+sweep)*wave
        p[:,:,2]+=smooth((H-.91)/.09)*(.165*np.sin(37*angle)+.088*np.sin(16*angle))
    elif name=='Shawl':
        # Lift from the VBD surface onto the folded shoulder while preserving the angular pin gather.
        shell=result['Mantle'];t=np.sin(angle);ca=np.cos(angle)
        arc=np.arctan2(np.sin(angle+.325),np.cos(angle+.325))
        clamp=np.exp(-(arc/.26)**2)
        top=.064+.068*np.sin(angle-.92)**2
        drop=.635+.185*t-.105*np.cos(2*angle)+.22*clamp+.124*np.maximum(-ca,0)**4+.061*np.sin(3*angle+.4)
        if 'overhang' in globals():
            drop=overhang(angle)
            top=.048+.053*np.sin(angle-1)**2
        height=top+H*(np.clip(drop,.4,.973)-top)
        coord=[height*(len(shell)-1),np.broadcast_to(np.arange(shell.shape[1]),height.shape)]
        def get(mesh):
            return np.stack([map_coordinates(f,coord,order=1,mode='nearest') for f in mesh.transpose(2,0,1)],2)
        base=get(shell);axis=unit(get(normal(shell,True)))
        blocks=np.load(a/'drape_blocks.npz')['Shawl']
        delta=np.clip(np.sum((p-blocks)*normal(blocks,True),2),-.26,1.3)
        ridge=(.5+.5*np.cos(11.8*H+2.0*arc+.78*np.sin(4*angle)))**2
        folds=.35+.34*delta+(.53+.4*H)*(1-clamp*.85)*ridge
        offset=folds*smooth(H/.17)+.20
        if 'overhang' in globals():
            offset=.385+smooth(H/.21)*(.24+.25*delta+.93*ridge*(1.-.7*clamp))
        p=base+offset[...,None]*axis
        p[:,:,2]+=.17*np.sin(27*angle+.2)*smooth((H-.8)/.2)
    elif name.startswith('Turn_'):
        shell=result['Sleeve_'+name[-1]]
        coords=[(.806+.187*H)*(len(shell)-1),S*shell.shape[1]]
        base=np.stack([map_coordinates(c,coords,order=1,mode='grid-wrap')for c in shell.transpose(2,0,1)],2)
        delta=np.clip(np.sum((p-base)*N,2),.09,.59)
        p=base+unit(normal(base,True))*(.16+.71*delta+.21*np.exp(-((H-.09)/.14)**2)+.15*np.sin(2*angle+1.)**2)[...,None]
    elif name=='Scarf':
        if 'roll_collar' in globals():
            p=roll_collar(p,H,angle)
            N=normal(p,True)
        p+=N*(.11+.21*np.sin(np.pi*H)**2*np.sin(16*H+1.5*np.sin(2*angle)+angle))[...,None]
    elif name.startswith('Sleeve'):
        crease=np.exp(-((H-.565)/.142)**2)
        stack=np.exp(-((H-.746)/.081)**2)
        p+=N*(.16*crease+.28*crease*np.sin(H*67+np.sin(angle*2)*2.2)+stack*(.17+.24*np.sin(H*71+angle)))[...,None]
        if 'overhang' in globals():
            fold=(.5+.5*np.cos(65*H+np.sin(2*angle+H)+2.27*np.sin(angle+.63)))**3
            p+=N*(.46*fold*np.exp(-((H-.663)/.113)**2))[...,None]
    elif name.startswith('Leg'):
        puff=smooth((H-.64)/.145)*(1-smooth((H-.81)/.052))
        p+=N*(puff*(.42+.31*np.sin(63*H+2*angle)+.16*np.sin(85*H+angle)))[...,None]
    elif name=='Coat':
        fall=smooth((H-.51)/.38)
        pleat=.43*np.cos(angle*12+.54*np.sin(7*H)+.9)+.36*np.sin(angle*18+H*6)
        lower=fall*(.38+pleat)
        darts=.14*np.exp(-((z-106)/6.5)**2)*np.sin(2.5*z+.81*x)
        p+=N*(lower+darts)[...,None]
        p[:,:,2]+=fall*(.31*np.sin(9*angle)+.15*np.cos(21*angle))
    if globals().get('finish_fit'):p=finish_fit(name,p,H,angle)
    result[name]=p;result[name+'_w']=wt
    high[name]=relief(supersample(p,closed,4),name,closed)
if 'seat_neck' in globals():
    seat_neck(result)
    high['Scarf']=relief(supersample(result['Scarf'],True,4),'Scarf',True)
np.savez_compressed(a/'tailored.npz',**result)
np.savez_compressed(a/'high.npz',**high)
print('Sculpted',len(high),'pieces',sum(q.shape[0]*q.shape[1] for q in high.values()),'sample points')
