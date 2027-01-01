"""Independent read-only control. Never staged in either production checkout."""
from pathlib import Path
import sys,hashlib,json
def read_control(base):
    import bpy
    sys.path.insert(0,str(base))
    import build_index_animations as writer
    res={}
    def read(p):
        if 'FINISHED' not in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False):raise RuntimeError(p)
        return bpy.context.scene
    for group in ('hp_potion','mp_potion'):
        scene=read(base/('AKM_V7_'+group+'_DrinkThrow.blend'))
        act=[(x.name,x.animation_data.action.name,writer.sig(x.animation_data.action))for x in sorted(scene.objects,key=lambda c:c.name)if x.animation_data and x.animation_data.action]
        res[group]=dict(bindings=act,fps=scene.render.fps,frames=[scene.frame_start,scene.frame_end],markers=sorted((m.name,m.frame)for m in scene.timeline_markers))
    mats={}
    for version in ('FingerContactV3','IndexClearanceV4'):
        scene=read(base/'SourceAssets/RifleMagazineGrip20260922'/version/'AKM/standard/base/A_AKM_reload.blend')
        rig=next(o for o in scene.objects if o.type=='ARMATURE')
        scene.frame_set(0);bpy.context.view_layer.update()
        mats[version]={b.name:[list(r)for r in b.matrix]for b in rig.pose.bones}
    if mats['FingerContactV3']!=mats['IndexClearanceV4']:raise RuntimeError('different entry pose')
    with (base/'control.json').open('x',encoding='utf8')as f:json.dump(dict(potion=res,entry=mats['IndexClearanceV4']),f)
if '--'in sys.argv:read_control(Path(sys.argv[-1]))
else:
    from export_current import *
    base=HOME/'Control';base.mkdir()
    saved=prior()
    shutil.copyfile(HERE/'build_index_animations.py',base/'build_index_animations.py')
    for family in ('hp_potion','mp_potion'):
        p=POTION/('AKM_V7_'+family+'_DrinkThrow.blend')
        savecopy(p,base/p.name,saved[p]['sha256'])
    doc=load(INDEX)
    for version in ('FingerContactV3','IndexClearanceV4'):
        p=SRC/version/'AKM/standard/base/A_AKM_reload.blend';r=doc['sources'][p.relative_to(D).as_posix()]
        savecopy(p,base/rel(p),r['sha256'])
        for _,im,_,_ in json.loads(zlib.decompress((D/r['recipe']).read_bytes()))['images']:
            if not (base/rel(D/im)).exists():savecopy(D/im,base/rel(D/im),saved[D/im]['sha256'])
        for dep in r['dependencies']:
            linked=doc['shared'][dep];q=base/rel(D/dep)
            if not q.exists():savecopy(D/linked['source'],q,linked['sha256'])
    subprocess.run([str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(HERE/'control14.py'),'--',str(base)],cwd=base,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    print('equal frame zero',len(load(base/'control.json')['entry']))
