"""Fit the installed AKM tracks to the Saiga V9 rig. All contact constraints use UE centimetres."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name
q=P/'SourceAssets'
def read(f):return json.loads(f.read_text('utf-8-sig'))
sys.path.insert(0,str(P/'Tools/Saiga12KInspect'))
import pose_math as pm
src=read(W/'donor.json')
rig=src['rig'];names=rig['all_bones'];parents={k:v['parent'] for k,v in rig['bones'].items()}
ref=read(q/'Saiga12KInspectClearance20261018/Inputs/runtime-source.json')
def target(k):
    d={'angled':'Resonance20261019'}.get(k,'ReloadReturn20261018')
    profile=read(q/('Saiga12K'+d)/'Profiles'/('DA_'+k+'.json'))
    l=pm.apply({n:pm.matrix(v) for n,v in ref['idle'].items()},pm.role(profile,'idle'),0.)
    g=pm.world(l,parents)
    return np.linalg.inv(g['WPN_root'])@g['hand_l'],l
def load(k):
    return np.fromfile(W/(k+'.bin'),'<f').reshape(-1,len(names),10).astype(float)
def unit(v):return v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
def length(v):return np.linalg.norm(v,axis=-1)
def vec(r,x):return np.einsum('...ij,...j->...i',r,x)
def inv(r):return r.swapaxes(-1,-2)
def swing(a,b):
    a,b=unit(a),unit(b)
    return R.from_quat(np.column_stack((np.cross(a,b),1+(a*b).sum(-1)))).as_matrix()
def mix(a,b,w):return a@R.from_rotvec(R.from_matrix(inv(a)@b).as_rotvec()*w[:,None]).as_matrix()
def ramp(x,a,b):
    u=np.clip((x-a)/(b-a),0,1)
    return u*u*u*(10-15*u+6*u*u)
def chain(a):
    p={};r={};lp={};lr={}
    for j,n in enumerate(names):
        l=parents[n]
        lp[n]=a[:,j,:3]*(100 if l else 1);lr[n]=R.from_quat(a[:,j,3:7]).as_matrix()
        r[n]=r[l]@lr[n] if l else lr[n]
        p[n]=p[l]+vec(r[l],lp[n]) if l else lp[n]
    return p,r,lp,lr
def in_frame(p,r,k,b='WPN_root'):return vec(inv(r[b]),p[k]-p[b])
def solve(p,r,lp,lr,side,dst,orient):
    # Two-bone analytic IK. Follow the authored pole and distribute roll to the Manny twist chains.
    h='hand_'+side;l='lowerarm_'+side;u='upperarm_'+side;c='clavicle_'+side
    shoulder=p[u];pole=p[l];hand=p[h]
    A=length(pole-shoulder);B=length(hand-pole)
    axis=unit(dst-shoulder)
    offset=np.maximum(length(dst-shoulder)-.999*(A+B),0.)
    start=shoulder+axis*offset[:,None]
    d=np.maximum(.01,length(dst-start))
    x=(d*d+A*A-B*B)/(2*d)
    refpole=pole-start
    perp=unit(refpole-axis*(axis*refpole).sum(-1)[:,None])
    elbow=start+axis*x[:,None]+perp*np.sqrt(np.maximum(0.,A*A-x*x))[:,None]
    rc=swing(shoulder-p[c],start-p[c])@r[c]
    ru=swing(pole-shoulder,elbow-start)@r[u]
    rl=swing(hand-pole,dst-elbow)@r[l]
    lp[c]+=vec(inv(r[parents[c]]),start-p[c]-vec(rc,lp[u]))
    lr[c]=inv(r[parents[c]])@rc
    lr[u]=inv(rc)@ru;lr[l]=inv(ru)@rl;lr[h]=inv(rl)@orient
    for bone,br,end,er,v in ((u,ru,l,rl,elbow-start),(l,rl,h,orient,dst-elbow)):
        carry=er@inv(r[end])@r[bone]
        axial=swing(vec(carry,vec(inv(r[bone]),unit(p[end]-p[bone]))),v)@carry
        for i in ('01','02'):
            tw=bone[:-1]+'twist_'+i+'_'+side
            w=length(lp[tw])/np.maximum(length(lp[end]),.001)
            lr[tw]=inv(br)@mix(br,axial,np.clip(w,0,1))@lr[tw]
    ik='ik_hand_'+side
    lp[ik]=vec(inv(r[parents[ik]]),dst-p[parents[ik]])
    lr[ik]=inv(r[parents[ik]])@orient
def pack(a,lp,lr):
    b=a.copy()
    for i,n in enumerate(names):
        if not n.endswith(('_r','_l')) or 'thigh' in n or 'foot' in n or 'calf' in n:continue
        b[:,i,:3]=lp[n]/100
        qs=R.from_matrix(lr[n]).as_quat()
        qs[1:]*=np.cumprod(np.where((qs[1:]*qs[:-1]).sum(-1)<0,-1.,1.))[:,None]
        b[:,i,3:7]=qs
    return b
idle=load('idle')[:1]
pi,ri,_,_=chain(idle)
anchors={s:in_frame(pi,ri,'hand_'+s)[0] for s in 'lr'}
gripshift={'l':np.array([-.15,0.,-.38]),'r':np.array([.04,.48,-.34])}
# Constrain the outer finger pads around the narrower fore-end, rear strap and wider drum rim.
# Optimise once, in each contact frame. Apply the local corrections only while the hand is gripping.
def fit_digits(a,side,shift,goals,root='WPN_root'):
    p,r,lp,lr=chain(a);out={}
    for digit,targets in goals.items():
        seq=[digit+'_'+j+'_'+side for j in ('01','02','03')]
        if digit!='thumb':seq.insert(0,digit+'_metacarpal_'+side)
        first=seq[0];base=parents[first]
        pt=in_frame(p,r,first,root)[0]+shift
        orient=inv(r[root][0])@r[base][0]
        def objective(x):
            pos=pt;rot=orient;points=[]
            for j,(bn,delta) in enumerate(zip(seq,R.from_rotvec(x.reshape(-1,3)).as_matrix())):
                if j:pos=pos+rot@lp[bn][0]
                rot=rot@lr[bn][0]@delta
                points.append(pos)
            tip=pos+rot[:,0]*(1.5 if side=='l' else -1.5)
            return np.r_[(np.array(points[-2:]+[tip])-targets).ravel(),x*1.45,x[:3]*2.4]
        limit=np.full(len(seq)*3,.43)
        if len(seq)==4:limit[:3]=.19
        res=least_squares(objective,np.zeros_like(limit),bounds=(-limit,limit),max_nfev=30)
        out.update(zip(seq,res.x.reshape(-1,3)))
    return out
correction={}
correction['l']=fit_digits(idle,'l',gripshift['l'],{
 'thumb':[[3.45,28.5,4.9],[2.39,31.1,6.2],[1.98,32.45,7.2]],
 'index':[[-1.84,35.3,1.32],[-2.25,34.85,3.66],[-2.31,33.6,4.45]],
 'middle':[[-2.22,33.8,2.89],[-2.22,32.,4.65],[-2.19,30.7,5.45]],
 'ring':[[-2.54,29.7,3.18],[-2.31,27.9,4.02],[-2.15,26.42,4.68]],
 'pinky':[[-2.52,27.3,2.39],[-2.22,25.94,3.36],[-2.08,24.6,3.8]]})
correction['r']=fit_digits(idle,'r',gripshift['r'],{
 'middle':[[.24,-1.12,-3.04],[2.03,-3.11,-3.24],[1.94,-4.54,-3.35]],
 'ring':[[.65,-1.88,-5.28],[2.01,-3.87,-5.26],[1.98,-5.32,-5.17]],
 'pinky':[[.89,-2.65,-7.18],[1.97,-4.22,-6.71],[1.95,-5.63,-6.71]],
 'thumb':[[2.48,-7.36,-1.05],[2.59,-4.92,-2.54],[2.3,-4.55,-3.93]]})
drumshift=np.array([2.89,.10,-2.09])
drumfit=fit_digits(load('reload_drum')[89:90],'l',drumshift,{
 'index':[[10.,2.29,-4.81],[7.62,2.78,-4.9],[6.02,2.68,-4.9]],
 'middle':[[10.37,2.7,-7.28],[8.05,2.82,-7.46],[6.57,2.66,-7.68]],
 'ring':[[10.59,2.31,-10.32],[8.63,2.65,-10.61],[7.14,2.66,-10.53]],
 'pinky':[[10.14,1.72,-12.08],[8.38,2.24,-11.95],[6.94,2.32,-11.61]],
 'thumb':[[9.89,-7.95,-1.21],[7.29,-6.47,.14],[5.87,-6.26,.61]]},'WPN_SOCKET_Magazine')
def convert(k,ext=False,family=None):
    a=load(k) if not family else np.repeat(idle,2,axis=0)
    p,r,lp,lr=chain(a);f=np.arange(len(a),dtype=float)
    root='WPN_root';mag='WPN_SOCKET_Magazine';wr=r[root];mr=r[mag]
    def window(a,b,c,d):return ramp(f,a,b)*(1-ramp(f,c,d))
    def adjust(corr,w):
        for bn,v in corr.items():lr[bn]=lr[bn]@R.from_rotvec(w[:,None]*v).as_matrix()
    for side in 'lr':
        h='hand_'+side
        dist=length(in_frame(p,r,h)-anchors[side])
        held=1-ramp(dist,1.25,7.0)
        if k=='super_sprint_loop' and side=='l':held[:]=0
        offset=vec(wr,gripshift[side])*held[:,None]
        orient=r[h]
        adjust(correction[side],held)
        if side=='r':
            # Slightly lower and narrower charging lug. These are the right-hand racks.
            if k=='draw_first':offset+=vec(wr,[.96,-.34,-1.31])*window(14,23,43,54)[:,None]
            elif k=='reload_empty_drum':offset+=vec(wr,[.96,-.34,-1.31])*window(149,162,178,188)[:,None]
        elif family:
            pose,local=target(family)
            offset=vec(wr,pose[:3,3]*100.)+p[root]-p[h]
            orient=wr@pm.rotation(pose)
            for n in names:
                if n.endswith('_l') and n.startswith(('index_','middle_','thumb_','ring_','pinky_')):
                    lr[n]=np.repeat(pm.rotation(local[n])[None],len(f),axis=0)
        elif k in ('reload_drum','reload_empty_drum'):
            empty=k=='reload_empty_drum'
            held_drum=window(14,24,107,126) if empty else window(5,16,114,134)
            # Until the knock-out the socket tracks the spent drum. Carry the offset in
            # the incoming drum frame, matching its hand-local transform at the handoff.
            gripframe=mr.copy()
            if empty:gripframe[:45]=r[h][:45]@inv(r[h][45])@mr[45]
            offset+=vec(gripframe,drumshift)*held_drum[:,None]
            adjust(drumfit,held_drum)
            if empty:
                # Open a lateral lane for two 19.36 cm rims before they exchange sockets.
                lane=window(20,34,45,62)
                outward=vec(wr,[1.,0.,0.])
                p[mag]+=outward*(lane*(f>=45))[:,None]*3.45
                offset+=outward*(lane*3.45)[:,None]
                lp[mag]=vec(inv(wr),p[mag]-p[root])
        elif k in ('reload','reload_empty'):
            # 8 and 12 share the feed lips, but the short shell ends 6.68 cm earlier.
            empty=k=='reload_empty'
            contact=window(22,35,98,109) if empty else window(20,32,83,95)
            shift=np.array([.12,-.32,.14] if ext else [.12,-.75,1.25])
            gripframe=mr.copy()
            if empty:gripframe[:47]=r[h][:47]@inv(r[h][47])@mr[47]
            else:
                # Swap the visible shell while the hand is low without snapping the wrist.
                gripframe[50:58]=mix(np.repeat(mr[49:50],8,0),np.repeat(mr[58:59],8,0),ramp(f[50:58],49,58))
            offset+=vec(gripframe,shift)*contact[:,None]
            if empty:offset+=vec(wr,[1.08,-.38,-1.44])*window(111,121,132,141)[:,None]
        solve(p,r,lp,lr,side,p[h]+offset,orient)
    # The receiver and magazine seat use the same V9 bind as the approved AKM.
    # Correct only the virtual sight and muzzle sockets to the fitted Saiga shell.
    for n,xyz in [('WPN_SOCKET_Muzzle',[.08,59.3942075,3.953]),('WPN_RearSight',[.08,17.414625,9.12]),('WPN_FrontSight',[.08,39.626875,9.15725])]:
        lp[n]+=np.asarray(xyz)-pi_rel[n]
    b=pack(a,lp,lr)
    for n in [mag,'WPN_SOCKET_Muzzle','WPN_RearSight','WPN_FrontSight']:
        b[:,names.index(n),:3]=lp[n]/100.
    return b
pi_rel={n:in_frame(pi,ri,n)[0] for n in names}
def emit(group,name,k,**kwargs):
    b=convert(k,**kwargs)
    bank=catalog.setdefault(group,dict(bones=names,mesh=rig['mesh'],clips=[]))
    file=W/'Tracks'/(name+'.npz');file.parent.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(file,pos=b[:,:,:3].astype('<f'),rot=b[:,:,3:7].astype('<f'),scl=b[:,:,7:10].astype('<f'),fps=np.array([60],dtype='<i4'))
    path='/Game/Weapons/Saiga12K/AKM_R1/'+group+'/A_S12K_AKM_'+name
    bank['clips'].append(dict(key=name,path=path,file=file.relative_to(W).as_posix(),keys=len(b),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),donor=src['clips'][k]['path']))
    if k=='reload_empty_drum':
        p,r,_,_=chain(b)
        rot=R.from_matrix(inv(r['hand_l'][45])@r['WPN_SOCKET_Magazine'][45]).as_quat()
        trans=in_frame(p,r,'WPN_SOCKET_Magazine','hand_l')[45]/100
        (W/'knockout.json').write_text(json.dumps(dict(q=rot.tolist(),p=trans.tolist(),scale=.01)),'utf8')
if __name__=='__main__':
    catalog={}
    for k in src['clips']:emit('Animations',k,k)
    for k in ['reload','reload_empty']:emit('Animations',k+'_ext',k,ext=True)
    for family in ('angled','vertical','canted','prism'):emit('Grips','grip_'+family,'idle',family=family)
    (W/'catalog.json').write_text(json.dumps(catalog,indent=1),'utf8')
    print('Created',[(k,len(v['clips'])) for k,v in catalog.items()])
