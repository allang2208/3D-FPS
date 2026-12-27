"""Select a rigid, rear-raked seat which clears crouched forearms and still fits under load."""
from binding import aliases
from spans import *
from arrows import shaft
def mount(q,sex):
    origin=np.mean(q['arrow_tips'],0)+np.array(q['arrow_up'])*42
    rot=Rotation.from_euler('x',13.,degrees=True).as_matrix()
    shift=np.array([min(-.45,-29.75-origin[0]),-10.25-origin[1],0.])
    return lambda p:(p-origin)@rot.T+origin+shift,rot,shift
def tips(q,sex):
    fun,rot,shift=mount(q,sex)
    return dict(q,arrow_up=(rot@np.array(q['arrow_up'])).tolist(),arrow_tips=fun(np.array(q['arrow_tips'])).tolist())
def arm_vertices(m,pb,g,sex,pose):
    group=rigged(m,sex);body=rigged(pb,sex)
    wear=outfit(group,body,sex,g);gl=group['items'][g['pieces'][3]]
    base=gl.get('skin_meshes',{}).get(sex)or group['profiles'][body['body_mesh']]['native_bare_skin']
    cloud=[]
    for ref in (wear['shirt'],wear['gloves'],base):
        v,a,b=dressed(ref,sex,pose,'waist')
        joints=np.array([any(p in k['name']for p in ('lowerarm','hand_','upperarm','pinky','ring_','thumb','index_','middle_'))for k in b])
        w=a['w']
        focus=(np.bincount(w['v'],weights=w['w']*joints[w['b']],minlength=len(v))>.35)&(v[:,0]<-14.)&(v[:,2]>62.)&(v[:,2]<140.)
        t=a['t'][focus[a['t']].all(1)]
        cloud.extend([v[focus],v[t].mean(1)])
    return np.vstack(cloud)
def arrow_points(q):
    v=shaft(q)
    segments=np.array(q['arrow_tips'])[:,None,:]+np.linspace(40.,76.,181)[None,:,None]*np.array(q['arrow_up'])
    heads=np.array(q['arrow_tips'])[:,None,:]+v[None,v[:,2]>60.,:]
    return np.concatenate([segments,heads],axis=1).reshape(-1,3)
def sweep():
    pb,m,defs=read3('After')
    out={}
    for sex in rigs:
        for g in sets:
            label=sex+'_'+g['id']
            ref=beltref(m,sex,belts[-1],g['pieces'][1]);q=route(m,sex,belts[-1],g['pieces'][1])['quiver_motion']
            fun,rot,shift=mount(q,sex);new=tips(q,sex)
            candidates=[arrow_points(u)for u in [q,new]]
            a=shape(ref)[1];p=a['v'];sel=(red(ref)>.95)&(p[:,2]>70)
            report={}
            for pose in poses_to_fit:
                clouds=arm_vertices(m,pb,g,sex,pose)
                tree=cKDTree(clouds)
                values=[float(tree.query(x)[0].min())for x in candidates+[p[sel],fun(p[sel])]]
                report[pose]=values
            out[label]=report
            print(label,np.round(report['Crouch.Idle'],2),flush=True)
    save(cache/'rake_probe.json',out)
if __name__=='__main__':sweep()
