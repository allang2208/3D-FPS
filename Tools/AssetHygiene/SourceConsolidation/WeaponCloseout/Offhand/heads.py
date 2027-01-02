"""Keep the shared neck solver in production, separate from the retired R4 color variants."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
G=A+'GhostScythe20261104/CompactV5_20261104/'
AUX='SourceAssets/KukriComponentVariants20261026/asset_tools.py'
SOURCE=A+'ModulesV1/TacticalHatchet_Modules_Editable.blend'
CHOICES={'SwiftCrescent':(R+'SwiftCrescent_Editable.blend','SM_TacticalHatchet_Head_SwiftCrescent_R4'),
'HeavyCleaver':(H+'Geometry/HeavyCleaver_Editable.blend','SM_TacticalHatchet_Head_HeavyCleaver_R5'),
'FoldedArc':(H+'Geometry/FoldedArc_Editable.blend','SM_TacticalHatchet_Head_FoldedArc_R5'),
'Ghost':(G+'GhostScythe_V5_Sculpt_Editable.blend','GhostScythe_ForgedHead')}
def reference(d):
    all={}
    for key,(n,obj) in CHOICES.items():
        q=d/key
        copy(q,[n,TOOL+'shape_state.py'])
        launch(q,TOOL+'shape_state.py',True,[n,key,obj])
        all[key]=dict(source=n,sha=sha(src(n)),data=read(q/(key+'.json')))
    put(d/'reference.json',all)
    print(all)
def build(d):
    pins=copy(d,[SOURCE,AUX,TOOL+'neck.py',TOOL+'crescent_form.py',TOOL+'shape_state.py',C+'RebuildV2/author.py',
        C+'CrescentReferenceDraft02/design.json',H+'author_geometry.py',G+'author.py'])
    out={}
    (d/R).mkdir(exist_ok=True,parents=True)
    shutil.copyfile(d/TOOL/'neck.py',d/R/'neck.py')
    for key,(n,obj) in CHOICES.items():
        p=d/n
        # Only the original separate Ghost sculpt is repeatable through the full
        # historic bevel toolchain. The authoritative crescent and two R5 atlas
        # inputs are now retained as geometry masters and bound by finish.py.
        if key!='Ghost':continue
        if key=='SwiftCrescent':s=text(d/TOOL/'crescent_form.py');file=d/R/'carry.py'
        elif key=='Ghost':
            s=text(d/G/'author.py').split('body=join(parts,body)')[0]
            s=s.replace("helper=HOST/'BladeVariants20261102/CrescentReferenceR4_20261104/FactoryFinish20261104/Before/author.py'","helper=HOST.parents[1]/"+repr(TOOL+'neck.py'))
            file=d/G/'ghost_form.py'
        else:
            s=text(d/H/'author_geometry.py').split("scene=bpy.context.scene;scene.render.engine")[0]
            s=s.replace("joint_helper=COMMON/'Before/author.py'","joint_helper=COMMON.parent/'neck.py'")
            file=d/H/(key+'_form.py')
        req('Before/author.py' not in s and 'neck.py' in s and '.bake('not in s and 'render.render('not in s,key)
        s+='\nimport runpy\nprofile=runpy.run_path(str(Path.cwd()/'+repr(TOOL+'shape_state.py')+'))["profile"]\n'
        s+='with (Path.cwd()/'+repr(key+'.json')+').open("x",encoding="utf8")as f:json.dump(profile(body.data),f,indent=1)\n'
        file.write_text(s,encoding='utf8')
        launch(d,file.relative_to(d).as_posix(),True,['--',key])
        x=read(d/(key+'.json'));ref=read(HERE/'heads-baseline.json')[key]
        req(sha(src(n))==ref['sha'],n)
        diff=[z for z in x if x[z]!=ref['data'][z]]
        out[key]=dict(rebuilt=x,expected=ref['data'],different=diff)
        print(key,x['tris'],diff,flush=True)
    put(d/'results.json',out)
    req(not any(v['different']for v in out.values()),'shape differs')
    only(out,d,pins)
if __name__=='__main__':
    req(re.fullmatch('[a-zA-Z0-9_-]{1,40}',sys.argv[1]),'job')
    d=WORK/sys.argv[1]
    req(d.resolve()==d and not d.exists(),d)
    if '--reference'in sys.argv:reference(d)
    else:build(d)
