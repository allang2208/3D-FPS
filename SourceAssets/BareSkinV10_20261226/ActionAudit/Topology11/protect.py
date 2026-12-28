"""Keep RoseLine's two entire moving front sections in the final recipe."""
from patches import *
def make():
    src=V/'plan4';dst=V/'plan5'
    dst.mkdir(exist_ok=True)
    results=load(src/'selection.json')
    for k in ('rose','eclipse'):
        p=src/(k+'.plan')
        recipe=load(src/(k+'.json'))
        if k=='rose':
            f=np.fromfile(V/'src1/rose.raw',dtype=dt)
            e=np.fromfile(p,dtype='<i4').reshape(-1,4)
            i=np.searchsorted(f['id'],e[:,0])
            slots=f['slot'][i]
            assert np.all(f['id'][i]==e[:,0])
            keep=~np.isin(slots,[1,2])
            e[keep].tofile(dst/p.name)
            recipe.update(plan=sha(dst/p.name),lockedSections=[1,2])
            save(dst/'rose.json',recipe)
            log=(src/'rose.log').read_text().splitlines()
            lost=int(sum(e[keep,1]<0))
            log[-2]=f'removed {lost}, rewired {int(keep.sum())-lost} after {len(f)-lost} conservative bounds '+log[-2].split(' samples ',1)[1]
            log[-1]='Full sight and front slot protection.'
            (dst/'rose.log').write_text('\n'.join(log)+'\n','utf8')
        else:
            for ext in ['.json','.plan','.log']:preserve(src/(k+ext),dst/(k+ext))
        results[k]=resolve(k,'plan5')
    save(dst/'selection.json',results)
if __name__=='__main__':make()
