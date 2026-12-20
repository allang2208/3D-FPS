from pathlib import Path
import sys,json,collections
r=json.loads(Path(sys.argv[1]).read_text())
print('types',[(k,len(v)) for k,v in r.items()]);print('absent',r['missing'])
for typ in ['mesh','mat','tex']:print(next(iter(r[typ].values())))
for rm in ['T2','T4','T5','T7','HubConv']:
 print(rm)
 for k,m in r['mesh'].items():
    if m['room']!=rm:continue
    print(k.split('/')[-1], '*' if m['refs'] else '-','N' if m['nanite'] else '.',m['lods'],m['tris'][0],m['simple'],m['convex'],','.join(t.split('/')[-1] if t else 'empty' for t in m['slots']))
