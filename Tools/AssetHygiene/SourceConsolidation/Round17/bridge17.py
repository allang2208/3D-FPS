"""Consolidate the stock revision's remaining helpers in its own recipe. No edits outside private Work."""
from retire17 import *
import ast,runpy,subprocess
from build17 import BLENDER
L=D/'AKM/IronSturgeonR23_SeamPolish'
MAKER=L/'build_redridge_r23.py'
MOD=L/'stock_export.py'
def text_of(p,names):
    data=code(p)
    nodes={f.name:ast.get_source_segment(data,f)for f in ast.parse(data).body if isinstance(f,ast.FunctionDef)and f.name in names}
    require(set(nodes)==set(names),p)
    return '\n\n'.join(nodes.values())
def stage(g):
    require(g=='AKM',g)
    base=plan(g);mf=baseline(g);old=load(record(g)/'legacy.json')
    def save(p,value):
        q=base/rel(p);q.parent.mkdir(exist_ok=True,parents=True)
        if p.exists():require(sha(p)==mf[rel(p)]['sha256'],p)
        else:require(rel(p)not in mf,p)
        with q.open('x',encoding='utf8',newline='\n')as f:f.write(value)
    a=D/'AKM'
    charts=runpy.run_path(str(a/'IronSturgeonR13/receiver_layout.py'))
    palette={key:charts[key]for key in ['W','H','SIGHTS']}
    parts=text_of(a/'IronSturgeonR14/build_exterior.py',('give_flat_samples_tangents','remove_flat_export_slivers','export_game'))
    swatch=text_of(a/'IronSturgeonR14/stock_trim.py',('_swatch',))
    save(MOD,'"""R23 export helpers and the exact sight swatches. No lookup of a historical generator."""\nimport bpy,bmesh\nimport numpy as np\n_LAYOUT = '+repr(palette)+'\n\n'+swatch+'\n\n'+parts+'\n')
    s=code(MAKER)
    s=s[:s.index('export_game = runpy.run_path')]+'''stock_export = runpy.run_path(str(Path(__file__).resolve().with_name("stock_export.py")))
export_game = stock_export["export_game"]
swatch = stock_export["_swatch"]

'''+s[s.index('FINISH = "RR_HexReliefFinish"'):]
    save(MAKER,s)
    idx=load(LANCE_IDX);keep={k0:v for k0,v in idx['sources'].items()if rel(F/k0)not in old}
    require(set(idx['primary'])<=set(keep)and len(keep)==5,len(keep))
    idx['groups']={k0:[n for n in v if n in keep]for k0,v in idx['groups'].items()}
    idx['sources']=keep
    idx['held']={n:v for n,v in idx['held'].items()if rel(F/n)not in old}
    idx['companions']=[n for n in idx['companions']if rel(F/n)not in old]
    idx['description']='AKM Fire Lance, current V4 and the separate R18, R23 and R24 stock and concept inputs. Mounted V5 sight uses Ocular R3.'
    idx['active_edition']=BATCH
    active_images=set();deps=set()
    for n,row in keep.items():
        active_images.update(im for _,im,_,_ in json.loads(zlib.decompress((F/row['recipe']).read_bytes()))['images'])
        deps.update(row['dependencies'])
    idx['images']={n:r for n,r in idx['images'].items()if n in active_images}
    idx['shared']={n:r for n,r in idx['shared'].items()if n in deps}
    save(LANCE_IDX,jsontext(idx))
    # Historical BeforeRender sheets and their detached review composer are archived together.
    # P-03, inherited SD-01 shader and the R6 common fore-end are not retired.
    print('retained',sorted(keep))
def build(g,label,place=None):
    require(g=='AKM' and label in ('StockTrial','StockOfficial'),g)
    trial=label=='StockTrial';stage0=plan(g) if trial else None;b=place or WORK/g/label
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/"Work"),b)
    src=LANCE/'R18_SeamContinuity/AKM_RedRidge_R18_Master.blend'
    known=baseline(g) if trial else load(edition(g))['stock'];inputs={}
    def take(p):
        v=stage0/rel(p) if trial else None
        f=v if trial and v.exists()else p
        h=(sha(v)if v.exists()else known[rel(p)]['sha256'])if trial else known[rel(p)]
        savecopy(f,b/rel(p),h);inputs[rel(p)]=h
    for p in (MAKER,MOD,L/'stock_uv.npz',src,src.with_name('R18_SurfaceReady.json')):take(p)
    for kind,n,path in parse(Scene(src))['external']:
        require(path.startswith('//'),path)
        q=(src.parent/path[2:]).resolve(strict=True)
        if rel(q)not in inputs:take(q)
    dump(b/'inputs.json',inputs);savecopy(HERE/'stock_worker.py',b/'stock_worker.py',sha(HERE/'stock_worker.py'))
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','43','--python',str(b/'stock_worker.py'),'--',str(b),rel(MAKER),rel(LANCE)]
    with (b/'stock.log').open('xb')as f:
        proc=subprocess.run(cmd,cwd=b,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:print((b/'stock.log').read_text(encoding='utf8',errors='replace')[-900:]);raise RuntimeError(proc.returncode)
    print('stock assembly created',now())
if __name__=='__main__':
    if sys.argv[1]=='prepare':stage('AKM')
    else:build('AKM',sys.argv[1])
