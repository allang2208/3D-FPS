from anatomy import *
def n9(key,variant=0):
    a=previous(key)
    b,u,delta=pose9(a,variant)
    return a,b,u,delta
def write9(k,variant):
    a,b,u,delta=n9(k,variant)
    ids=np.flatnonzero(u>0)
    local=inv(a['actors'][ids,0].astype('d'))
    p=deform(b[ids].astype('d'))
    delta=pose9(previous('inspect'))[2]
    p[:,zone]=[skin(skin_matrix(b[i]),ref[zone]+delta*u[i]) for i in ids]
    ps=xform(p,local)
    pose=local[:,None]@a['actors'][ids]
    np.savez(work/(k+str(variant)+'_trial.npz'),p=ps.astype('f'),m=pose,ids=ids)
def write50():
    a=eagle()
    ids=np.arange(123,738)
    g=inv(a['actors'][ids,0])
    p=a['p'][ids].copy()
    p[:,zone]=[pose50(a,i) for i in ids]
    np.savez(work/'de_trial.npz',p=xform(p,g).astype('f'),m=g[:,None]@a['actors'][ids],ids=ids)
if __name__=='__main__':
    for k in inspects:write9(k,0)
    write50()
    np.savez(work/'test.npz',zone=zone,front=zone[s>7.],tri=faces,weights=weight)
