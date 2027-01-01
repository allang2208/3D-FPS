"""Background production, restricted to a clean checkout. Never imports UE packages."""
import sys,os,json,hashlib,runpy,shutil
from pathlib import Path
import bpy
base=Path(sys.argv[-1]).resolve(strict=True)
product=base/'Products';product.mkdir()
observed=set();denied=[]
def need(v,m):
    if not v:raise RuntimeError(str(m))
def read(p):return json.loads(p.read_bytes())
def dump(p,x):
    with p.open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True)
def guard(e,args):
    if e in ('socket.connect','subprocess.Popen','os.system'):raise RuntimeError(e)
    if e!='open'or not isinstance(args[0],(str,bytes)):return
    n=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if n.startswith(os.path.normcase(str(base))+'\\'):
        observed.add(os.path.relpath(n,base).replace('\\','/'));return
    if n.startswith(('d:\\','f:\\','y:\\','\\\\')):
        denied.append(n);raise RuntimeError(n)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
sys.dont_write_bytecode=True
sys.addaudithook(guard)
info=read(base/'inputs.json')
for n,v in info['files'].items():
    p=base/n
    need(p.resolve(strict=True)==p and p.is_relative_to(base),n)
    with p.open('rb') as f:need(hashlib.file_digest(f,'sha256').hexdigest()==v['sha'],p)
def validate_links():
    def verify(s):
        p=Path(s).resolve(strict=True)
        need(p.is_relative_to(base)and p.relative_to(base).as_posix()in info['files'],p)
    for lib in bpy.data.libraries:
        need(not lib.is_missing,lib.name)
        verify(bpy.path.abspath(lib.filepath,library=lib.parent))
    for im in bpy.data.images:
        if im.source!='FILE' or im.type in ('RENDER_RESULT','COMPOSITING'):continue
        if not im.packed_file and im.filepath:verify(bpy.path.abspath(im.filepath,library=im.library))
        need(min(im.size)>0,im.name)
    need(not any(v.is_missing for v in bpy.data.objects),'object')
p=base/info['writer']
if info['id']=='C-06':
    runpy.run_path(str(p),run_name='__main__',init_globals=dict(checkout=base,product=product,validate_links=validate_links))
    dest=product/'V5';dest.mkdir()
    for sight in ('Front','Rear'):
        fn='SM_AKMFireLance_'+sight+'Sight_LOD0.fbx'
        shutil.copyfile(base/info['sights']/fn,dest/fn)
    p=base/info['upgrade']
    s=p.read_text(encoding='utf-8-sig')
    # The second half of the original script is an unrelated M16 Dawn sight upgrade.
    code=s[:s.index('PROD_DIR = Path(')]+s[s.index('def upgrade_firelance('):s.index('\n',s.index('fl_opt_lods = upgrade_firelance('))]
    ctx=dict(__file__=str(p),__name__='__main__',FL_SRC=product/'V4',FBX_DIR=dest)
    exec(compile(code,str(p),'exec'),ctx)
    dump(product/'sights.json',dict(exterior=ctx['fl_ext_lods'],optic_clear=ctx['fl_opt_lods']))
else:
    code=p.read_text(encoding='utf-8-sig')
    code=code.replace("dest = O/family","dest = product/family").replace("(O/'authored.json')","(product/'authored.json')")
    need(code.count('bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)')==2,'author script version')
    code=code.replace('bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)','bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False);validate_links()')
    exec(compile(code,str(p),'exec'),dict(__file__=str(p),__name__='__main__',product=product,validate_links=validate_links))
    for q in sorted(product.rglob('*.blend')):
        need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(q),load_ui=False,use_scripts=False),q)
        validate_links()
        for kind in ('Enter','Loop','Exit'):
            need(bpy.data.actions.get('M16_M4SprintLeftCopy_'+q.parent.name+'_'+kind+'_20261002')is not None,q)
need(not denied,denied)
dump(base/'reads.json',dict(seen=sorted(observed),denied=denied))
print('GENERATION_COMPLETE',info['id'],flush=True)
