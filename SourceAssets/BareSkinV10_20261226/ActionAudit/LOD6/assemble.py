"""Choose only complete products of this batch for the readback and transition hosts."""
from check_packages import *
from collections import Counter
def prepare():
    expected=catalog()
    ready={}
    for k,r in expected.items():
        path=V/r['batch']/'assets'/(k+'.uasset')
        if not path.is_file():continue
        assert path.stat().st_size>100000
        ready[k]=dict(r,output=sha(path))
    print('stages',Counter(r['batch']for r in ready.values()))
    rest=set(expected)-set(ready)
    if rest:print('pending',len(rest),list(sorted(rest))[:6])
    else:save(V/'staged.json',ready)
    return ready
def list_files():
    shots=load(V/'camera.json')
    gearB=[x.split()[0]for x in (V/'viewsGearB.txt').read_text().splitlines()]
    low=[x.split()[0]for x in (V/'levels.txt').read_text().splitlines()]
    assert len(gearB)==105 and len(low)==194 and len(set(gearB+low))==299
    (V/'viewsRepairFull.txt').write_text(''.join(' '.join(shots[k])+'\n'for k in low+gearB))
    (V/'back.txt').write_text((V/'levels.txt').read_text()+(V/'bakeGlove.txt').read_text())
    (V/'mapsonly.txt').write_text(''.join(k+' '+s[1]+'\n'for k,s in shots.items()if k not in low and k not in gearB))
    (V/'resolve.txt').write_text(''.join(k+' '+s[1]+'\n'for k,s in shots.items()if k in low or k==glove))
    return low,gearB
def resolve(groups):
    rows=[]
    for run in groups:
        for line in (V/run/'materials.csv').read_text('utf-8-sig').splitlines():
            k,level,num,override,skin,maps,conflict,invalid,fixed,auto,pairs=line.split(',')
            rows.append(dict(k=k,l=int(level),count=int(num),mapping=int(override),skin=int(skin),changes=int(maps),conflicts=int(conflict),invalid=int(invalid),fix=int(fixed),auto=int(auto),pairs=pairs))
    return rows
if __name__=='__main__':
    list_files()
    if len(sys.argv)==1:prepare()
    else:
        x=resolve(sys.argv[1:])
        print(len(x),Counter((t['conflicts']>0,t['fix'])for t in x))
        for r in [t for t in x if t['conflicts']or t['changes']or t['invalid']][:15]:
            print(r['k'],r['l'],r['changes'],r['conflicts'],r['fix'],r['pairs'][:100])
