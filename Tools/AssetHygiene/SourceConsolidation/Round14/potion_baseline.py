"""Regenerate the pre-migration potion recipe in the control checkout and measure its existing delta."""
from pathlib import Path
import sys,json,runpy
if '--'not in sys.argv:
    from export_current import *
    base=HOME/'Control'
    saved=prior()
    p=POTION/'author_left_hand.py'
    q=base/rel(p)
    q.parent.mkdir(exist_ok=True,parents=True)
    require(sha(p)==saved[p]['sha256'],p)
    with q.open('x',encoding='utf8')as f:f.write(p.read_text(encoding='utf8').replace("Path('D:/FPS3D/FPSGAME')","Path(__file__).resolve().parents[2]"))
    for p in (POTION/'hp_potion_DrinkParts.blend',POTION/'mp_potion_DrinkParts.blend',D/'ModularOutfit20260925/BarePalmV7/Editable/AKM_BareArmsV7.blend',UE/'ColdSteelData/potion_use_motion.json'):
        savecopy(p,base/(rel(p)if p.is_relative_to(ROOT)else 'Content/ColdSteelData/potion_use_motion.json'),saved[p]['sha256'])
    subprocess.run([str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(HERE/'potion_baseline.py'),'--',str(base)],cwd=base,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
else:
    import bpy
    base=Path(sys.argv[-1]);sys.path.insert(0,str(base))
    import build_index_animations as writer
    p=base/'SourceAssets/PotionUse20260926'
    runpy.run_path(str(p/'author_left_hand.py'),run_name='__main__')
    def capture(path):
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
        scene=bpy.context.scene
        objects=[x for x in sorted(scene.objects,key=lambda c:c.name)if x.animation_data and x.animation_data.action]
        act=[(x.name,x.animation_data.action.name,writer.sig(x.animation_data.action))for x in objects]
        samples={(o.name,k):[tuple(u.co)for u in c.keyframe_points]for o in objects for k,c in writer.tracks(o.animation_data.action).items()}
        return dict(bindings=act,fps=scene.render.fps,frames=[scene.frame_start,scene.frame_end],markers=sorted((m.name,m.frame)for m in scene.timeline_markers)),samples
    old={};delta={}
    for n in ('hp_potion','mp_potion'):
        f='AKM_V7_'+n+'_DrinkThrow.blend'
        ref,a=capture(base/f);old[n],b=capture(p/f)
        changes={}
        for k in a.keys()&b.keys():
            if a[k]==b[k]:continue
            if [r[0]for r in a[k]]!=[r[0]for r in b[k]]:changes[str(k)]='timing'
            else:changes[str(k)]=max(abs(x[1]-y[1])for x,y in zip(a[k],b[k]))
        delta[n]=dict(changes=changes,unmatched=list(a.keys()^b.keys()))
        print(n,len(changes),len(a.keys()^b.keys()),max((x for x in changes.values()if x!='timing'),default=0),flush=True)
    with (base/'old-replay.json').open('x',encoding='utf8')as f:json.dump(dict(bindings=old,delta=delta),f)
