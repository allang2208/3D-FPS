from corpus import *
import guarded,types
def bank(path):
    root=V/'fast';root.mkdir(exist_ok=True)
    f=root/path.name.replace('.npy','.npz')
    if f.exists():
        z=np.load(f)
        return types.SimpleNamespace(**{n:np.ascontiguousarray(z[n]) if n not in ['nb','no']else int(z[n])for n in z.files})
    k,l=path.stem.split('_')
    v=compact(k,l,'lod')
    np.savez(f,**{n:getattr(v,n) for n in 'nb no parents ix refs p skin face weld spec index delta faceid'.split()})
    return v
def activate(tag):
    lib=ctypes.CDLL(str(V/(tag+'.dll')));lib.scan.argtypes=guarded.guard.scan.argtypes;guarded.guard=lib
def evalset(path,args):
    v=bank(path);x=np.load(path)
    m,c,d=simulate(v,x,args)
    n=m['l']+m['r'];wr=m['wl']+m['wr'];b=n>0
    return dict(pair=path.stem,samples=len(n),bad=int(b.sum()),total=int(c.sum()),wrist=int(wr.sum()),peak=int(n.max()),mm=float(d[:,0].max()),faces=v.faceid[c>0].tolist(),indexes=np.flatnonzero(b).tolist())
if __name__=='__main__':
    tag=sys.argv[1];activate(tag)
    start=time.time();paths=sorted((V/'bank').glob('*.npy'))
    with ThreadPoolExecutor(6)as pool:
        rows=list(pool.map(lambda p:evalset(p,int(sys.argv[2])),paths))
    print(tag,len(rows),[sum(r[n]for r in rows)for n in ['samples','bad','total','wrist']],round(time.time()-start,2))
    print([(r['pair'],r['total'],r['wrist'],r['mm'])for r in sorted([r for r in rows if r['bad']],key=lambda r:-r['mm'])[:6]])
    save(V/(tag+'-'+sys.argv[2]+'.json'),rows)
