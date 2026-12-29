"""Per-section readback, matching oriented triangles even after the engine reorders the index buffer."""
from panels import *

def oriented(v,t):
    # Key by all undeformed material/skin data except the two basis axes.
    attr=rowskey([v['p'],v['u'],v['b'],v['c'],v['n'][:,3]])
    return attr[t]
def orderids(old,new):
    _,inv=np.unique(np.concatenate((old,new)).ravel(),return_inverse=True)
    n=len(old)
    code=inv.reshape(-1,3)
    columns=(code.argmin(axis=1)[:,None]+np.arange(3))%3
    code=np.take_along_axis(code,columns,axis=1)
    a=np.lexsort(code[:n].T);b=np.lexsort(code[n:].T)
    if not np.array_equal(code[:n][a],code[n:][b]):
        return None,None
    return (3*a[:,None]+columns[:n][a]).ravel(),(3*b[:,None]+columns[n:][b]).ravel()
def compare(root,out,tag):
    stats=[];summary=[];errors=[];repairs=[]
    for name in keys:
        for l in range(3):
            f=root/(name+'_'+str(l))
            g=out/(name+'_'+tag+'_'+str(l))
            va,ta,sa,labels=render(f);vb,tb,sb,other=render(g)
            if labels!=other:errors.append((name,l,'material order'))
            if len(sa)!=len(sb):errors.append((name,l,'section count'))
            summary.append(dict(asset=name,lod=l,tris_old=len(ta),tris_new=len(tb),verts_old=len(va),verts_new=len(vb),
                saved=len(va)-len(vb),saving_pct=round((1-len(vb)/len(va))*100,3)))
            for u in sa:
                slot,start,n,idx,nt,hidden,cloth=u
                a=ta[idx//3:idx//3+nt]
                q=sb[sb[:,0]==slot]
                if len(q)!=1:
                    errors.append((name,l,labels[slot],'section split'))
                    continue
                si,begin,m,offset,nf,disabled,bound=q[0]
                b=tb[offset//3:offset//3+nf]
                row=dict(mesh=name,lod=l,slot=labels[slot],old_tri=nt,new_tri=nf,old_verts=n,new_verts=m,cloth=cloth,hidden=hidden,
                         indexed_match=False,n95=None,nmax=None,t95=None,tmax=None,bind=None,repaired_zero=0)
                stats.append(row)
                if nt!=nf or disabled!=hidden or cloth!=bound:
                    errors.append((name,l,labels[slot],'triangle or section state'))
                    continue
                x,y=orderids(oriented(va,a),oriented(vb,b))
                # A zero tangent has no handed frame. UE repairs isolated invalid
                # Mikk corners during import. Only allow these explicitly below.
                if x is None and name=='GuardWorld' and l in (0,1) and labels[slot]=='PG_Iron':
                    x,y=orderids(packed(va,'pucb')[a],packed(vb,'pucb')[b])
                if x is None:
                    errors.append((name,l,labels[slot],'changed surface or weights'))
                    continue
                ix=a.ravel()[x];iy=b.ravel()[y]
                zero=(va['t'][ix,:3]==0).all(axis=1)
                changed_sign=va['n'][ix,3]!=vb['n'][iy,3]
                if (changed_sign&~zero).any():errors.append((name,l,labels[slot],'handedness'))
                if zero.any():
                    t=vb['t'][iy[zero],:3]
                    n=vb['n'][iy[zero],:3]
                    if (not name.startswith('Guard') or labels[slot] not in ('PG_Iron','PG_Bronze') or
                        not np.array_equal(n,va['n'][ix[zero],:3]) or
                        not np.all(np.abs(np.linalg.norm(t,axis=1)-1)<.01) or
                        not np.all(np.abs((n*t).sum(axis=1))<.012)):
                        errors.append((name,l,labels[slot],'invalid basis repair'))
                    row['repaired_zero']=int(zero.sum())
                    for i,j in zip(ix[zero],iy[zero]):
                        repairs.append(dict(asset=name,lod=l,slot=labels[slot],old=int(i),new=int(j),
                            position=va['p'][i].tolist(),before=va['t'][i,:3].tolist(),after=vb['t'][j,:3].tolist(),
                            original_sign=int(va['n'][i,3]),new_sign=int(vb['n'][j,3])))
                row['indexed_match']=True
                for k in ['n','t']:
                    z=angle(va[k][ix,:3],vb[k][iy,:3])
                    if k=='t':z=z[~zero]
                    if not np.isfinite(z).all():errors.append((name,l,labels[slot],'invalid axis'))
                    if (cloth or hidden) and z.max()>0:errors.append((name,l,labels[slot],'protected basis'))
                    if z.max()>(1.6 if k=='n' else 4.6):errors.append((name,l,labels[slot],'excess '+k))
                    row[k+'95']=round(float(np.percentile(z,95)),6)
                    row[k+'max']=round(float(z.max()),6)
                if cloth:
                    def bind(file,total):
                        w=np.fromfile(file.parent/(file.name+'_'+str(slot)+'.bind'),'V60')
                        return w.reshape(total,-1)
                    ba=bind(f,n)[ix-start]
                    bb=bind(g,m)[iy-begin]
                    row['bind']=np.array_equal(ba,bb)
                    if not row['bind']:errors.append((name,l,labels[slot],'cloth map'))
            print(name,l,len(ta),len(tb),len(va),len(vb),summary[-1]['saving_pct'])
    save(out/(tag+'-sections.csv'),stats)
    save(out/(tag+'-lods.csv'),summary)
    (out/(tag+'-repairs.json')).write_text(json.dumps(repairs,indent=2))
    (out/(tag+'-mismatches.json')).write_text(json.dumps(errors,indent=2))
    print('differences',len(errors),errors[:14])
    if errors:raise SystemExit(1)
if __name__=='__main__':
    compare(work/sys.argv[1],work/sys.argv[2],sys.argv[3])
