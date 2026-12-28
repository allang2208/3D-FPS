from parse import *
import shutil
R=Path('F:/FPSGAMEData/ArtProduction/Characters/BareSkinV10_20261226/ActionAudit/LOD6')
def snapshot(group):
    data={}
    for line in (V/(group+'.txt')).read_text().splitlines():
        k,p=line.split(' ');src=asset(p);h=sha(src)
        assert k==key(p)
        assert src.stat().st_mtime_ns<=(V/'survey/module.txt').stat().st_mtime_ns,(k,'input changed after survey')
        dest=R/'Before'/k/(h+'.uasset')
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with src.open('rb')as a,dest.open('xb')as b:shutil.copyfileobj(a,b)
        assert sha(dest)==h==sha(src)
        data[k]=dict(path=p,source=h,backup=str(dest))
    save(V/(group+'-before.json'),data)
    print('backed up',len(data))
if __name__=='__main__':snapshot(sys.argv[1])
