"""Manual station plans. Station numbers follow the authored V coordinate, from first end to last.
Keep caps, buckle islands, ring attachments and the two UV seam edges exact. No vertex welding."""
from hand_design import *
from hand_relief import bend,bends
from scipy.ndimage import gaussian_filter1d
# Station bands checked against posed outer shells. Extra stations are placed on each side of a turn.
# No interchangeable patterns: even the two packs on one cuirass have different shoulder curves.
profiles={
'Pathfinder_Jason_arcane_templar':dict(R=[13,16,19,22,25,29,45,49,50],L=[19,23,27,45,48,50,51],waist=[30,37,52,71,97],chest=[12,21],note='苍穹肩甲，右承重点和左右胸带接头保留原折线'),
'Pathfinder_Jason_knight_plate':dict(R=[13,15,17,18,20,22,24,27,47,50],L=[14,16,18,21,24,27,47,50,51],waist=[25,34,45,59,72,89,103],chest=[14,16,18],note='骑士重甲，两侧肩峰和胸带中扣避开甲缘'),
'Pathfinder_Jason_steel_chainmail':dict(R=[13,14,16,19,21,23,29,45,51,58,62],L=[15,20,22,26,49,51,54,62],waist=[27,33,47,61,83,95],chest=[4,8,24,30],note='灰钢锁子甲，右后肩下压处和左锁扣两侧加支撑'),
'Pathfinder_Kaitlin_archmage':dict(R=[12,15,17,20,25,44,54,60,61,62],L=[13,16,18,21,25,30,49,58,62,63,64],waist=[19,30,46,80,102],chest=[5,8,12,20,25,27],note='大法师披肩，右腋转折和横带两端保留弧度'),
'Pathfinder_Kaitlin_bandit_marksman':dict(R=[14,17,19,23,25,37,41,42],L=[15,19,23,26,42,69,74,76,77,78,81],waist=[11,25,34,35,36,42,88,96,103,117],note='盗贼短衫，左腋后方收口和右腰贴边分段'),
'Pathfinder_Kaitlin_modern_tactical':dict(R=[12,14,17,18,20,21,23,27,40,44,48],L=[13,15,18,21,25,39,41,65,71],waist=[11,18,28,48,54,75,82,97,111,117],chest=[12,14,17,18,21],note='现代战术，护肩边缘和弹匣袋上方腰封增设拐点'),
'Pathfinder_Kaitlin_observatory_scholar':dict(R=[12,13,16,20,24,28,40,58,60,61,62,63,65],L=[15,19,20,22,27,39,41,48,53],waist=[20,24,33,53,76,100,104,108],note='观星披肩，保护右袖外缘和左肩链下的织带'),
'Pathfinder_Kaitlin_priestess_guard':dict(R=[12,14,17,21,27,32,35,36,37,42,47,49,53],L=[13,17,19,21,26,31,34,38,41,42,45],waist=[12,25,34,46,50,58,63,65,66,69,82,95,105,117],chest=[11,13,14,16,20,21,23],note='密陵守卫，胸前金饰与腰封下沿保留双侧折点'),
'Pathfinder_Kaitlin_workwear':dict(R=[14,18,19,21,22,23,24,27,36,40,42],L=[16,19,21,23,26,30,31,34,40],waist=[12,19,31,44,57,73,98,111,116],note='户外工装，右肩峰和左前胸口袋维持原厚度'),
'Simple_Jason_bandit_marksman':dict(sling=[7,12,13,15,16,17,20,23,25,27,30,35,46,60,74,81,89,101,119,122,124,129],note='盗贼斜挎包，锁住单肩脊线、斜胸扣与两端牵引点'),
'Special_Jason_steel_chainmail':dict(R=[12,13,14,17,20,23,27,41,48],L=[12,15,20,23,27,29,31,32,36,46,49],waist=[26,31,33,35,47,62,91,97],note='特勤重载配锁甲，左肩链边与右后肩各自定点'),
'Special_Kaitlin_bandit_marksman':dict(R=[15,19,21,24,31,39,41,42,43,46],L=[16,20,23,27,29,30,33,40,43],waist=[23,25,32,34,35,36,41,86,92,98],note='特勤重载配短衫，右下胸弧线和髋侧高点分开减面'),
'Special_Kaitlin_observatory_scholar':dict(R=[12,13,16,19,24,36,41,58,61,62,63,64,67],L=[15,19,21,24,29,36,42,57,60,61,62],waist=[20,25,32,46,59,74,94,101,105],note='特勤重载配观星袍，保留两侧袖根下的连续三排'),
'Special_Kaitlin_priestess_guard':dict(R=[12,14,17,22,25,31,34,35,36,37,40,45,71,74,76],L=[14,17,19,22,27,31,35,41,42,43,45,72,75,76,78],waist=[12,27,34,43,49,58,63,64,65,66,69,79,90,104,117],chest=[11,14,16,18,20,21,23],note='特勤重载配密陵，肩甲下端、胸扣和腰封三处保留支撑')
}
def name(r):return r['name'][7:]
def pick_stations(grid,profile,label,pose,mask,level):
    count=len(grid)
    required={0,1,count-1,count-2,*profile.get(label,[])}
    xyz=np.array([p[grid]for p,_,_ in pose])
    motion=mask[grid][:,0]
    if label.startswith('lock'):required.update(range(count))
    if label=='chest':required.update([2,14,16,18,count-3])
    if label=='waist':required.update([58,61,64,67,70])
    if label in ('L','R','sling'):
        for v in xyz:
            top=int(v[:,:,2].mean(1).argmax())
            required.update(range(max(0,top-2),min(count,top+3)))
    # Keep both sides of each anchor as well as the station where the gravity mask changes slope.
    required.update(np.where(abs(np.diff(motion,n=2))>.046)[0]+1)
    gap=np.minimum.reduce([np.minimum(g,h)[grid].min(1)for _,g,h in pose])
    target=.092 if level==1 else .212
    span=4 if level==1 else 7
    # Fit a common set of rings to rest, idle and crouch, with a smaller chord error at the shell.
    ids=set(required)
    def fit(i,j):
        if j-i<=1:return
        interp=(np.arange(i+1,j)-i)/(j-i)
        pred=xyz[:,i:i+1]+(xyz[:,j:j+1]-xyz[:,i:i+1])*interp[None,:,None,None]
        errors=np.linalg.norm(pred-xyz[:,i+1:j],axis=-1).max((0,2))
        excess=np.abs(motion[i]+(motion[j]-motion[i])*interp-motion[i+1:j])
        scale=np.where(gap[i+1:j]<.2,.60,1.)
        cost=np.maximum(errors/(scale*target),excess/.021)
        if float(cost.max())<=1 and j-i<=span:return
        cut=(i+j)//2 if cost.max()<=1 else int(np.argmax(cost))+i+1
        ids.add(cut);fit(i,cut);fit(cut,j)
    for i,j in zip(sorted(required),sorted(required)[1:]):fit(i,j)
    return np.asarray(sorted(ids)),gap
relief={
    # centre ring, falloff in rings, outward and up (cm). Paired inner
    # and outer vertices move together and the fitted attachment ends stay still.
    'Pathfinder_Jason_knight_plate':{'L':[(26,3.2,.08,.13),(38,3.8,.13,.08)]},
    'Pathfinder_Jason_steel_chainmail':{'R':[(18,5,.09,.10),(34,2.6,.07,.03)],'L':[(23,3,.07,.06)]},
    'Pathfinder_Kaitlin_archmage':{'L':[(30,3.2,.17,.16)]},
    'Pathfinder_Kaitlin_bandit_marksman':{'L':[(28,4,.12,.13)],'R':[(30,3,.06,.06)]},
    'Pathfinder_Kaitlin_modern_tactical':{'R':[(21,4.5,.12,.16)],'L':[(26,4,.12,.11)]},
    'Pathfinder_Kaitlin_observatory_scholar':{'R':[(23,3,.07,.10)]},
    'Pathfinder_Kaitlin_priestess_guard':{'L':[(35,3.1,.22,.12)]},
    'Pathfinder_Kaitlin_workwear':{'R':[(24,4,.13,.16)],'L':[(30,3,.14,.13)]},
    'Simple_Jason_bandit_marksman':{'sling':[(15,4,.15,.24),(119,4,.23,.06)]},
    'Special_Jason_steel_chainmail':{'R':[(15,6,.12,.19),(30,3,.14,.14)],'L':[(16,5,.13,.20),(29,4,.15,.15)]},
    'Special_Kaitlin_bandit_marksman':{'L':[(29,4,.14,.12)],'R':[(22,3,.07,.08)]},
    'Special_Kaitlin_observatory_scholar':{'L':[(30,4,.18,.14)],'R':[(23,3,.14,.13)]},
    'Special_Kaitlin_priestess_guard':{'L':[(36,3.2,.23,.10)]}
}
# Second set of local controls, selected on the triangle interiors rather than just the vertices.
touch={
  'Pathfinder_Jason_arcane_templar':{'waist':[(100,4,.06,.00)]},
  'Pathfinder_Jason_steel_chainmail':{'L':[(51,3,.13,.015),(61,3,.10,.02)],'waist':[(76,4,.055,.00),(105,7,.12,.00)]},
  'Pathfinder_Kaitlin_archmage':{'R':[(21,4,.065,.10)],'waist':[(40,7,.10,.00),(62,3,.045,0.),(83,4,.08,0.),(103,7,.11,0.)]},
  'Pathfinder_Kaitlin_bandit_marksman':{'chest':[(9,3,.065,0.),(22,3,.075,0.)],'waist':[(28,7,.105,0.),(38,4,.06,0.),(97,5,.09,0.)]},
  'Pathfinder_Kaitlin_observatory_scholar':{'L':[(42,3,.085,.00),(53,3,.09,.00)],'chest':[(10,2.5,.08,0.)],'waist':[(87,7,.12,0.)]},
  'Pathfinder_Kaitlin_priestess_guard':{'R':[(34,3,.13,.045),(74,4,.105,.00)],'waist':[(114,4,.08,.00)]},
  'Special_Jason_steel_chainmail':{'R':[(43,4,.12,.02)],'waist':[(28,6,.12,.00),(37,3,.065,.00),(104,4,.10,.00)]},
  'Special_Kaitlin_observatory_scholar':{'chest':[(10,3,.075,.00)],'waist':[(88,7,.12,.00)]},
  'Special_Kaitlin_priestess_guard':{'R':[(34,4,.14,.055),(74,3,.11,.0)],'waist':[(26,4,.085,.0)]}
}
def controls(r):
    vals=copy.deepcopy(relief.get(name(r),{}))
    if os.environ.get('HAND_CUT','R3')!='R2':
        for band,anchors in touch.get(name(r),{}).items():vals.setdefault(band,[]).extend(anchors)
    return vals
def outer_delta(k,label,grid,level,xyz,mask):
    output=np.zeros((len(grid),3))
    s=np.arange(len(grid))
    for i,sd,dr,dz in controls(specs[k]).get(label,[]):
        x,y=xyz[grid[i]].mean(0)[:2]
        lift=np.exp(-.5*((s-i)/sd)**2)*(1-mask[grid[:,0]])*(.75 if level==1 else 1.)
        output+=lift[:,None]*np.array([dr*x/np.hypot(x,y),dr*y/np.hypot(x,y),dz])
    output[[0,-1]]=0
    return output[:,None,:]
def reduce(k,level,prepared):
    r,b,a,mask,q,grids,pose=prepared
    idx=np.arange(len(a['v']),dtype=int)
    profile=profiles[name(r)]
    adjust=np.zeros_like(a['v'])
    info={}
    for label,grid in grids.items():
        pick,gap=pick_stations(grid,profile,label,pose,mask,level)
        columns=[0,1,3,5,6,7,9,11,12]if level==1 else [0,2,5,6,8,11,12]
        assignment=np.maximum(0,np.searchsorted(pick,np.arange(len(grid)),side='right')-1)
        for rank,i in enumerate(pick):
            col=columns
            if rank in (0,len(pick)-1) or label.startswith('lock') or (label=='waist'and (i<8 or i>120)):
                col=list(range(13))
            remap=np.array([min(col,key=lambda v:abs(v-c))for c in range(13)])
            idx[grid[assignment==rank]]=grid[i,remap]
        adjust[grid]=outer_delta(k,label,grid,level,a['v'],mask)
        info[label]=dict(first=len(grid),stations=pick.tolist(),profile=columns)
    tri=idx[a['t']]
    keep=(tri[:,0]!=tri[:,1])&(tri[:,1]!=tri[:,2])&(tri[:,0]!=tri[:,2])
    tri=tri[keep]
    ids,new=np.unique(tri,return_inverse=True)
    low=dict(v=a['v'][ids]+adjust[ids],t=new.reshape(-1,3),tex=a['tex'][ids],normal=a['normal'][ids])
    w=a['w'];w=w[np.isin(w['v'],ids)].copy();w['v']=np.searchsorted(ids,w['v']);low.update(w=w)
    out=bytearray();segs=[]
    for material,first,count,offset,nv,disabled in a['sec']:
        verts=ids[(ids>=offset)&(ids<offset+nv)]
        faces=tri[(tri[:,0]>=offset)&(tri[:,0]<offset+nv)]
        assert np.all((faces>=offset)&(faces<offset+nv))
        out+=struct.pack('<ii',len(verts),len(faces))
        packed=np.empty(len(verts),dtype=[('i','<i4'),('d','<f4',3)])
        packed['i']=verts-offset;packed['d']=adjust[verts]+a.get('correction',np.zeros_like(a['v']))[verts]
        out+=packed.tobytes()+np.searchsorted(verts,faces).astype('<i4').tobytes()
        segs.append((int(material),len(verts),len(faces)))
    low.update(segments=segs)
    return low,mask[ids],out,info,ids
def quality(v,t):
    p=v[t]
    area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    u,ix=np.unique(v,axis=0,return_inverse=True);f=ix.ravel()[t]
    edges=np.sort(np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]])),axis=1)
    _,count=np.unique(edges,axis=0,return_counts=True)
    return dict(degenerate=int((area<1.e-7).sum()),area=float(area.sum()*.5),open=int((count==1).sum()),nonmanifold=int((count>2).sum()))
def prepare(k,original=False):
    r,b,a,mask,q=inputs(k)
    grid=curves(a)
    if not original and os.environ.get('HAND_CUT','R4') not in ('R2','R3') and name(r) in bends:
        change=bend(k,(r,b,a,mask,q,grid,None)).astype('f')
        a=dict(a,correction=change,v=a['v']+change)
    return r,b,a,mask,q,grid,pose_fields(r,b,a,mask,q)
def diagnose(k,store=False):
    prepared=prepare(k);r,b,a,mask,q,grids,pose=prepared
    profiles[name(r)]
    out=bytearray(struct.pack('<i',270313 if 'correction'in a else 270312));result=[];issues=[]
    if 'correction'in a:
        for slot,first,count,offset,n,dis in a['sec']:
            out+=struct.pack('<ii',n,count)
            packed=np.empty(n,dtype=[('i','<i4'),('d','<f4',3)])
            packed['i']=np.arange(n);packed['d']=a['correction'][offset:offset+n]
            out+=packed.tobytes()+(a['t'][first//3:first//3+count]-offset).astype('<i4').tobytes()
    for level in (0,1,2):
        if level==0:low,m,info=a,mask,{}
        else:
            low,m,blob,info,ids=reduce(k,level,prepared);out+=blob
        stats=quality(low['v'].astype(float),low['t'])
        assert not stats['degenerate']and not stats['open'] and not stats['nonmanifold'],(k,level,stats)
        summary={}
        for p in phase:
            summary[p]=section(r['sex'],low,b,m,p,q,env(r['sex'],r['group'],p))
            if level:
                for part in ['saddle','strap']:
                    z=summary[p][part];prior=result[0]['stats'][p][part]
                    fraction=lambda rec:rec.get('penetrating',0)/max(1,rec['n'])
                    diff=round(100*(fraction(z)-fraction(prior)),3)
                    if diff>1. or z.get('low',0)<prior.get('low',0)-.15:issues.append([level,p,part,diff,z.get('low'),prior.get('low')])
        result.append(dict(tris=len(low['t']),area=stats,stats=summary,panels=info))
    doc=dict(name=r['name'],plan=profiles[name(r)],relief=controls(r),shape=bends.get(name(r),{}) if 'correction'in a else {},levels=result,inspect=issues)
    if store:
        path=hand/'cut';path.mkdir(exist_ok=True)
        (path/(k+'.rails')).write_bytes(out)
        save(path/(k+'.json'),doc)
    print(name(r),[v['tris'] for v in result],len(issues),str(issues[:2])[:132],flush=True)
    return doc
if __name__=='__main__':
    for k,r in specs.items():
        if r['kind']=='web':diagnose(k,True)
