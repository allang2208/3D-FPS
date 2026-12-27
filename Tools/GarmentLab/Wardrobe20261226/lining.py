"""Retopologize sewn sleeves at each UE rest pose. Preserve existing fingers and armour topology."""
from metrics import *
import gzip
from scipy.ndimage import map_coordinates
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(lab/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
if not rwt.available():raise RuntimeError(rwt.load_error)
measure=read(work/'SleeveR1/measure.json')
forms=np.load(work/'SleeveR1/VBD.npz')
ward=read(batch/'Before/inventory.json')
outdir=source/'SleeveR1/Retopo'
m=read(batch/'Before/modular_outfits.json')
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-10)
def style(g):
    return dict(Heavy='Gambeson',Magic='Twill',Tactical='Ripstop',Work='Jersey',Marksman='Jersey')[g['family']]
def generate(g,rig,sex='Jason'):
    body=rigged(m,sex)
    item=g['pieces'][1]
    ref=body['items'][item]['rig_meshes'][rig]
    k=key(ref)
    b,l=unpack(k,True)
    label=style(g)
    params=measure[label]
    idx={q['name']:i for i,q in enumerate(b)}
    xyz=np.array([q['tf'][:3]for q in b])
    grid=forms[label];coord=list(measure).index(label)
    radii=np.linalg.norm(grid[:,:,:2]-[coord*.36,0.],axis=2)*100
    normalizer=np.median(radii,axis=1,keepdims=True)
    # Preserve sewn folds but constrain large movements to the inside of the hard lames.
    folds=np.clip(radii/normalizer,.925,1.075)
    folds=np.pad(folds,((0,0),(0,1)),mode='wrap')
    drop=np.array(params['drop'])/params['drop'][-1]
    section=np.array(params['outer'])
    data=dict(source=ref,digest=ward['assets'][k]['sha256'],style=label,positions=[],normals=[],uv=[],weights=[],triangles=[],transfer={})
    sv=l['v'];sn=l['normal'];st=l['t'];sw=l['w']
    dirs=[rig[-1]] if rig.endswith(('_l','_r')) else ['l','r']
    for side in dirs:
        anchor,elbow,hand=[xyz[idx[j+'_'+side]] for j in ['upperarm','lowerarm','hand']]
        upper=elbow-anchor;lower=hand-elbow;length=np.linalg.norm(upper);fore=np.linalg.norm(lower)
        scale=length/27.77
        allowed=[i for name,i in idx.items() if name.endswith('_'+side) and name.startswith(('upperarm','lowerarm','clavicle','hand_'))]
        channels=[b[i]['name']for i in allowed]
        src=np.zeros((len(sv),len(allowed)),dtype='f')
        for i,slot in enumerate(allowed):
            pick=sw['b']==slot
            src[sw['v'][pick],i]=sw['w'][pick]
        mask=src.sum(1)>.65
        ids,ft=np.unique(st[mask[st].all(1)],return_inverse=True)
        if len(ids)<100:raise RuntimeError((ref,side,len(ids)))
        def panel(bone,origin,axis,stations,radial,cover,blend,n):
            ratio=np.array(stations);count=len(ratio)
            h=np.clip(ratio*.50+(.5 if bone=='lowerarm' else 0),0,1)
            theta=np.arange(n)/n*2*np.pi
            phi=np.stack([np.cos(theta),np.sin(theta)],axis=1)
            z=unit(axis);x=unit(np.cross(z,np.eye(3)[np.argmin(abs(z))]));y=np.cross(z,x)
            normal=phi@np.stack([x,y])
            # Fit the solver output to the smaller radius of the articulated underlayer.
            field=map_coordinates(folds,np.meshgrid(h*(len(folds)-1),np.arange(n)*36./n,indexing='ij'),order=1,mode='nearest')
            r=scale*np.array(radial)[:,None]*field
            rings=origin+ratio[:,None,None]*axis+r[:,:,None]*normal
            ns=unit(np.cross(np.roll(rings,-1,1)-np.roll(rings,1,1),np.gradient(rings,axis=0)))
            v=rings.reshape(-1,3)
            norms=ns.reshape(-1,3)
            tris=[]
            for j in range(count-1):
                for i in range(n):
                    p=j*n+i;q=j*n+(i+1)%n
                    tris.extend([[p,q+n,q],[p,p+n,q+n]])
            ok,match=rwt.find_matches_closest_surface(sv[ids],ft.reshape(-1,3),sn[ids],v,norms,src[ids],3.6**2,83.,False)
            # The closest layer is often the inward-facing lining of a thick double-walled sleeve.
            inner,w2=rwt.find_matches_closest_surface(sv[ids],ft.reshape(-1,3),-sn[ids],v,norms,src[ids],3.9**2,83.,False)
            match[~ok]=w2[~ok]
            ok=ok|inner
            if not ok.any():raise ValueError('Unmatched '+str((rig,side,bone)))
            mix=rwt.inpaint(v,np.array(tris,dtype='i'),match,ok,False)
            mix=np.maximum(mix,0)
            mix/=np.maximum(mix.sum(1,keepdims=True),1.e-7)
            influence=np.repeat(np.array(blend),n)
            if not np.isfinite(mix).all():raise RuntimeError('inpainting '+rig)
            mix*=influence[:,None]
            joint=bone+'_'+side
            mix[:,channels.index(joint)]+=1-influence
            offset=len(data['positions'])
            # One duplicated edge carries the cylindrical UV seam with identical boundary weights and normals.
            meridian=np.r_[0,np.linalg.norm(np.diff(rings,axis=0),axis=2).mean(1).cumsum()]
            for j in range(count):
                for i in range(n+1):
                    f=j*n+i%n
                    p=offset+j*(n+1)+i
                    data['positions'].append(v[f].tolist())
                    data['normals'].append(norms[f].tolist())
                    data['uv'].append([i/n*cover,float(meridian[j]/16.)])
                    a=mix[f]
                    choices=[int(k)for k in np.argsort(-a)[:4] if a[k]>.0003]
                    total=sum(float(a[z]) for z in choices)
                    data['weights'].append([[channels[k],float(a[k])/total]for k in choices])
                    if i and j:data['triangles'].extend([[p-n-2,p,p-n-1],[p-n-2,p-1,p]])
            for j,sign in ((0,-1),(count-1,1)):
                c=len(data['positions'])
                data['positions'].append((origin+axis*ratio[j]).tolist())
                data['normals'].append((z*sign).tolist())
                data['uv'].append([cover*.5,float(meridian[j]/16.+sign*.015)])
                data['weights'].append([[joint,1.]])
                for i in range(n):
                    p=offset+j*(n+1)+i
                    data['triangles'].append([c,p,p+1] if sign<0 else [c,p+1,p])
            data['transfer'][joint]=dict(surface=int(ok.sum()),inpaint=int((~ok).sum()),rings=count,segments=n,length_cm=float(np.linalg.norm(axis)))
        shoulder=float(np.clip(section[0]*1.055,6.16,7.34))
        u=[-.194,-.168,-.128,-.076,.004,.06,.095,.135,.24,.41,.64,.81,.94,1.012,1.052]
        radii_u=shoulder*np.array([.09,.41,.67,.85,.97,.986,.971,.91,.735,.61,.475,.413,.35,.26,.075])
        if g['id']=='bandit_marksman':
            # Closed shoulder return under a cropped sleeve. Leave native forearm and elbow exposed.
            panel('upperarm',anchor,upper,[-.165,-.13,-.085,-.02,.032,.082,.15,.218,.265,.285],
                [.6,3.,4.58,5.53,5.77,5.78,5.38,4.57,3.15,.58],2,[0,.03,.05,.04,.1,.13,.15,.21,.12,0],24)
            continue
        panel('upperarm',anchor,upper,u,radii_u,2,[0,0,.015,.035,.055,.085,.18,.28,.4,.42,.42,.28,.12,.05,0],24)
        extend=label in ['Twill','Jersey']
        v=[-.125,-.1,-.055,.012,.075,.15,.25,.38,.52]
        r=[.38,1.97,2.94,3.32,3.51,3.59,3.52,3.29,2.9]
        q=[0,.02,.05,.08,.14,.22,.22,.27,.2]
        if extend:
            v.extend([.67,.81,.9,.965,1.01,1.057,1.078]);r.extend([2.65,2.45,2.22,2.02,1.84,1.32,.38]);q.extend([.32,.34,.27,.18,.14,.05,0])
        else:
            v.extend([.61,.64]);r.extend([1.69,.47]);q.extend([.05,0])
        panel('lowerarm',elbow,lower,v,r,1,q,20)
    path=outdir/g['id']/(rig+('_Kaitlin' if sex=='Kaitlin' else '')+'.json.gz')
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),compresslevel=4,mtime=0))
    return len(data['triangles'])
if __name__=='__main__':
    for g in ward['sets']:
        if g['id'] in ('bandit_marksman','priestess_guard'):continue
        for rig in sorted(set(m['items'][g['pieces'][1]]['rig_meshes'])-{'Jason'}):
            try:
                n=generate(g,rig)
                if rig=='Body' and g['id'] in ['archmage','observatory_scholar']:generate(g,rig,'Kaitlin')
                print(g['id'],rig,n,flush=True)
            except Exception as ex:
                import traceback
                print(g['id'],rig,traceback.format_exc(),flush=True)
