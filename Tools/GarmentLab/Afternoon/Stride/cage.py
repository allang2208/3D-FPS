"""Shared waist field and knee release. Authoring dimensions are centimetres in Kaitlin bind space."""
from pathlib import Path
import numpy as np,os,json
root=Path(os.environ['DN_WORK']);a=root/'Author';prior=Path(os.environ.get('AF_PREVIOUS',root.parent/'R9'))
original=np.load(prior/'Author/tailored.npz')
rig=json.loads((a/'rig.json').read_bytes());names=[b['name'] for b in rig['bones']]
keys=['pelvis','thigh_l','thigh_r','calf_l','calf_r','spine_01','spine_02','spine_03']
bones=np.array([names.index(n) for n in keys])
def ease(t):
    t=np.clip(t,0,1);return t*t*(3-2*t)
def bell(t):return np.exp(-t*t)
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-9)
def unpack(w):
    return np.stack([np.sum(w[...,1]*(w[...,0]==b),axis=-1)for b in bones],-1)
def pack(q,n=6):
    ids=np.argsort(-q,axis=-1)[...,:n]
    values=np.maximum(0,np.take_along_axis(q,ids,axis=-1))
    return np.stack([bones[ids],values/np.maximum(values.sum(-1,keepdims=True),1.e-9)],axis=-1)
def surface(key):
    return original[key].astype('f'),unpack(original[key+'_w']).astype('f')
def joint(q,x,y,z,config):
    # Share the same waist transition in space rather than assigning it by row number on two differently cut garments.
    start=config.get('start',102.0);span=config.get('span',27.)
    front=ease((y+4.)/12.)
    split=config.get('split',7.4)
    l=.5+.5*np.tanh(x/(split*.57))
    b=ease((start-z)/span)
    b=(1-config.get('linear',.6))*b+config.get('linear',.6)*np.clip((start-z)/span,0,1)
    b*=.965
    k=config.get('front_lift',.0)*front*bell((z-87.)/8.)
    p=np.zeros_like(q)
    p[...,0]=1-b-k
    p[...,1]=l*b;p[...,2]=(1-l)*b;p[...,3]=l*k;p[...,4]=(1-l)*k
    # Share the trunk rotation under the waist strap as well. Keep a C1 falloff at the ribs.
    p[...,5]=.27*ease((z-97.3)/5.0)*(1.-.58*ease((z-102.9)/4.4))
    p[...,6]=.508*ease((z-97.4)/6.3)
    p[...,7]=.096*ease((z-98.)/5.)+.257*ease((z-102.5)/5.)
    p[...,0]-=p[...,5:].sum(-1)
    influence=ease((107.35-z)/3.8)*ease((z-63.)/9.)
    blend=config.get('front',1.)*front+config.get('rear',1.)*(1.-front)
    return q+(p-q)*(influence*blend)[...,None]
def controls(base,key,config):
    P,W=base
    if config.get('legacy'):return P,W
    p=P.copy()
    x=P[...,0];y=P[...,1];z=P[...,2]
    front=ease((y+4.)/12.)
    back=ease((-y-1.)/8.)
    q=joint(W,x,y,z,config)
    if key=='Tunic' and 'split_under' in config:
        lower=joint(W,x,y,z,dict(config,split=config['split_under'],front_lift=0.))
        q+=(lower-q)*ease((85.-z)/6.)[...,None]
    # Support the two layers over the iliac crest so they do not collapse
    # into the thigh on a forward lean. The belt and both hem edges stay put.
    side=ease((abs(x)-10.)/8.)
    release=bell((z-85.)/5.85)*side
    p[...,0]+=config.get('hip_ease',.47)*np.sign(x)*release
    p[...,1]+=config.get('hip_ease',.47)*.55*np.tanh((y-1.)/3.5)*release
    if key=='Tunic':
        # The centre back sits between the two thigh pivots. Hold a little cloth out behind it.
        p[...,1]-=config.get('seat',1.08)*back*bell(x/6.)*ease((88.-z)/11.)
        p[...,1]+=config.get('ease',.29)*front*bell((z-84.)/7.)
        release=back*bell(x/7.2)*ease((84.-z)/9.)
        p[...,2]+=config.get('vent',0.)*release
        anchor=config.get('bias',0.)*release
        q[...,0]+=anchor*(q[...,1]+q[...,2])
        q[...,1:3]*=1.-anchor[...,None]
        separation=config.get('seat_split',0.)*release
        combined=q[...,1]+q[...,2]
        q[...,1]+=separation*(combined*(.5+.5*np.tanh(x/1.43))-q[...,1])
        q[...,2]=combined-q[...,1]
        # Small amounts of forward knee travel tension the centre apron as a leg swings.
        # The two thighs continue to drive the edges independently.
        lower=ease((83.2-z)/9.)
        pivot=bell(x/6.5)*lower
        for region,width,follow in [(front,config.get('front_width',4.),config.get('tow',.0)),
                                    (back,config.get('back_width',4.),config.get('rear_tow',0.))]:
            u=pivot*region
            combined=q[...,1]+q[...,2]
            q[...,1]+=u*(combined*(.5+.5*np.tanh(x/width))-q[...,1])
            q[...,2]=combined-q[...,1]
            for thigh,calf in [(1,3),(2,4)]:
                advance=q[...,thigh]*(u*follow)
                q[...,thigh]-=advance;q[...,calf]+=advance
        p[...,1]+=pivot*(front*config.get('bow',0.)-back*config.get('rear_bow',0.))
        p[...,2]+=pivot*front*config.get('notch',0.)
    if key=='Coat':
        p[...,1]-=config.get('yoke',.42)*back*bell(x/11.)*bell((z-84.)/7.)
        p[...,1]+=config.get('stand',.40)*front*bell((z-89.)/7.)
        # Shift only the unsupported lower edge. Keep the front panels open and preserve the front embroidery.
        focus=back*ease((72.-z)/15.)*ease((23.-abs(x))/9.)
        p[...,1]-=config.get('lift',.0)*focus
        p[...,2]+=config.get('rise',0.)*focus
        share=config.get('knee',.0)
        if share:
            for u,v in ((1,3),(2,4)):
                portion=share*focus*q[...,u if share>=0 else v]
                q[...,u]-=portion
                q[...,v]+=portion
        k=config.get('split_tail',0.)
        if k:
            portion=.5+.5*np.tanh(x/1.56)
            for u,v in ((1,2),(3,4)):
                combined=q[...,u]+q[...,v]
                q[...,u]+=k*focus*(combined*portion-q[...,u])
                q[...,v]=combined-q[...,u]
        # The broad rear fold is suspended from the pelvis. Its bottom follows
        # the legs less than the open side seams do, allowing the knees to tuck under.
        suspended=ease((-y+config.get('tail_edge',.8))/config.get('tail_arc',11.))*ease((config.get('tail_top',78.)-z)/config.get('tail_run',22.))
        carry=suspended*config.get('tail_carry',0.)
        q*=1.-carry[...,None]
        q[...,0]+=carry*(1.-config.get('back_support',0.))
        q[...,5]+=carry*config.get('back_support',0.)
        p[...,1]-=suspended*config.get('drape',0.)
        p[...,2]+=suspended*config.get('tail_length',0.)
    q=np.maximum(q,0.)
    return p, q/np.maximum(q.sum(-1,keepdims=True),1.e-9)
