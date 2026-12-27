"""Shoulder-saddle fit, cargo contact and tethers, preserving native CPD and skin."""
from draft import *
sys.path.insert(0,str(P/'Tools/BackpackFit'))
sys.path.insert(0,str(lab/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
from fit_sling import update_hanging
from preserve_sections import repair
assert rwt.available()
contacts=contact_map('Before')
sim=np.load(cache/'Cloth/VBD.npz')
def zoff(sex):return 7 if sex=='Kaitlin'else 0
def lift(v,sex):
    # Use the sewn, simulated crown of each side to determine local take-up under load.
    val=np.zeros(len(v))
    for hand,sign in [('L',-1.),('R',1.)]:
        name=sex+hand
        vbd=sim[name];base=sim[name+'_sewn']
        depth=(np.linalg.norm(base[:,:,1:],axis=2)-np.linalg.norm(vbd[:,:,1:],axis=2))*100.
        sh=v[:,0]*sign
        coord=np.clip((sh-9)*2.,0.,len(base)-1.)
        arc=np.clip((14.-v[:,1])*1.,1.,27.)
        val=np.where(sh>0,raster(depth,coord,arc),val)
    return np.clip(val,-.11,.28)
def direction(v,sex):
    xy=v[:,:2].copy();xy[:,0]*=1.-.65*smooth((v[:,2]+zoff(sex)-125)/13.)
    z=np.maximum(0.,(v[:,2]+zoff(sex)-132.)*.95)
    return norm(np.c_[xy,z])
@njit(cache=True)
def clear(v,dirs,env):
    out=np.full(len(v),-4.,np.float32)
    for i,(x,y,z)in enumerate(v):
        step=.19
        for k in range(66,-22,-1):
            d=k*step
            dx=x+dirs[i,0]*d;dy=y+dirs[i,1]*d;dz=z+dirs[i,2]*d
            a=int(round(math.atan2(dy,dx)*AN/TAU))%AN
            j=int(round((dz-Z0)/STEP))
            if 0<=j<NZ and math.sqrt(dx*dx+dy*dy)<env[j,a]:
                out[i]=d+step*.5
                break
    return out
def smooth_displacements(v,d):
    # Enforce a smooth gradient across the two woven faces without welding render vertices.
    k=cKDTree(v)
    dist,nn=k.query(v,k=min(len(v),52))
    w=np.exp(-.5*(dist/1.05)**2)
    w/=w.sum(1,keepdims=True)
    aim=d[nn]-.26*dist
    d=np.maximum(d,(aim.max(1)*.84+d*.16))
    for _ in range(4):
        smooth=(d[nn]*w).sum(1)
        d=np.maximum(smooth,d-.095)
    return (d[nn]*w).sum(1)
def strap(v,msk,sex,ref,group):
    pick=np.flatnonzero(msk<.995)
    orig=v[pick];aim=direction(orig,sex)
    posed=[];envs=[];drift=lift(orig,sex)
    for pose in poses_to_fit:
        x,_,_=dressed(ref,sex,pose,'spine')
        y=x[pick]
        env=fields('Before',sex,group,pose)['radial']
        field=maximum_filter(env,(2,2),mode=('nearest','wrap'))
        posed.append(clear(y,aim,field));envs.append(field)
    b,r,c=posed
    reach=np.maximum(b+.33,np.minimum(np.maximum(r,c)+.21,b+1.15))
    reach+=drift*smooth((orig[:,2]+zoff(sex)-135.)/6.)
    reach=np.clip(reach,-2.75,8.75)
    d=smooth_displacements(orig,reach)
    # Take the inner face at each station; do not flatten the straps to the contact surface.
    disp=aim*d[:,None]
    out=np.zeros_like(v)
    out[pick]=disp
    return out
def static_bank(ref,shell,delta,yshift):
    R,_=placement(ref)
    local=(delta-[0.,yshift,0.])@R
    return np.c_[shell['v'],local]
def map_weights(a,target,displacement):
    # Geometry-coupled fit weights only; keep each original skin and all motion colours untouched.
    v=target['v'];n=target['normal']
    encoded=np.c_[.5+displacement/32.,.5-displacement/32.]/3.
    tri=a['t']
    p,q,r=a['v'][tri].astype(float).transpose(1,0,2)
    e,f=q-p,r-p
    magnitude=np.linalg.norm(np.cross(e,f),axis=1)
    aspect=magnitude/np.maximum(1.e-12,(e*e+f*f).sum(1))
    for tiny in (.00004,.0006,.003,.025):
        clean=tri[(magnitude>tiny)&(aspect>tiny*2)]
        try:
            mask,src=rwt.find_matches_closest_surface(a['v'],clean,a['normal'],v,n,encoded,1.55**2,110.,False)
            break
        except RuntimeError as error:
            if 'barycentric' not in str(error) or tiny==.025:raise
    err=int((~mask).sum())
    if err:
        tree=cKDTree(a['v']);dist,index=tree.query(v[~mask])
        src[~mask]=encoded[index]
    return (src[:,:3]-src[:,3:])*48.,dict(barycentric=int(mask.sum()),nearest=err)
def soften_contact(support):
    high=maximum_filter(support,size=(3,3),mode='nearest')
    low=gaussian_filter(support,(3.,3.))
    return gaussian_filter(np.maximum(high-.025,low),(1.35,1.35))
def pad(points,faces,body,sex,belts_y,gravity):
    depth=rear(points,faces,1.)
    xx=np.arange(144)[:,None]*STEP-25.
    x=np.abs(xx)
    zz=zgrid[None,:]+zoff(sex)
    # Backpads see the common, occupied rear belt below the lumbar pad, never the hanging quiver shaft.
    inter=np.sort(belts_y[:3],axis=0)[1]
    limit=np.where((zz>89)&(zz<105.)&(x<14.),np.minimum(inter,body+3.2),-999)
    torso=np.maximum(body,limit)
    valid=(torso>-998.)&(depth>-998)&(x<17.8)&(zz>=89)&(zz<149)
    if not valid.any():raise ValueError('No back pad')
    need=depth+torso+.24
    patch=valid&(x<11.)&(zz>103.)&(zz<142.)
    if gravity:
        shift=-float(np.clip(np.percentile(need[patch],88),-2.2,6.7))
        return np.tile([0.,shift,0.],(len(points),1)),shift
    wanted=fill(np.where(valid,need,-999))
    # Keep the cargo volume. Redistribute only the compressible torso-facing wall.
    push=np.clip(soften_contact(np.clip(wanted,-2.7,9.8)),-2.75,9.8)
    base=float(np.clip(np.percentile(push[patch],62),-.95,6.85))
    grid=lambda f:raster(f,(points[:,0]+25.)/STEP,(points[:,2]-Z0)/STEP,base)
    inside=grid(fill(depth))-points[:,1]
    d=grid(push)-base
    xfade=smooth((20.-np.abs(points[:,0]))/5.2)
    zfade=smooth((points[:,2]+zoff(sex)-87.)/6.)*smooth((153.-zoff(sex)-points[:,2])/6.)
    fade=smooth(1.-np.maximum(0.,inside-.28)/(7.5+abs(d)*1.2))
    delta=np.zeros_like(points)
    delta[:,1]=-base-d*fade*xfade*zfade
    return delta,-base
def rigid_or_moving(a,v,m,q):
    if q['rigid_mesh']:
        R,pos=placement(q)
        _,shell=shape(q['rigid_mesh'])
        return shell['v']@R.T+pos,shell['t'],shell
    f=np.array(q['current_and_previous_wpo'])
    points=v+((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*m[:,None]
    tri=a['t'];s=slots(a)
    tri=tri[(m[tri].min(axis=1)>.975)&(s!=1)&(s!=2)]
    return points,tri,None
def hanging(sex,old,delta,v,displ,env):
    b,a=shape(rigged(basepb,sex)['body_mesh'])
    bones=[dict(name=x['name'],position=x['tf'][:3],rotation=x['tf'][3:7])for x in b]
    torso=env['radial'].copy();torso[torso<3.]=np.nan
    surf=dict(polar_z=zgrid,angles=angles,radius=torso,centers=np.zeros((len(zgrid),2)))
    tree=cKDTree(v)
    def warp(p):
        d,i=tree.query(p,k=6)
        w=1./np.maximum(.1,d)
        return np.sum(displ[i]*(w/w.sum(1,keepdims=True))[:,:,None],axis=1)
    return update_hanging(old,delta,warp,surf,bones,lambda x:x)
def solution_bag(sex,g,item,waist,recipe_root=None):
    recipe_root=recipe_root or author/'Recipes'
    s=g['pieces'][1];gid=g['id']
    q=contacts[sex,item,s];ref=q['harness'];static=q['rigid_mesh']
    path=item[3:].split('_')[0].capitalize()+'_'+sex+'_'+gid
    gravity=item==bags[3]
    dest=recipe_root/('Web_'+path+'.json')
    if dest.is_file():return read(dest)
    bones,levels=unpack(key(ref));a=levels[0]
    m=red(ref);v=a['v'].astype(float);t=a['t']
    env=fields('Before',sex,g,'rest')
    views=[fields('Before',sex,g,pose)['back']for pose in poses_to_fit]
    body=np.maximum(views[0],np.minimum(np.maximum(views[1],views[2])-.11,views[0]+.81))
    cloud,faces,shell=rigid_or_moving(a,v,m,q)
    shift,step=pad(cloud,faces,body,sex,waist,gravity)
    strap_d=strap(v,m,sex,ref,g)
    outfit=rigged(basepb,sex)['outfits'][item]
    support=outfit['backpack_motion'].get('support_by_shirt',{}).get(s,outfit['backpack_motion'])
    translation=np.array([0.,step,0.])
    if static:
        base=outfit['rigid_pack']
        loc=base.get('location_by_shirt',{}).get(s,base['location'])
        pos=np.asarray(loc)+translation
        _,atrest=placement(q)
        original=cloud-atrest+loc
        displacement=shift[cKDTree(cloud).query(v)[1]]
    else:
        original=v
        displacement=shift
    w=m*m if gravity else m
    move=displacement*w[:,None]+strap_d*(1.-w[:,None])
    # Refit stitched rings only, preserving rigid buckles. Avoid including the dense moving shell in the graph.
    ia=np.isin(slots(a),[1,2]) if not static else np.ones(len(t),bool)
    selected,inverse=np.unique(t[ia].reshape(-1),return_inverse=True)
    result,stats=repair(v[selected],(v+move)[selected],inverse.reshape(-1,3),m[selected])
    move[selected]=result-v[selected]
    if not np.isfinite(move).all()or np.max(np.linalg.norm(move,axis=1))>15.5:raise ValueError(path)
    features=dict(sex=sex,item=item,sets=[gid],shirts=[s],shift=step)
    row=dict(**features,kind='Harness',id='Web_'+path,source=ref,sections=stats)
    if static:
        row['location']=pos.tolist()
        if gravity:
            row['hanging']=hanging(sex,outfit['hanging_pack_by_shirt'].get(s,outfit['hanging_pack']),translation,v,move,env)
        else:
            r=dict(**features,kind='Cargo',id='Pad_'+path,source=static)
            save_delta(r,[static_bank(q,shell,shift,step)])
            save(recipe_root/(r['id']+'.json'),r)
    ids=np.unique(faces)
    cargo=(original+shift)[ids]
    row['support']=dict(pivot=(np.asarray(support['pivot'])+translation).tolist(),bounds_min=cargo.min(0).tolist(),bounds_max=cargo.max(0).tolist())
    transfers=[];moves=[move]
    for level in levels[1:]:
        d,stats=map_weights(a,level,move)
        transfers.append(stats);moves.append(d)
    row['rwt']=transfers
    save_delta(row,moves)
    save(dest,row)
    print(path,round(step,2),round(float(abs(move).max()),2),row['sections'],flush=True)
    return row
def generate():
    with np.load(cache/'BeltR2/rest.npz')as belt_back:
        for sex in rigs:
            for g in sets:
                for item in bags:
                    if len(sys.argv)>1 and not any(f in (sex+'_'+g['id']+'_'+item)for f in sys.argv[1:]):continue
                    solution_bag(sex,g,item,belt_back[sex+'_'+g['id']])
if __name__=='__main__':generate()
