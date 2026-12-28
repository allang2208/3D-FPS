"""Require unchanged full-resolution render data when removing the display-only stock's physics cooking."""
from manifest import *
import os
F=V.resolve().parent
rel=(S/'stock.txt').read_text('utf8').strip().split(' ')[1][6:]+'.uasset'
def read(p):
    lines=p.read_text('utf-8-sig').splitlines()
    flags=list(map(int,lines[0].split()[1:]))
    assert len(flags)==7
    d=dict(zip(['nanite','enabled','data','skip','shapes','navigation','trace'],flags))
    d['mats']=[s for s in lines if s.startswith('material ')]
    d['lods']=[]
    for s in lines:
        if not s.startswith('lod '):continue
        _,i,t,v,k,u,h,collision,screen=s.split()
        d['lods'].append(dict(index=int(i),triangles=int(t),vertices=int(v),sections=int(k),channels=int(u),hash=h,collision=int(collision),screen=float(screen)))
    return d
def compare(key):
    prep=V/('stock'+key);r=V/('stockread'+key)
    for d in [prep,r]:assert (d/'exit.txt').read_text('utf-8-sig').strip()=='0'
    a=read(prep/'initial.txt');b=read(prep/'built.txt');c=read(r/'initial.txt')
    # Cached builds can leave transient screen sizes zero until the next load.
    # Require all four exact authored thresholds on the independent cold read.
    assert [round(v['screen'],5) for v in c['lods']]==[1.,.16,.065,.025],c
    transient=[v['screen']for v in b['lods']]
    assert len(b['lods'])==len(c['lods'])
    for i,v in enumerate(b['lods']):
        assert v['screen']==0 or v['screen']==c['lods'][i]['screen']
        v['screen']=c['lods'][i]['screen']
    assert c==b,(b,c)
    ref=(prep/'references.txt').read_text('utf-8-sig').splitlines()
    print('stock refs',ref,'before',a,'after',b)
    assert len(b['lods'])>=len(a['lods'])>0 and a['mats']==b['mats']
    assert all(a[q]==b[q]for q in ['nanite','enabled','data'])
    for u,v in zip(a['lods'],b['lods']):
        assert all(u[q]==v[q]for q in ['triangles','vertices','sections','channels','hash'])
    assert b['skip']==1 and b['navigation']==b['shapes']==0
    assert all(v['collision']==0 and v['triangles']>0 for v in b['lods'])
    assert all(x['triangles']>=y['triangles'] and x['screen']>y['screen'] for x,y in zip(b['lods'],b['lods'][1:]))
    assert b['data'] or len(b['lods'])>=3
    assert not ref,ref
    h=sha(prep/'stock.uasset')
    assert sha(V/'StockHost/Content'/rel)==h
    return dict(relative=rel,source=sha(F/'Before'/rel),after=h,prior=a,updated=c,transientScreens=transient,referencers=ref,batch=prep.name)
def install(key):
    r=compare(key)
    assert os.environ.get('FPSGAME_QUEUE_BATCH') and os.environ.get('R12_STOCK')=='1'
    p=(P/'Content'/rel).resolve();assert p==(P/'Content').resolve()/rel
    assert p.stem=='SM_HK416_factory_stock' and p.stat().st_nlink==1
    assert not any(p.with_suffix(e).exists() for e in ('.ubulk','.uexp','.uptnl'))
    dst=F/('stock-'+str(os.getpid())+'.install')
    assert not dst.exists() and not (F/'stock-installed.json').exists() and r['source']!=r['after']
    shutil.copy2(V/r['batch']/'stock.uasset',dst)
    assert sha(dst)==r['after']and sha(p)==r['source'] and p.drive==dst.drive
    os.replace(dst,p);assert sha(p)==r['after']
    save(F/'stock-installed.json',r);save(S/'stock-installed.json',r)
if __name__=='__main__':
    if sys.argv[1]=='install':install(sys.argv[2])
    else:compare(sys.argv[2])
