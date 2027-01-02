"""Stage exact candidate rewires. Never install, overwrite source files, move or delete anything."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
from heads import G
def edit(s,a,b):
    req(s.count(a)==1,a)
    return s.replace(a,b)
def generate(d):
    files={}
    def stage(name,s):
        original=src(name)
        target=d/name;target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('x',encoding='utf8',newline='\n')as f:f.write(s)
        files[name]=dict(previous=sha(original),candidate=sha(target))
    # The published clamping matrices are used directly. Do not retain a fallback to V2.
    n=V+'author_grip.py'
    stage(n,edit(text(src(n)),"previous = read(P.parent/'GripPhotoV2/grip.json')","previous = read(ROOT/"+repr(TOOL+'clamp.json')+")"))
    n=V+'save_editable.py'
    stage(n,edit(text(src(n)),'bpy.ops.file.pack_all()',"""for image in bpy.data.images:
    if image.source!='FILE' or image.packed_file or not image.filepath:continue
    candidate=ROOT/'SourceAssets/ProductionMasters_20261228/Textures'/Path(image.filepath).name[:2]/Path(image.filepath).name
    if not candidate.is_file():raise ValueError(candidate)
    image.filepath=str(candidate);image.reload()
bpy.ops.file.pack_all()"""))
    m=read(src(LIB))
    q='SpellbookEvildeer20261009/GripPhotoV2/Spellbook_PhotoGripV2.blend'
    req(q not in m['primary'],q)
    old=m['sources'].pop(q)
    for group in m['groups'].values():
        if q in group:group.remove(q)
    req('GripPhotoV2' not in json.dumps(m),q)
    stage(LIB,json.dumps(m,ensure_ascii=False,indent=1)+'\n')
    put(d/'B11.json',dict(redirects=files,former_recipe='SourceAssets/'+old['recipe'],former_scene='SourceAssets/'+q,clamp=TOOL+'clamp.json'))
    files={}
    # Existing R4 fit can be recreated from the corrected surface and dedicated transfer field.
    # Regeneration of obsolete geometry drafts remains an optional archive operation.
    n=F+'extract_surface.py'
    code=text(src(n))
    i=code.index("for folder in ['Before'")
    j=code.index("target=bpy.data.objects",i)
    code=code[:i]+"""(P/'Textures').mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(R4/'SwiftCrescent_Editable.blend'), use_scripts=False)
entry=json.loads((R4/'SwiftCrescent.json').read_text('utf-8'))
"""+code[j:]
    stage(n,code)
    n=F+'apply_source.py'
    stage(n,edit(text(src(n)),"P/'Before/SwiftCrescent_Editable.blend'","R4/'SwiftCrescent_Editable.blend'"))
    n=F+'transfer_textures.py'
    code=text(src(n))
    i=code.index("old=Image.open(P/'Before/Textures'");j=code.index('out={key:',i)
    block=code[i:j]
    code=code[:i]+"if prefix=="+repr(TEX)+":\n    with np.load(P.parents[4]/"+repr(TOOL+'steel.npz')+") as data:old=data['mask'][:,:,None]\nelse:\n"+''.join('    '+x+'\n'for x in block.splitlines())+code[j:]
    stage(n,code)
    n=R+'author.py'
    stage(n,edit(text(src(n)),'original geometry source is preserved in FactoryFinish20261104/Before.','use the retained finished master and its registered edge field.'))
    n=H+'author_geometry.py'
    stage(n,edit(text(src(n)),"COMMON/'Before/author.py'","COMMON.parents[4]/"+repr(TOOL+'neck.py')))
    for k in ('author_ghost_scythe.py','RealisticV2_20261104/author_ghost_scythe_v2.py','RealisticV2_20261104/EngravedV3/author.py','RealisticV2_20261104/RealisticFinalV4/author.py','CompactV5_20261104/author_initial.py','CompactV5_20261104/author.py'):
        n=A+'GhostScythe20261104/'+k
        stage(n,edit(text(src(n)),"HOST/'BladeVariants20261102/CrescentReferenceR4_20261104/FactoryFinish20261104/Before/author.py'","HOST.parents[1]/"+repr(TOOL+'neck.py')))
    put(d/'C03.json',dict(redirects=files,neck=TOOL+'neck.py',edge=TOOL+'steel.npz'))
if __name__=='__main__':
    req(re.fullmatch('[a-zA-Z0-9_-]{1,40}',sys.argv[1]),'job')
    d=WORK/sys.argv[1]
    req(d.resolve()==d and not d.exists(),d)
    generate(d)
