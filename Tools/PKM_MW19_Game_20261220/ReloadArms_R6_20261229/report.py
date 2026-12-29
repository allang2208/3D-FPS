"""Pose-space diagnostics at the shipped arm and ammunition box surfaces."""
from match import *
from author import u,e,k,h,a,b,d,c,keys
from solve import between,carry,transpose,mix
from scipy.spatial import ConvexHull
from scipy.interpolate import PchipInterpolator
from solve import raw as study_input
import math
def read(role):
    return np.fromfile(out/(role+'_R6.bin'),'<f4').reshape(-1,len(names),10).astype(float)
def stamp(role):
    t=json.loads((study_input.parent/'timing.json').read_text())[role+'_study']
    seconds=np.linspace(0.,9.4,9401)
    keys0=PchipInterpolator(t['runtime'],t['source'])(seconds)*60.
    return np.interp(np.arange(round(keys0[-1])+1),keys0,seconds)
def smooth(x):
    x=np.clip(x,0.,1.);return x*x*(3.-2.*x)
def handoff(p):
    y=p.copy()
    r=idx('WPN_root');K=p[:,r,:3,:3]/100.
    S,E,H=[p[:,j,:3,3] for j in (u,e,h)]
    loc=carry(transpose(K),H-p[:,r,:3,3]);D=carry(transpose(K),E-H)
    w=1.-smooth((np.sum((loc-[3.95,31.19,.17])**2,1)-.04)/.96)
    w*=((D[:,1]<-3.8)&(D[:,0]>=10.)&(D[:,2]<=-8.))
    target=D.copy();target[:,1]=-3.8
    target[:,::2]*=np.sqrt((np.sum(D*D,axis=1)-3.8**2)/np.sum(D[:,::2]**2,axis=1).clip(1.e-8))[:,None]
    rot=mix(np.tile(np.eye(3),(len(y),1,1)),between(E-H,carry(K,target)),w)
    NE=H+carry(rot,E-H)
    offset=np.clip((-3.8-D[:,1])/6.43,0.,1.)*w
    up=between(S-E,S-NE+[0.,1.2,-2.6]*offset[:,None])
    for j in [c,u,a,b,e,d,k]:
        A=up if j in [c,u,a,b] else rot
        y[:,j,:3,:3]=A@p[:,j,:3,:3];y[:,j,:3,3]=NE+carry(A,p[:,j,:3,3]-E)
    return y

raw=np.load(work/'assembly.npz')
def part(ms):
 f=raw['faces'];mats=raw['material'];ids=np.unique(f[np.isin(mats,ms)]);nw=raw['weights']
 w=nw[np.isin(nw[:,0],ids)];dg=np.array([idx(i) if i in names else -1 for i in raw['names']])[w[:,1].astype(int)]
 pp=raw['points'][ids];ii=np.searchsorted(ids,w[:,0].astype(int));q=np.unique(dg);inm=np.linalg.inv(bind[q])
 prep=csr_matrix(((np.c_[pp[ii],np.ones(len(ii))]*w[:,2,None]).ravel(),(ii.repeat(4),(4*np.searchsorted(q,dg)[:,None]+np.arange(4)).ravel())),shape=(len(pp),4*len(q)))
 def vertex(g):
  return prep@((g[q]@inm)[:,:3].transpose(0,2,1).reshape(-1,3))
 return vertex,np.searchsorted(ids,f[np.isin(mats,ms)])
past,fo=part([9]);future,fn=part([12])
def visible(t):
 if t>=273:return future
 if t<252:return past
 return None
def leftside(tag):
 p,f,skin=follower(tag);sel=np.unique(f);sel=sel[p[sel,0]<0]
 return lambda g:skin(g)[sel]
skin=leftside('Jason');gloves=leftside('BlueMage')

def arm_mesh(tag):
    p,f,pose=follower(tag)
    left=f[np.all(p[f,0]<0,axis=1)]
    used=np.unique(left)
    return np.searchsorted(used,left),lambda g:pose(g)[used]
def clearance(vertices,faces,arm):
    # A whole triangle outside ANY one supporting plane of the box is
    # separated. This includes corners and thin fins, and is conservative.
    lo=vertices.min(0)-.95;hi=vertices.max(0)+.95
    triangles=arm[faces]
    mask=np.all((triangles.max(1)>lo)&(triangles.min(1)<hi),axis=1)
    if not mask.any():return .95
    planes=ConvexHull(vertices).equations
    ids,remap=np.unique(faces[mask].ravel(),return_inverse=True)
    gap=arm[ids]@planes[:,:3].T+planes[:,3]
    return min(.95,float(gap[remap.reshape(-1,3)].min(1).max(1).min()))
def check(role):
    src=take(role,'R5');baseg=fk(src);actual=fk(read(role))
    shift=54 if role=='reload_empty' else 0
    t=np.arange(len(src))+shift
    boxwork=(t>=273)&(t<=403)
    detail={'keys':len(src)}
    for name,js in [('palm_box_phase',[h]),('receiver_cover_box',[idx(s) for s in ['WPN_root','PKM_Cover','New_PKM_Box']]),('right_hand',[idx('hand_r')])]:
        mask=boxwork if name=='palm_box_phase' else np.ones(len(src),bool)
        err=actual[mask][:,js,:3,3]-baseg[mask][:,js,:3,3]
        detail[name+'_mm']=float(10.*np.linalg.norm(err,axis=-1).max())
    lengths=lambda g:np.linalg.norm(np.diff(g[:,[u,e,h]][:,:,:3,3],axis=1),axis=-1)
    detail['segment_length_change_mm']=float(10.*np.abs(lengths(actual)-lengths(baseg)).max())
    for tag,gs in [('R5',baseg),('R6',handoff(actual))]:
        dct={}
        for shot in [True,False]:
            y=frame(gs,shot,stamp(role))
            S,E,H,M=[y[:,j,:3,3] for j in (u,e,h,idx('middle_01_l'))]
            focal=753. if shot else 657.
            project=lambda p:p[:,::2]*[1,-1]*focal/(-p[:,1,None]).clip(.1)
            wrist=angle(H-E,M-H);bend=angle(project(E)-project(S),project(H)-project(E))
            event=325-shift
            stats=dict(wrist_interval=np.percentile(wrist[boxwork],[0,100]).round(2).tolist(),
                wrist_at_seat=round(float(wrist[321-shift]),2),elbow_turn_deg=round(float(bend[event]),2),
                angle_change_deg=round(float(angle((E-S)[event],(H-E)[event])),2))
            if tag=='R6':
                idxs=np.flatnonzero((t<252)|(t>=273))
                for name in ('Jason','Kaitlin','BlueMage'):
                    faces,mesh_func=arm_mesh(name)
                    gap=np.array([clearance(visible(t[j])(y[j]),faces,mesh_func(y[j])) for j in idxs])
                    stats[name]={'n':len(gap),'min_mm':round(10.*float(gap.min()),3),
                        'seating_mm':round(10.*float(gap[boxwork[idxs]].min()),3),
                        'unresolved':idxs[gap<=0].tolist()}
            dct['matched' if shot else 'native']=stats
        detail[tag]=dct
    print(role,detail,flush=True)
    return detail
if __name__=='__main__':
    result={role:check(role) for role in keys}
    (out/'contact.json').write_text(json.dumps(result,indent=2))
