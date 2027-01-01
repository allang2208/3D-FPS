"""Publishable recipes, staged exclusively in Work. No snapshot reads by the production workers."""
from support16 import *
from scenes import Scene,parse
def prepare(g):
    mf=baseline(g);st=plan(g);inputs={}
    def edit(p,content):
        n=rel(p);q=st/n
        if p.exists():require(sha(p)==mf[n]['sha256'],n)
        else:require(n not in mf,n)
        q.parent.mkdir(exist_ok=True,parents=True)
        with q.open('xb')as f:f.write(content.encode('utf8')if isinstance(content,str)else content)
    def text(p):return p.read_text(encoding='utf-8-sig')
    def add(p,dst=None):
        n=rel(p);q=st/n;h=sha(q) if q.is_file()else mf[n]['sha256']
        require(not p.is_relative_to(root(g)),p)
        inputs[rel(dst or p)]=dict(source=n,sha=h)
    def scene(p,where,idx):
        r=idx['sources'][p.relative_to(where).as_posix()];add(p)
        require(sha(p)==r['sha256'],p)
        for k0 in r['dependencies']:
            row=idx['shared'][k0];add(where/row['source'],where/k0)
        s=parse(Scene(p))
        for kind,name,path in s['external']:
            require(kind=='image' and path.startswith('//'),path)
            f=(p.parent/path[2:]).resolve(strict=True)
            require(f.is_relative_to(where),f);add(f)
    if g=='C-06':
        idx=F/LIB/'Editions/AKMFireLanceCollection_20261231.json'
        master=next(R.glob('*.blend'));scene(master,F,load(idx))
        source=R25/'bake_and_export_ember_v4.py'
        code=text(source)
        def cut(a,b):
            return code[code.index(a):code.index(b,code.index(a)+1)]
        # Extract just the accepted modelling operations. Reuse the already approved textures;
        # the material baking, turntable render, and mesh-independent rotor are outside the scope.
        geometry=(cut('def to_ue(','def lin_to_srgb(')+cut('scene = bpy.context.scene\ncol = scene.collection','bpy.ops.wm.save_as_mainfile(filepath=str(SRC_BLEND))')
           +cut('meshy = bpy.data.objects["Meshy_EmberRailgun_Chassis"]','# Unhide Meshy')
           +cut('cnc_copies = []','cnc_mats = list(')+cut('def make_role_copy(','cnc_for_ext.hide_render = False')
           +'\nbpy.data.objects.remove(cnc_folded_only, do_unlink=True)\nbpy.data.objects.remove(cnc_atlas, do_unlink=True)\n'
           +cut('M_UE_BODY = bpy.data.materials.new','# Export SM_AKM_FireLance_Rotor_V4.fbx'))
        orig=text(RAIL)
        setup='''"""Rebuild both AKM Fire Lance rails from the approved editable master in a new checkout.
Run Tools/AssetHygiene/SourceConsolidation/Round16/export_current.py C-06 <new_work_folder>.
An already railed FBX or a pre-rail backup is never an input.
"""
from pathlib import Path
import bpy,bmesh,math,json,numpy as np
from mathutils import Matrix,Vector
if 'checkout' not in globals() or 'product' not in globals():
    raise RuntimeError('Use Round16/export_current.py C-06 with an unused Work folder')
OUT_WORK=product
OUT_FBX=product/'Components'
V4_FBX_DIR=product/'V4'
for directory in (OUT_FBX,V4_FBX_DIR):directory.mkdir(parents=True,exist_ok=False)
SRC_BLEND=checkout/''' + repr(rel(master)) + '''
if 'FINISHED' not in bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND),use_scripts=False,load_ui=False):
    raise RuntimeError(SRC_BLEND)
validate_links()
CX=0.08
'''
        code=orig[orig.index('CX_CM       ='):orig.index('# Inspect exact dark')]+orig[orig.index('def find_clean_gunmetal_uv_box'): ]
        code=code[:code.index('    bak = BACKUP_DIR')]+'    src = OUT_FBX / "SM_AKM_RedRidge_Exterior_V4.fbx"\n'+code[code.index('    bpy.ops.wm.read_factory_settings'):]
        code=code[:code.index('    bak = BACKUP_DIR')]+'''    unmounted = OUT_FBX / fbx_name
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(unmounted))
'''+code[code.index('    meshes = [o for o in bpy.data.objects'):]
        require('BACKUP_DIR'not in code and 'shutil'not in code and 'Backup_Pre'not in code,RAIL)
        edit(RAIL,setup+geometry+'\n'+code)
        add(RAIL)
        add(UP)
        for p in (R/'Textures_UE').glob('*.png'):add(p)
        for n in ('Front','Rear'):add(V5/'FBX'/('SM_AKMFireLance_'+n+'Sight_LOD0.fbx'))
        add(V5/'ue_import_receipt.json');add(R/'v4_bake_export_report.json')
        info=dict(master=rel(master),writer=rel(RAIL),upgrade=rel(UP),index=rel(idx),material=rel(R/'Textures_UE'),sights=rel(V5/'FBX'))
        edit(R25/'README.md','## 现用装轨入口 C-06\n\n从 production_rail.json 登记的可编辑母版重算外壳与避镜版本。通过 Round16/export_current.py C-06 在新 Work 目录重建，装轨前的临时网格当次生成。保留 V5 机瞄、各级 LOD 及 12 月 29 日后握把封口。不得用中间导出回盖 R6、R19 路径上的现役包。恢复批次详见 Round16.md。以下保留历史记录。\n\n'+text(R25/'README.md'))
    else:
        idx=ED/'M16Collection_20261229.json';idx4=ED/'M4Collection_20261229.json'
        m4=load(idx4);m16=load(idx);jobs=[]
        for key,v in load(SP/'authored.json')['inputs'].items():
            p=Path(v['path']);scene(p,D,m4 if key.startswith('M4/') else m16);jobs.append(rel(p))
        for p in [SP/'author_sprint_copy.py',D/'M16UniversalAttachments20260920/authoring.json',D/'M16UniversalAttachments20260920/models.json',D/'M16Gameplay20260919/build.json',ASM/'manifest.json',TRACKS/'catalog.json',TRACKS/'rigs.json']:add(p)
        for k0,v in load(TRACKS/'catalog.json').items():
            for row in v['clips']:
                if 'sprint_'in row['key']:
                    p=TRACKS/row['file'];require(sha(p)==row['sha256'],p);add(p)
        info=dict(scenes=jobs,writer=rel(SP/'author_sprint_copy.py'),catalog=rel(TRACKS/'catalog.json'),index=rel(idx),donors=rel(idx4),manifest=rel(ASM/'manifest.json'))
        # BeforePackages is a historical installation cache, never a reconstruction input.
        # New saves must capture the then-current formal packages in a fresh backup, not reuse an old path.
        f=SP/'import_sprint_only.py'
        s=text(f)
        require(s.count("target = O/'BeforePackages'")==1,f)
        s=s.replace("def backup(asset_path):","""from datetime import datetime
import uuid
archive_root = (P/'Content').resolve().parent/'RetiredSources/待转存NAS/武器/自动步枪/C-07_M16A2冲刺'
run_dir=archive_root/('PreImport_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex)
run_dir.mkdir(parents=True,exist_ok=False)
def backup(asset_path):""")
        s=s.replace("target = O/'BeforePackages'","target = run_dir/'BeforePackages'")
        s=s.replace('    if file.exists() and not target.exists(): shutil.copy2(file, target)\n    return str(target) if target.exists() else None',"""    if not file.is_file(): return None
    before=digest(file)
    with file.open('rb') as original,target.open('xb') as dest:
        shutil.copyfileobj(original,dest)
    if before!=digest(target) or before!=digest(file):
        raise RuntimeError('Sprint backup changed during readback: '+str(file))
    with (run_dir/'manifest.jsonl').open('a',encoding='utf8') as log:
        log.write(json.dumps(dict(path=str(file),asset=asset_path,backup=str(target),sha256=before,bytes=file.stat().st_size))+'\\n')
    return str(target)""")
        require('shutil.copy2'not in s and 'O/\'BeforePackages\''not in s,f)
        s=s.replace("O = Path(__file__).resolve().parent","O = Path(__file__).resolve().parent\nimport sys\nsys.path.insert(0,str(P/'Tools/Build'))\nfrom ue_python_queue import require_ue_ticket\nrequire_ue_ticket(__file__)")
        edit(f,s)
        edit(SP/'README.md','## 现用入口 C-07\n\n通过 Round16/export_current.py C-07 先重建 6 套 M4 到 M16 的分支。10 月 2 日的 BeforePackages 仅用于历史恢复，后续安装按次存入 F 盘新目录。禁止把历史动画直接覆盖到 10 月后续修订或三套 MW19 现役分支。保留 12 月 23 日 PRX-7H 专用轨道。版本选择及恢复见 Round16.md。\n\n'+text(SP/'README.md'))
    edit(profile(g),jsontext(dict(batch=BATCH,id=g,files=inputs,**info)))
    print(g,len(inputs),len(table(st)))
if __name__=='__main__':prepare(sys.argv[1])
