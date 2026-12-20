from pose_data import *
import gzip
def make(P,h):
    Q=np.eye(4)
    Q[:3,:3]=rot(h[3:7])
    Q[:3,3]=h[:3]*P
    return Q
for n in ['m249_0','super90_0','m16a2_0','m16a2_2','saiga12k_0']:
    d=work/n
    for kind in ['gloves','skin']:
        data=json.load(gzip.open(work/(n+'_'+kind+'.json.gz'),'rt'))
        p=np.array(data['positions'])*10
        t=np.array(data['triangles'])
        bind={k.lower():make(10,np.array(v)) for k,v in data['rest'].items()}
        cols={k:j for j,k in enumerate(bind)}
        wt=np.zeros((len(p),len(cols)))
        for i,w in enumerate(data['weights']):
            for k,v in w.items():wt[i,cols[k.lower()]]=v
        P=pose(d/'now.pose')
        use=['hand_l']+left(P)
        valid=wt[:,[cols[k] for k in use if k in cols]].sum(1)>.45
        f=t[valid[t].all(1)]
        group=wt[f].mean(1).argmax(1)
        labels=np.array(list(bind))[group]
        for fn in [d/'now.pose',d/'prior.pose',*d.glob('historical*.pose')]:
            pos=pose(fn)
            dq=[]
            for k in bind:
                dq.append(make(1,pos[k])@np.linalg.inv(bind[k]) if k in pos else np.eye(4))
            mats=(wt@np.array(dq).reshape(len(cols),16)).reshape(-1,4,4)
            x=(mats[:,:3,:3]@p[:,:,None]).squeeze(-1)+mats[:,:3,3]
            if fn.stem.startswith('historical'):
                with fn.with_suffix('.'+kind).open('wb') as out0:
                    np.array([len(p),t.size],'i').tofile(out0)
                    x.astype('f').tofile(out0);t.astype('i').tofile(out0)
            np.savez(work/(n+'_'+fn.stem+'_'+kind+'.npz'),p=x,f=f,labels=labels)
        print(n,kind,len(f))
