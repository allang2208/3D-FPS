"""Retain each game's dedicated interface, slot bindings and colour masks around the Retopo_R1 QR body."""
import sys
from align import *
def normal(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)
p0=np.load(ORIG/'pM4-M.npy')
axial=hv@p0[:3]+p0[3]
art_min=axial[:,0].min()
def map_host(k,src,M):
    v=src['v'];f=src['f'];idt=src['mat']
    aligned=(v-M[3])@np.linalg.inv(M[:3])
    fp=aligned[f].mean(1)
    dist,nearest=centers.query(fp,workers=3)
    match=(dist<.000065)
    if match.sum()<19000:raise RuntimeError('sparse match '+k)
    material=[]
    for i in range(3):
        counts=np.bincount(idt[match&(hi['mat'][nearest]==i)],minlength=int(idt.max()+1))
        if counts.max()<15:raise RuntimeError((k,i,counts))
        material.append(int(counts.argmax()))
    # The canonical core has a shallow open cut at the donor's adapter.
    # Long family members retain their full leading rim in the host frame.
    front=fp@p0[:3,0]+p0[3,0]
    native=np.isin(idt,material)
    keep=~native
    # Some supplied transition bars share the polymer slot but are separate islands.
    # Preserve those islands without duplicating any part of the QR panel.
    import scipy.sparse as sp
    graph=sp.coo_matrix((np.ones(f.size),(f.ravel(),np.roll(f,-1,axis=1).ravel())),shape=(len(v),)*2)
    count,labels=sp.csgraph.connected_components(graph,directed=False)
    island=labels[f[:,0]]
    total=np.bincount(island,minlength=count)
    overlap=np.bincount(island[match],minlength=count)
    use=np.bincount(island[front<art_min-.002],minlength=count)
    extra=(overlap==0)&(use>0)&(total>10)
    keep|=extra[island]
    # Roll the original front cuff shape onto the legacy start plane on the few
    # meshes supplied with an extended front instead of an open donor cut.
    x=aligned@p0[:3,0]+p0[3,0]
    face=(~keep)&(front<art_min)&(front>art_min-.003)
    tip=x[np.unique(f[face])].min() if face.sum()>150 else art_min
    tip=max(tip,art_min-.002)
    ref=low['v'].copy()
    if tip<art_min-.0001:
        a=ref@p0[:3,0]+p0[3,0]
        ref+=np.clip(1-(a-art_min)/.0045,0,1)[:,None]*(tip-art_min)*p0[:3,0][None,:]
    indices,subf=np.unique(f[keep],return_inverse=True)
    body=(ref@M[:3]+M[3]).astype('f')
    d={'v':np.concatenate([body,v[indices]]),'f':np.concatenate([low['f'],subf.reshape(-1,3)+len(body)]).astype('i'),
        'mat':np.concatenate([np.array(material,'i')[low['mat']],idt[keep]]),
        'n':np.concatenate([normal(low['n']@np.linalg.inv(M[:3]).T).astype('f'),src['n'][keep]])}
    # Preserve the approved UV0. Host-specific channels follow their matching source corners.
    # The loaned game materials are deliberately left unchanged.
    uv=low['uv0'].copy()
    art=atlas(src)
    src_uv=src[art]
    oldcorners=aligned[f].reshape(-1,3)
    pts=low['v'][low['f']].reshape(-1,3)
    neighbours=cKDTree(oldcorners).query(pts,k=6,workers=4)[1]
    cost=np.linalg.norm(src_uv.reshape(-1,2)[neighbours]-uv.reshape(-1,1,2),axis=2)
    closest=neighbours[np.arange(len(pts)),cost.argmin(1)]
    for name in src:
        if not name.startswith(('uv','color')):continue
        channels=src[name].shape[2]
        sampled=uv if name in ('uv0',art) else src[name].reshape(-1,channels)[closest].reshape(-1,3,channels)
        d[name]=np.concatenate([sampled,src[name][keep]])
    if np.linalg.det(M[:3])<0:
        for name in d:
            if name not in ('v','mat'):d[name][:len(low['f'])]=d[name][:len(low['f']),::-1].copy()
    report=dict(retained=int(keep.sum()),shared=int(len(low['f'])),slots=material,axis=M.tolist(),front=float(tip),fit=int(match.sum()),source=len(f),channels=list(d))
    return d,report
def svch(d):
    # Use the receiver and shoulder landmarks from the existing SVCh visual family.
    v=d['v'];x=(v[:,1]-.065)
    v[:,0]=(v[:,0]-.000688)*.95-.005
    v[:,1]=.0378+np.interp(x,[-.0135,0,.035,.18],[-.0024,.0105,.038,.17862])
    v[:,2]=(v[:,2]-.0615)*.94+.0593
    d['n']=normal(d['n']/np.array([.95,1.,.94])).astype('f')
def run(k):
    # A762 has a 24k cap on the live render buffer. Use its native unreduced
    # source to keep the original mount and rebuild under that same cap.
    srcname={'SVCH':'pQBZ','A762':'pA762'}.get(k,k)
    src=dict(np.load(ORIG/(srcname+'.npz')))
    m=fit(k,src)
    data,row=map_host(k,src,m)
    if k=='SVCH':svch(data)
    print(k,row['slots'],row['retained'],row['fit'],'front',round(row['front'],6),flush=True)
    np.savez(W/(k+'-mounted.npz'),**data)
    write(W/(k+'-fit.json'),row)
if __name__=='__main__':
    for k in (sys.argv[1:] or [*qr,'SVCH']):
        try:run(k)
        except Exception as e:print('NEEDS FRAME',k,e,flush=True)
