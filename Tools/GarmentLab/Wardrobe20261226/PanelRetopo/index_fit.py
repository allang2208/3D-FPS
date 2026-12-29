from panels import *
from fit import limits,section

record=np.dtype([('first','<i4'),('p','<f4',3),('n','<f4',3),('t','<f4',3)])
def make(folder,profile):
    folder.mkdir(exist_ok=False,parents=True)
    src=work/'Original'
    inputs=manifest()
    assert inputs==json.loads((src/'input.json').read_bytes())
    (folder/'input.json').write_text(json.dumps(inputs,indent=2))
    plan=[]
    for key in keys:
        with (folder/(key+'.patch')).open('xb') as dst:
            dst.write(struct.pack('<i',291208))
            for lod in range(3):
                if key=='BlueWorld' and lod>0:
                    dst.write(struct.pack('<i',0))
                    continue
                base=src/(key+'_'+str(lod))
                v,tri,ss,names=render(base)
                data=np.zeros(len(v),dtype=record)
                data['first']=-1;data['p']=v['p']
                nuv=v.dtype['u'].shape[0]
                dt=np.dtype([('vi','<i4'),('v','<i4'),('p','<f4',3),('n','<f4',3),('t','<f4',3),('s','<f4'),('c','u1',4),('u','<f4',(nuv,2)),('b','<i4',(12,2))])
                for idx,start,count,off,ntri,offscreen,cloth in ss:
                    name=names[idx]
                    permitted=limits(name,profile)
                    if not permitted or offscreen or cloth:continue
                    ids=tri[off//3:off//3+ntri].ravel()
                    q=np.empty(len(ids),dt)
                    for k in ['p','u','c','b']:q[k]=v[k][ids]
                    q['n']=v['n'][ids,:3];q['t']=v['t'][ids,:3];q['s']=v['n'][ids,3]
                    q['vi']=ids;q['v']=ids
                    fan=[]
                    update,stats=section(q,permitted,fan)
                    # A shared ordinal is emitted only for matching attributes and a joined edge fan.
                    if not len(update):continue
                    vi=update['vi']
                    indices=np.argsort(vi)
                    vi=vi[indices]
                    z=update['n'][indices];x=update['t'][indices]
                    group=rowskey([np.asarray(fan)[indices],v['p'][vi],v['c'][vi],v['b'][vi],v['u'][vi],v['n'][vi,3],z,x])
                    _,first,inv,counts=np.unique(group,return_inverse=True,return_index=True,return_counts=True)
                    inv=inv.ravel()
                    keep=counts[inv]>=2
                    dest=vi[keep]
                    data['first'][dest]=vi[first[inv[keep]]]
                    data['n'][dest]=z[keep];data['t'][dest]=x[keep]
                    plan.append(dict(asset=key,lod=lod,part=name,tris=int(ntri),vertices=int(count),
                        saved=int((data['first'][dest]!=dest).sum()),**stats))
                # The owner's two distant LODs are normally regenerated from LOD0.
                # Freeze their original triangle sets even if few corners can be shared.
                if key!='BlueOwner' and (data['first']>=0).sum()<.015*len(v):
                    dst.write(struct.pack('<i',0))
                    print(key,lod,'leave original')
                else:
                    print(key,lod,'before',len(v),'share',np.count_nonzero((data['first']>=0)&(data['first']!=np.arange(len(v)))))
                    dst.write(struct.pack('<i',len(v)));data.tofile(dst)
    save(folder/'plan.csv',plan)
if __name__=='__main__':make(work/sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'normal')
