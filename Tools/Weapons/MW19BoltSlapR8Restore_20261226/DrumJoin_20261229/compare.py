from measure import *
def summary(src,dst):
 a,b=read(src/'slap.csv'),read(dst/'slap.csv')
 paired={}
 for k,A in a.items():
    B=b[k]
    if np.max(np.abs(A['f']-B['f']))>.01:raise ValueError('different clocks '+k)
    x=A['f']
    r={}
    for stage,lo,hi in (('out',107,137.1),('hit',137.1,146.65),('back',146.7,181),('ready',182,214)):
        u=(x>=lo)&(x<hi)
        def gap(key):
            p=A[key][u];q=B[key][u]
            if isinstance(p,R): return float(np.degrees((p.inv()*q).magnitude()).max())
            return float(np.max(np.linalg.norm(p-q,axis=1)))
        r[stage]={}
        for key in ['elbowrel','upperrel','wristrel','palmrel','wristRQ','elbowRQ','camQ','gunQ']:
            r[stage][key+'_offset']=round(gap(key),5)
        for side,data in [('old',A),('new',B)]:
            for key in ['elbowrel','upperrel','wristrel','palmrel','wristRQ','elbowRQ','upperRQ','gunQ']:
                arr=data[key][u]
                ds=delta(arr[::2])
                # Also count interleaved samples half a frame later.
                d2=delta(arr[1::2])
                worst=max(ds.max(),d2.max())
                r[stage][side+'_'+key]=round(float(worst),4)
    paired[k]=r
 for st in ('out','hit','back','ready'):
    largest=lambda attr:max((v[st][attr],k)for k,v in paired.items())
    print(st, 'upper/elbow/wrist/palm, wrist deg, elbow deg')
    for ver in ['old','new']:
        print(ver,*(largest(ver+'_'+k)[0] for k in ['upperrel','elbowrel','wristrel','palmrel','wristRQ','elbowRQ']))
    print('worst',largest('new_elbowrel'),largest('new_wristrel'), 'palm diff',largest('palmrel_offset')[0])
 print('QBZ angled',[(x,paired['qbz_angled_foregrip_drum']['back'][x]) for x in ('old_elbowrel','new_elbowrel','old_wristrel','new_wristrel')])
 (dst/'comparison.json').write_text(json.dumps(paired,indent=1),'utf8')
if __name__=='__main__':summary(Path(sys.argv[1]),Path(sys.argv[2]))
