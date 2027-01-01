"""Stage only owned readers and the small cross-pistol source dependencies, never game packages."""
from supplement19 import *
import ast
def put(g,p,s):
    require(p in targets(g),p)
    original=base(g)[rel(p)]
    require(sha(p)==original['sha256'],p)
    if p.suffix=='.py':ast.parse(s)
    q=plan(g)/rel(p);q.parent.mkdir(parents=True,exist_ok=True)
    with q.open('x',encoding='utf8',newline='\n')as f:f.write(s)
def prepare(g):
    r=record(g);data=base(g);require(not plan(g).exists()or all(n.startswith(rel(fresh(g))) for n in table(plan(g))),g)
    if g=='HG01':
        text=code(STEP1)
        text='\n'.join(line for line in text.splitlines()if not line.startswith('export_static_fbx(m_poly_'))+'\n'
        put(g,STEP1,text.replace('export_static_fbx(m_ext,','# Polymer exports are produced by the current TightRounds master, not this intermediate assembly.\nexport_static_fbx(m_ext,'))
        text=code(STEP2)
        text=text[text.index('import json\n'):text.index('# 2. TRANSPLANT UPGRADED SPLIT-BOLT')]
        text=text[:text.index('SB2_OUT_FBX =')]+text[text.index('SB2_BAKED_BLEND ='):]
        put(g,STEP2,'"""Build the curved window construction master for grip and retopology tools. Final FBXs use the dedicated authors."""\n'+text.rstrip('# =\n')+'\n')
        text=code(STEP3);text=text[text.index('import json\n'):text.index('# 4. Re-import ALL 6')]
        text=text.replace('import unreal as u','''import unreal as u
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)''')
        text=text[:text.index('SB2_FBX_SRC =')]+text[text.index('ICON_SRC ='):]
        text=text[:text.index('import_mag_sm("SM_M1911_Polymer_Standard"')]+text[text.index('# 3. Import'):]
        # Retain the steel input and separate the optional material and icon authoring.
        start=text.index('# 1. Import textures')
        end=text.index('def import_mag_sm(')
        materials=text[start:end]
        text=text[:start]+'''# Default invocation does not replace the upgraded receivers, polymer magazine or materials.
if "-M1911RebuildMaterials" in u.SystemLibrary.get_command_line():
'''+''.join('    '+line+'\n'for line in materials.splitlines())+'''else:
    M_ext_steel=u.load_asset(PKG_PMAT + "/M_M1911_ExtMag_Steel")
    if not M_ext_steel:raise RuntimeError("Missing approved steel-magazine material")
'''+text[end:]
        start=text.index('# 3. Import')
        text=text[:start]+'if "-M1911RebuildIcons" in u.SystemLibrary.get_command_line():\n'+''.join('    '+line+'\n'for line in text[start:].splitlines())
        text+='''out=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Work'/'M1911SteelMagazine'
out.mkdir(parents=True,exist_ok=True)
(out/'import.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
'''
        put(g,STEP3,'"""Reimport just the retained steel magazine. Optional material and icon passes require their named flags."""\n'+text)
        text=code(STEP10)
        text=text.replace('MASTER_BLEND = PROD_OUT / "M1911_SB2_Retopo_Master.blend"', 'MASTER_BLEND = PROD_OUT.parent / "MagRoundsUpgrade_20261228/M1911_SB2_Retopo_TightRounds_Master.blend"')
        put(g,STEP10,text.replace('41-part M1911_SB2_Retopo_Master.blend','M1911_SB2_Retopo_TightRounds_Master.blend'))
    if g=='HG03':
        put(g,PULSE,code(PULSE).replace("LIB/'G18X13_20261218/Inputs/Work/PistolFamily_20261217/M1911'","LIB/'PistolEditions/G18/G18Bases/donor'"))
    if g=='HG04':
        put(g,DE,code(DE).replace('GunplayCalibration_20261218/Inputs/Work/PistolFamily_20261217/PitViper2011/rig.npz','PistolEditions/DesertEagle/ContactBasis/PitViper/rig.npz'))
    if g=='HG06':
        for p in R2S:
            s=code(p);prior="P.r1_work / 'R2' / 'target.npz'"
            require(s.count(prior)==1,p)
            put(g,p,s.replace(prior,"P.r2_assets / 'Calibration' / 'target.npz'"))
    if g=='HG05':
        put(g,DWTOOL/'build.ps1',r'''# Build R2 from the retained, approved take and calibration. Never overwrite the source tree.
param(
 [Parameter(Mandatory)][string]$PythonExe,
 [Parameter(Mandatory)][string]$BlenderExe,
 [string]$Workshop,
 [string]$ProductionRoot='F:/FPSGAMEData/ArtProduction',
 [ValidatePattern('^[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\z')][string]$Batch=('DW715_'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$data=Join-Path $ProductionRoot 'SourceAssets/Weapons/DW715_Basilisk_20261219'
$tool=Join-Path $root 'Tools/AssetHygiene/SourceConsolidation/Round19/HG05'
$work=Join-Path $root "Work/$Batch"
if(Test-Path -LiteralPath $work){throw 'Choose an unused batch name'}
[void](New-Item -ItemType Directory -Path $work -ErrorAction Stop)
$job=Join-Path $work 'Solve'
$recipe=Join-Path $PSScriptRoot 'R2'
& $PythonExe -I -B (Join-Path $tool 'rebuild.py') $job --takes (Join-Path $data 'R1') --approved (Join-Path $data 'R2') --recipe $recipe
if($LASTEXITCODE){throw 'DW715 motion rebuild failed'}
& $BlenderExe -b --factory-startup --disable-autoexec -t 3 --python-exit-code 1 -P (Join-Path $tool 'export.py') -- $job $recipe (Join-Path $data 'R2') (Join-Path $root 'SourceAssets') (Join-Path $work 'Export')
if($LASTEXITCODE){throw 'DW715 FBX rebuild failed'}
''')
    new={}
    for n,p in rig_origins(g).items():
        item=rel(fresh(g)/n);h=data[rel(p)]['sha256'];savecopy(p,plan(g)/item,h);new[item]=h
    if g=='HG03':
        manifest=load(WORK/g/'current/manifest.json')
        for n,row in manifest['inputs'].items():
            p=Path(row['from'])
            require(sha(p)==data[rel(p)]['sha256']==row['sha256'],p)
            row['from']=rel(fresh(g)/'G18Bases'/n) if p.is_relative_to(G18DONOR)else rel(p)
        p=plan(g)/rel(fresh(g)/'G18Bases/inputs.json');dump(p,manifest)
        new[rel(fresh(g)/'G18Bases/inputs.json')]=sha(p)
    dump(work(g)/'migration.json',new)
    inspect(g,False);print(g,'changed tools',len(targets(g)),'bridge inputs',len(new))
def inspect(g,live):
    def deployed(p):return p if live else plan(g)/rel(p)
    for p in targets(g):
        if p.suffix=='.py':ast.parse(code(deployed(p)))
    if g=='HG05':require('--approved'in code(deployed(DWTOOL/'build.ps1'))and (DWBASE/'R2/DW715_Basilisk_R2.blend').is_file(),g)
    if g=='HG06':
        for p in R2S:require("P.r2_assets / 'Calibration' / 'target.npz'"in code(deployed(p))and "P.r1_work / 'R2'"not in code(deployed(p)),p)
        require((DWBASE/'R2/Calibration/target.npz').is_file(),g)
    if g=='HG01':
        t=code(deployed(STEP3));require('FBX_SplitBolt_Upgraded'not in t and 'reimport_sk_rig'not in t and 'require_ue_ticket(__file__)'in t,g)
        calls=[n for n in ast.walk(ast.parse(t))if isinstance(n,ast.Call)and getattr(n.func,'id','')=='import_mag_sm']
        require(len(calls)==1 and ast.literal_eval(calls[0].args[0])=='SM_M1911_Ext' and (MAG/'FBX_Mags/SM_M1911_Ext.fbx').is_file(),g)
        require('export_static_fbx(m_poly_'not in code(deployed(STEP1))and 'FBX_SplitBolt_Upgraded'not in code(deployed(STEP2)),g)
        require('TightRounds_Master.blend'in code(deployed(STEP10))and (SPLITART/'MagRoundsUpgrade_20261228/M1911_SB2_Retopo_TightRounds_Master.blend').is_file(),g)
        for row in load(WORK/g/'superseded.json'):require(sha(Path(row['new']))==row['current'],row['new'])
    if g in ('HG03','HG04'):
        import numpy as np
        q=PULSE if g=='HG03'else DE;name='DATA'if g=='HG03'else 'RIG'
        node,=[n for n in ast.parse(code(deployed(q))).body if isinstance(n,ast.Assign)and getattr(n.targets[0],'id','')==name]
        x=eval(compile(ast.Expression(node.value),str(q),'eval'),{'LIB':W,'ART':W,'__builtins__':{}})
        for src in ([x/'rig.npz',x/'Mesh.npz']if g=='HG03'else [x]):
            p=deployed(src);require(src.is_relative_to(fresh(g))and plain(p),p)
            with np.load(p,allow_pickle=False)as data:require('names'in data.files if p.name=='rig.npz'else 'faces'in data.files,p)
def g18author(b,live):
    g='HG03';require(b.is_relative_to(ROOT/'Work')and not b.exists()and b.resolve()==b,b)
    def current(n):
        p=plan(g)/n
        return p if not live and p.exists()else actual(n)
    a=b/'Author';m=load(current(rel(fresh(g)/'G18Bases/inputs.json')))
    for n,v in m['inputs'].items():
        p=current(v['from']);require(plain(p)and 'Work'not in Path(v['from']).parts and not any(k0 in v['from']for k0 in ('RetiredSources','trash')),p)
        savecopy(p,a/n,v['sha256'])
    dump(a/'manifest.json',m)
    cmd=[sys.executable,'-B','-X','utf8',str(HERE/g/'rebuild.py'),str(a),'--out',str(b/'Products')]
    with (b/'generate.log').open('xb')as log:
        proc=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(not proc.returncode,b/'generate.log')
    return load(b/'Products/evidence.json')
if __name__=='__main__':
    for g in sys.argv[1:]:prepare(g)
