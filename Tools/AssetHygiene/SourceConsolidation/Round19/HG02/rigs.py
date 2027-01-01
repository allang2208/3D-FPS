"""Python -B rigs.py <blender> <Weapons library> <Tools/Weapons> <new destination>. No UE or live writes."""
from pathlib import Path
import sys,json,hashlib,shutil,subprocess
blender,root,recipes,out=[Path(i).resolve() for i in sys.argv[1:]]
out.mkdir(parents=True,exist_ok=False)
here=Path(__file__).resolve().parent
vb=Path('PitViperVenomBite_20261228/Game_R5')
vc=Path('PitViperPenumbra_20261229/Model_R4')
ref=Path('ViperInspectRound_20261229')
manifest={'inputs':{},'branches':{}}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(p,q):
    q.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(p,q)
    if sha(p)!=sha(q):raise ValueError(p)
    manifest['inputs'][str(q.relative_to(out))]=sha(p)
inputs=[vb/'art.json',vb/'Rigs/parts.json',vb/'SlideRepair_R2/repair.npz',vb.parent/'Model_R5/Model/PitViper2011_VenomBite_R5.blend',
        vc/'GameMesh/DEB01_LOD0.npz',Path('PitViperV2_20261218/layout.json'),vb/'Hosts/rigs.json']
roles=json.loads((root/vb/'Hosts/rigs.json').read_text())
assert set(roles)==set('single dual_l dual_r mixed_l pairsprint_r akimbo_l akimbo_r'.split())
for p in inputs+[vb/'Hosts'/(x+'.fbx') for x in roles]:copy(root/p,out/p)
for folder,names in [(vb.parent,['game_rigs','game_atlas','retopo_r1']),(vc.parent,['rigs','model','surface']),(ref,['build'])]:
    for name in names:
        script=folder/(name+'.py')
        copy(recipes/script,out/'recipes'/script)
def run(script,*args):
    subprocess.run([str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','-P',str(script),'--',*map(str,args)],cwd=out,check=True)
donor=vb/'SlideRepair_R2/Rigs'
for x in ('VB05_Repaired_Single.blend','parts.json'):copy(root/donor/x,out/'glyph_source'/x)
run(here/'engraving.py',out/'glyph_source',out/vb/'glyphs.json')
recipe_path=out/'recipes'/vb.parent/'game_rigs.py'
s=recipe_path.read_text(encoding='utf8')
key='    if rebuild and retopo_r1.prepare(o,key):continue'
if s.count(key)!=1:raise ValueError('unexpected retopology recipe')
s=s.replace(key,"""    if key.startswith('Etching /'):continue
"""+key)
key='    ev=o.evaluated_get(deps)'
if s.count(key)!=1:raise ValueError('unexpected evaluation recipe')
s=s.replace(key,"""    if key.startswith('Etching /'):
        glyph=json.loads((base/'glyphs.json').read_text())[o.name]
        assert glyph['bone']==bone and glyph['slot']==slots[slot]
        first=len(V)
        V.extend(glyph['v'])
        weights[bone].extend(range(first,len(V)))
        F.extend(tuple(first+i for i in t) for t in glyph['t'])
        M.extend([slot]*len(glyph['t']))
        N.extend(glyph['n'])
        UV.extend(glyph['uv'])
        recipe[o.name]=[bone,slots[slot],len(glyph['t'])]
        continue
"""+key)
(out/'recipes'/vb.parent/'frozen.py').write_text(s,encoding='utf8')
for family,recipe,extra,branch in [(vb,'frozen.py',['--rear-visibility'],vb/'SlideRepair_R2/Rigs'),(vc,'rigs.py',[],vc/'Rigs')]:
    run(out/'recipes'/family.parent/recipe,out/family,*extra)
    data=json.loads((out/branch/'hosts.json').read_text())
    baseline=json.loads((root/branch/'hosts.json').read_text())
    manifest['branches'][family.name]={k:data[k]==baseline[k] for k in roles}
    (out/'rigs.json').write_text(json.dumps(manifest,indent=2))
    run(here/'fbx_compare.py',root/branch,out/branch,out/(family.name+'.json'),'--non-single',*(['--report-only-vectors'] if family==vb else []))
# Preserve the approved R2 carrier for final export. The sculpt-derived lettering pass is diagnostic.
run(here/'rebuild.py',root,out/'recipes'/ref,out/'Inspect')
run(here/'fbx_compare.py',root/ref,out/'Inspect'/ref,out/'final.json')
if not all(all(x.values()) for x in manifest['branches'].values()):raise ValueError('role metadata differs')
