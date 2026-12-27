"""Audit the reloaded shell in its own rigid frame. Test arrow points against every lining section."""
from binding import aliases
from arrows import cut,cavity,shaft,ConvexHull
from fit_scan import *
from quiver_sweep import mount,arrow_points,arm_vertices
def check():
    pb,m,_=read3('Holster')
    reports=[]
    for r in aliases():
        if not r.get('previous_mount'):continue
        ref=r['dest'];sex=r['sex']
        new=route(m,sex,belts[-1],r['shirts'][0])['quiver_motion'];old=r['old_motion']
        origin=np.mean(old['arrow_tips'],0)+np.asarray(old['arrow_up'])*42
        R=np.array(r['rake_matrix']);shift=np.array(r['shift_cm'])
        inv=lambda v:(v-origin-shift)@R+origin
        tips=inv(np.array(new['arrow_tips']))
        assert np.allclose(tips,old['arrow_tips'],atol=.0001)
        body=shaft(new)@R;up=np.asarray(new['arrow_up'])@R
        head=body[body[:,2]<47.]
        local=head[:,:2]-head[:,2:3]*(up[:2]/up[2])
        local=np.vstack([local,cut(body,shape(new['arrow_mesh'])[1]['t'],22.)-22.*up[:2]/up[2]])
        hull=local[ConvexHull(local).vertices]
        for level in range(3):
            for pose in ['rest','Rifle.Idle','Crouch.Idle']:
                v,t,_,_=cavity(ref,level,sex,pose)
                v=inv(v)
                lo=v[t,2].min();hi=v[t,2].max()
                walls=[]
                for z in np.linspace(lo+.20,hi-.25,100):
                    eq=ConvexHull(cut(v,t,z)).equations
                    points=tips[:,:2]+(z-tips[:,2:3])*(up[:2]/up[2])
                    envelope=points[:,None,:]+hull[None,:,:]
                    walls.append(-np.max(envelope@eq[:,:2].T+eq[:,2],axis=(1,2)))
                reports.append(dict(suit=r['sets'],sex=sex,mesh=ref,level=level,pose=pose,min_side=np.min(walls,axis=0).tolist(),floor_cm=float(tips[:,2].min()-lo)))
        print(r['id'],round(min(min(x['min_side'])for x in reports[-9:]),3),flush=True)
    assert len(reports)==198
    save(art/'Holster/shaft_clearance.json',reports)
    if min(min(q['min_side'])for q in reports)<.08:raise RuntimeError('arrowhead projection')
    if min(q['floor_cm']for q in reports)<.8:raise RuntimeError('arrow floor')
    check_frames(pb,m)
def check_frames(pb,m):
    cs=contact_map('Holster');report={}
    for sex in rigs:
        for g in sets:
            tag=sex+'_'+g['id']
            s=g['pieces'][1]
            ref=beltref(m,sex,belts[-1],s)
            q=route(m,sex,belts[-1],s)['quiver_motion']
            rod=arrow_points(q)
            snap={}
            for pose in ['rest','Rifle.Idle','Crouch.Idle']:
                arms=arm_vertices(m,pb,g,sex,pose)
                tree=cKDTree(arms)
                lods=[]
                for level in range(3):
                    v,a,_=dressed(ref,sex,pose,'waist',level)
                    moving=v[(red(ref,level)>.98)&(v[:,2]>68.)]
                    lods.append(float(tree.query(moving,distance_upper_bound=12.)[0].min(initial=12.)))
                snap[pose]=dict(shaft_cm=float(tree.query(rod)[0].min()),housing_cm=lods)
                # Sample the rigid arrows at the actual pose in the spine frame against every pack, including belt bands.
                _,hip,sp=poses(sex,pose)
                line=transform(rod,np.linalg.inv(sp)@hip)
                minima=[]
                for it in bags:
                    c=cs[sex,it,s]
                    v,a,b=dressed(c['harness'],sex,pose,'spine')
                    f=np.asarray(c['current_and_previous_wpo']);mask=red(c['harness'])
                    v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
                    if c['rigid_mesh']:
                        R,pos=placement(c)
                        v=np.vstack([v,shape(c['rigid_mesh'])[1]['v']@R.T+pos])
                    # Query only the band of the cargo near the shaft.
                    v=v[(v[:,0]>line[:,0].min()-9)&(v[:,0]<line[:,0].max()+9)]
                    minima.append(float(cKDTree(v).query(line,distance_upper_bound=9.)[0].min(initial=9.)))
                snap[pose]['packs_cm']=dict(zip(bags,minima))
            report[tag]=snap
            print(tag,round(snap['Crouch.Idle']['shaft_cm'],2),round(min(snap['Crouch.Idle']['housing_cm']),2),flush=True)
    save(art/'Holster/forearms.json',report)
if __name__=='__main__':check()
