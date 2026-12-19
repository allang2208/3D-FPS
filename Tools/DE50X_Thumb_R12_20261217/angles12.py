from hand12 import *
def measure(p,b):
    mask=wts[:,J3]>.84
    tip=xform(p[:,mask],h);y=tip-tip.mean(1)[:,None,:]
    ref=END_LOCAL[mask]-END_LOCAL[mask].mean(0)
    # Use a best-fit frame over the actual skin, so corrective artifacts show up even if bones match.
    u,s,z=np.linalg.svd(ref.T@y)
    u[:,:,2]*=np.sign(np.linalg.det(u@z))[:,None]
    T=u@z
    steps=np.degrees(Rotation.from_matrix(T[1:].swapaxes(1,2)@T[:-1]).magnitude())
    root=(inv(b[:,WRI])@b[:,J1])[:,:3,3]
    lengths=norm(np.diff(b[:,THUMB][:,:,:3,3],axis=1))
    spans=norm(y[:,0]-y[:,-1])
    ids=np.arange(125,265)
    xform_err=norm(y[ids]@T[ids].transpose(0,2,1)-(y[125]@T[125].T)[None])
    return dict(anchor_max_cm=float(norm(root[ids]-root[125]).max()),
                phalanx_variation_cm=np.ptp(lengths[ids],axis=0).tolist(),
                tip_surface_peak_step_deg=float(steps[125:264].max()),
                tip_surface_peak_step_full_clip_deg=float(steps.max()),
                worst_frame=int(steps.argmax()),tip_surface_p95_residual_cm=float(np.percentile(xform_err,95)),
                pad_span_range_cm=np.ptp(spans[ids]).item(),start=int(ids[0]),end=int(ids[-1]))
if __name__=='__main__':
    a=np.load(root12/(sys.argv[1]+'.npz'))
    print(measure(P,B))
    print(measure(a['p'],a['bones']))
