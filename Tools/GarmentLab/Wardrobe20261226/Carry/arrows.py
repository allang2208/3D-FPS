"""Seat all five wooden arrows inside the actual lining. Keep the installed pelvis pivot and swing settings."""
from binding import *
from fit_scan import *
from scipy.spatial import ConvexHull
def shaft(q):
    v=shape(q['arrow_mesh'])[1]['v'].astype(float)
    p=(v.min(0)+v.max(0))*.5;p[0]=v[:,0].max()
    z=-norm(np.asarray(q['arrow_up']));R=Rotation.from_quat([0.,-z[2],z[1],1.+z[0]]).as_matrix()
    return (v-p)@R.T
def cut(v,t,z):
    pts=v[t]
    use=(pts[:,:,2].min(1)<=z)&(pts[:,:,2].max(1)>z)
    one=pts[use].reshape(-1,3);other=np.roll(pts[use],1,axis=1).reshape(-1,3)
    crosses=(one[:,2]<=z)!=(other[:,2]<=z)
    a,b=one[crosses],other[crosses]
    return a[:,:2]+(b-a)[:,:2]*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
def cavity(ref,l,sex,pose):
    v,a,_=dressed(ref,sex,pose,'waist',l)
    t=a['t'];t=t[(slots(a)==2)&(red(ref,l)[t].min(1)>.999)]
    points=v[np.unique(t)]
    return v,t,float(points[:,2].min()),float(points[:,2].max())
def align(q,ref,sex):
    v,t,lo,hi=cavity(ref,0,sex,'rest')
    points=cut(v,t,lo+.32)
    center=np.array([*((points.min(0)+points.max(0))*.5),lo+.32])
    axis=np.asarray(q['arrow_up'])
    # Compensate the arrow asset's bounding-box offset when placing its shaft.
    wood=shaft(q)
    local=cut(wood,shape(q['arrow_mesh'])[1]['t'],22.)-22.*axis[:2]/axis[2]
    offset=(local.max(0)+local.min(0))*.5
    before=np.array(q['arrow_tips'])
    tips=[]
    for j,(x,y)in enumerate([(-1.04,1.81),(1.04,1.81),(0.,0.),(1.04,-1.81),(-1.04,-1.81)]):
        z=lo+1.12+float(before[j,2]-before[:,2].min())
        xy=center[:2]+axis[:2]*(z-center[2])/axis[2]+[x,y]-offset
        tips.append([*xy,z])
    solids=[]
    for i in range(3):
        a=shape(ref,i)[1]
        solids.append(a['v'][red(ref,i)>.99])
    solid=np.vstack(solids)
    new=copy.deepcopy(q)
    new.update(arrow_tips=tips,bounds_min=solid.min(0).tolist(),bounds_max=solid.max(0).tolist())
    return new
def measure(before,new,ref,sex,pose,lod):
    v,t,lo,hi=cavity(ref,lod,sex,pose)
    depth=hi-lo
    levels=np.linspace(lo+.20,hi-.25,100)
    up=np.asarray(new['arrow_up'])
    wood=shaft(new)
    old_tips=np.array(before['arrow_tips']);tips=np.array(new['arrow_tips'])
    # Project the actual arrowhead and shaft up to the lip. The convex hull of that projection
    # bounds every triangle, including the wide point. Evaluate 100 sections on the double wall.
    body=wood[wood[:,2]<depth+2.]
    local=body[:,:2]-body[:,2:3]*(up[:2]/up[2])
    local=np.vstack([local,cut(wood,shape(new['arrow_mesh'])[1]['t'],22.)-22.*up[:2]/up[2]])
    hull=local[ConvexHull(local).vertices]
    def gap(eq,tip):
        positions=tip[:,:2]+(height-tip[:,2:3])*(up[:2]/up[2])
        arr=positions[:,None,:]+hull[None,:,:]
        return -np.max((arr@eq[:,:2].T)+eq[:,2],axis=(1,2))
    old=[];current=[]
    for height in levels:
        shape2=cut(v,t,height)
        eq=ConvexHull(shape2).equations
        old.append(gap(eq,old_tips));current.append(gap(eq,tips))
    return dict(stance=pose,level=lod,zmin=lo,zmax=hi,before=np.min(old,0).tolist(),after=np.min(current,0).tolist(),floor=float(tips[:,2].min()-lo))
def run(commit=False):
    pb,mo,cat=read3('After')
    original=ac/'Finish/BeforeArrows.json'
    if original.exists():mo=read(original)
    result=copy.deepcopy(mo)
    checks=[]
    if not (cache/'QuiverBaseline.json').exists():save(cache/'QuiverBaseline.json',mo)
    for r in aliases():
        if r['item']!=belts[-1] or r['kind']!='belt':continue
        ref,sex=r['dest'],r['sex'];shirt=r['shirts'][0]
        p=route(result,sex,belts[-1],shirt)
        assert p['rig_meshes'][sex]==ref and p['owner_body_meshes'][sex]==ref
        before=copy.deepcopy(p['quiver_motion'])
        new=align(before,ref,sex)
        measurements=[measure(before,new,ref,sex,label,l)for l in range(3)for label in ('rest','Rifle.Idle','Crouch.Idle')]
        p['quiver_motion']=new
        checks.append(dict(rig=sex,groups=r['sets'],mesh=ref,prior=before,revised=new,measurements=measurements))
        print(r['id'],round(min(min(x['before'])for x in measurements),2),round(min(min(x['after'])for x in measurements),2),flush=True)
    assert len(checks)==22
    save(cache/'QuiverSeats.json',checks)
    if not commit:return
    if any(min(t['after'])<.12 or t['floor']<.65 for r in checks for t in r['measurements']):raise RuntimeError('shaft clearance')
    # Keep the independently authored default and the ten explicit shirt fits per body.
    path=DATA/'modular_outfits.json';raw=path.read_bytes();present=json.loads(raw)
    edits=[]
    from release import fields as changeset
    for p,a,b in changeset(mo,result):
        if belts[-1]not in p or p[-2]!='quiver_motion'or p[-1]not in ('bounds_min','bounds_max','arrow_tips'):raise ValueError(p)
        dest=parent(present,p)
        if dest[p[-1]]not in (a,b):raise RuntimeError('concurrent edit '+str(p))
        dest[p[-1]]=b
        edits.append(dict(field=list(p),old=a,new=b))
    assert len(edits)==66
    if not original.exists():save(original,mo)
    save(ac/'Finish/arrows.json',dict(fields=edits,checks=checks))
    commit_json(path,raw,present)
    assert read(path)==present
    for ver in ('After','Finish'):
        folder=ac/ver;save(folder/'modular_outfits.json',result)
        changes=read(folder/'changes.json')
        changes['modular_outfits']=[c for c in changes['modular_outfits']if 'quiver_motion'not in c['field']]+edits
        save(folder/'changes.json',changes)
        q=read(folder/'published.json');q.update(quiver_fields=66);q['modular_outfits']['new']=sha(path);save(folder/'published.json',q)
    print('CARRY_ARROW',len(edits),len(checks))
if __name__=='__main__':run('publish'in sys.argv)
