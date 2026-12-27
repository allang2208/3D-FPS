"""Compare all equipped cuffs against the same 72 directions, 62 rings and moving native skeleton as Guard R2."""
from metrics import *
from scipy.spatial.transform import Rotation
from numba import njit
import math,concurrent.futures,traceback,time
pr=P/'Tools/PriestessGuardSet/PlayerR2'
sys.path.insert(0,str(pr))
import routes as pg
reader=(pr/'scan.py').read_text(encoding='utf-8-sig')
exec(compile(reader[reader.index('@njit'):reader.index('def sweep(')].replace('@njit','@njit(nogil=True)'),str(pr/'scan.py'),'exec'))
# A frozen motion set permits comparison after weapon revisions without altering them.
def pose_dir():
    return work/'Motions' if (work/'Motions/complete.json').exists() else pg.work2/'Before'
def body_profile(m,rig):
    try: return m['profiles'][pg.source(m,rig)]
    except StopIteration:return next(v for v in m['profiles'].values() if v['rig_profile']==rig)
level=int(os.environ.get('WARD_LEVEL','0'))
def shape(ref,sides,visible=None):
    if level:
        b,levels=unpack(key(ref))
        a=levels[min(level,len(levels)-1)]
    else:b,a=unpack(key(ref),True)
    v,t=a['v'].astype(float),a['t']
    if visible is not None:t=t[np.isin(slots(a),visible)]
    w=weights(a)
    bind=mat([q['tf'] for q in b])
    idx={q['name']:i for i,q in enumerate(b)}
    def forearm(s):
        q=bind[idx['hand_'+s],:3,3];d=bind[idx['lowerarm_'+s],:3,3]-q
        c=v[t].mean(1)-q
        return np.linalg.norm(c-np.clip((c@d)/(d@d),-.3,1.1)[:,None]*d,axis=1)
    side_id=np.stack([forearm(s) for s in sides]).argmin(0)
    tri={s:t[side_id==j] for j,s in enumerate(sides)}
    return v,tri,w,b,bind,np.linalg.inv(bind),idx
def check(g,r,sex,mo,draft=False):
    S=pg.sides(r)
    q=mo['items'][g['pieces'][1]]
    glove=mo['items'][g['pieces'][3]]
    profile=body_profile(mo,r)
    garment=q['rig_meshes'][r]
    hand=glove['rig_meshes'][r]
    content=[shape(garment,S),shape(hand,S)]
    if draft and g['id']!='priestess_guard':
        import gzip
        d=read_lining=source/'SleeveR1/Retopo'/g['id']/(r+('_Kaitlin' if sex=='Kaitlin' and r=='Body' and g['id'] in ('archmage','observatory_scholar','bandit_marksman') else '')+'.json.gz')
        addition=json.loads(gzip.decompress(d.read_bytes()))
        if addition['source']!=garment:raise RuntimeError('donor mismatch')
        v,t,w,b,bb,iv,idx=content[0]
        av=np.asarray(addition['positions'])
        at=np.asarray(addition['triangles'],dtype=np.int32)
        aw=np.asarray([[i+len(v),idx[n],q] for i,weights in enumerate(addition['weights']) for n,q in weights],dtype='f')
        arm=np.array([wts[0][0][-1] for wts in addition['weights']])
        tri={s:np.vstack([t[s],at[arm[at[:,0]]==s]+len(v)]) for s in S}
        content[0]=(np.vstack([v,av]),tri,np.vstack([w,aw]),b,bb,iv,idx)
    basis=content[1]
    _,_,_,b,bind,inv,idx=basis
    # The bandit has intentionally bare arms, ranger has exposed fingers. Measure them with exactly the enabled skin sections.
    hide=set(profile.get('base_hide_materials',[])+q.get('covers',profile.get('shirt_covers',[]))+glove.get('covers',profile.get('glove_covers',[])))
    exposed=None
    if 1 not in hide or 2 not in hide:
        p=glove.get('skin_meshes',{}).get(r) or profile.get('native_bare_skin') or profile['base']
        exposed=sorted(set(range(len(meta(key(p))['materials'])))-hide)
        if exposed:
            if glove.get('glove_in_base') and not profile.get('separate_gloves'):content.pop()
            content.append(shape(p,S,exposed))
    def draw(pose):
        assembled=[]
        for v,t,w,bb,rest,iv,names in content:
            if names==idx:current=pose
            else:
                current=rest.copy()
                for name,n in names.items():
                    if name in idx:current[n]=pose[idx[name]]
            assembled.append((skin(v,w,current@iv),t))
        if len(assembled)>2:
            v,t=assembled.pop()
            p,a=assembled.pop()
            assembled.append((np.vstack([p,v]),{s:np.vstack([a[s],t[s]+len(p)])for s in S}))
        return {s:sample(assembled,pose,idx,s) for s in S}
    report={'reference':draw(bind)}
    if r=='M4':
        sys.path.insert(0,str(P/'Tools/SteelChainmailSet'))
        from sc_audit_gauntlets import parse_unarmed_idle0,UNARMED_H
        local=parse_unarmed_idle0(UNARMED_H)
        frames=[]
        for i,bone in enumerate(b):
            k=bone['parent']
            parent=bind[k] if k>=0 else np.eye(4)
            tf=np.linalg.inv(parent)@bind[i]
            if bone['name'] in local:
                rot,xyz=local[bone['name']]
                tf[:3,:3]=rot*np.linalg.norm(tf[:3,:3],axis=0)
                tf[:3,3]=xyz/max(np.linalg.norm(parent[:3,0]),1.e-7)
            frames.append(frames[k]@tf if k>=0 else tf)
        report['UnarmedIdle0']=[dict(time=0.,**draw(np.array(frames)))]
    poses=read(pose_dir()/(r+'_anim.json'))
    if set(poses)!=set(pg.clips(r)):raise RuntimeError(r)
    for clip,d in poses.items():
        frames=[]
        for tick,tf in d['frames']:
            p=bind.copy()
            m=mat(tf)
            for i,n in enumerate(d['names']):
                if n in idx:p[idx[n]]=m[i]
            frames.append(dict(time=round(tick,4),**draw(p)))
        report[clip.split('/')[-1]]=frames
    flat=list(report['reference'].values())+[f[s] for k,rows in report.items() if k!='reference' for f in rows for s in S]
    sums={z:sum(f[z] for f in flat) for z in ['wrist_missing','arm_missing','cuff_missing','open_rays']}
    return dict(shirt=garment,glove=hand,base=exposed,sex=sex,rig=r,sides=S,poses=1+sum(len(f)for n,f in report.items()if n!='reference'),samples=len(flat),**sums,frames=report)
def run(ver,match):
    snapshot='Before' if ver=='Draft' else ver
    doc=read(batch/snapshot/'modular_outfits.json')
    inv=read(batch/snapshot/'inventory.json')
    folder=review/ver/('ArmsLOD'+str(level) if level else 'Arms')
    folder.mkdir(exist_ok=True,parents=True)
    def task(g,r):
        gid=g['id']
        try:
            file=folder/gid/(r+'.json')
            if file.exists():return
            data=check(g,r,'Shared',doc,ver=='Draft')
            save(file,data)
            print(gid,r,*(data[z] for z in ('samples','wrist_missing','arm_missing','cuff_missing')),flush=True)
        except Exception:
            print(gid,r,traceback.format_exc(),flush=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs=[pool.submit(task,g,r) for g in inv['sets'] if match=='all' or g['id'] in match.split(',') for r in pg.paths]
        for future in jobs:future.result()
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
