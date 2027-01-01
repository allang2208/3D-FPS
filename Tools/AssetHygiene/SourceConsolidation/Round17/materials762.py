"""Pin the 28 material bindings previously collected by scanning four discarded editing histories."""
from current762 import *
import ast
IMP=PART/'Accessories05/import_geometry.py'
MAP=IMP.with_name('reference_materials.json')
def prepare():
    g='A762';m=baseline(g);mapping={}
    for j in range(1,5):
        q=PART/('Refinement%02d'%j)/'authoring.json'
        require(sha(q)==m[rel(q)]['sha256'],q)
        for name in load(q)['materials']:
            a='/Game/Weapons/A762/'+q.parent.name+'/Materials/'+name
            require(sha(package(a))==m[rel(package(a))]['sha256'],a);mapping[name]=a
    require(len(mapping)==28 and not MAP.exists()and sha(IMP)==m[rel(IMP)]['sha256'],IMP)
    source=code(IMP)
    first=source.index("for rev in ['Refinement01'")
    last=source.index("steel=existing[",first)
    source=source[:first]+'''def reference_materials(base):
 paths=json.loads((base/'reference_materials.json').read_text(encoding='utf-8'))
 if len(paths)!=28 or any(name!=value.rsplit('/',1)[-1] for name,value in paths.items()):
  raise RuntimeError('A762 material contract changed')
 return paths
for name,asset in reference_materials(O).items():
 material=u.load_asset(asset)
 if not material:raise RuntimeError(asset)
 existing[name]=material
'''+source[last:]
    source=source.replace('from pathlib import Path','''from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)''')
    p=plan(g)/rel(IMP);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8',newline='\n')as f:f.write(source)
    dump(plan(g)/rel(MAP),mapping)
def rebuild(b,checks,live,inspect_packages=False):
    g='A762';require(b.resolve()==b and b.is_relative_to(ROOT/'Work')and not b.exists(),b)
    for p in (IMP,MAP):
        n=rel(p);src=p if live else plan(g)/n
        savecopy(src,b/p.name,checks[n])
    tree=ast.parse(code(b/IMP.name))
    node,=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='reference_materials']
    ctx=dict(json=json)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(b/IMP.name),'exec'),ctx)
    mapped=ctx['reference_materials'](b)
    require(set(('M_A762_FactoryStock_Metal04','M_A762_Magazine_Rebuilt','M_A762_MagazineInside_Rebuilt'))<=set(mapped),'materials')
    require(all(a.startswith('/Game/Weapons/A762/')and (not inspect_packages or plain(package(a)))for a in mapped.values()),'asset')
    tags={k:dict(path=a,sha=sha(package(a)))for k,a in mapped.items()}if inspect_packages else mapped
    dump(b/'resolved.json',tags)
    return tags
def verify(label):
    g='A762';b=WORK/g/label;r=record(g);live=label=='MaterialsLive'
    checks=load(edition(g))['mounts']if live else {rel(p):sha(plan(g)/rel(p))for p in (IMP,MAP)}
    tags=rebuild(b,checks,live,True)
    if live:require(load(r/'MaterialsTrial.json')==tags,label)
    dump(r/(label+'.json'),tags);dump(r/(label+'-files.json'),sign(b));print(now(),label,len(tags))
if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    else:verify(sys.argv[1])
