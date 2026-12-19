from anatomy import *
errors={}
for f in (work/'CloseRead').glob('*.npz'):
    k=f.stem
    a=np.load(f);ids=a['ids'];p=a['p'][:,zone]
    if k=='de':
        src=eagle()
        q=np.array([pose50(src,i) for i in ids])
    else:
        src=np.load(clips/(k+'.npz'))
        delta=np.load(out/'V9_Index.npz')['delta']
        q=np.array([skin(skin_matrix(b),ref[zone]+delta*u) for b,u in zip(src['bones'][ids],src['index_weight'][ids])])
    e=norm(q-p)*10
    errors[k]=dict(samples=len(p),maximum_mm=float(e.max()),frame=int(ids[np.argmax(e.max(1))]))
    print(k,errors[k])
(work/'result.json').write_text(json.dumps(errors,indent=2))
