"""RifleMagazineGrip V4 writer. Run from the approved clean checkout only.

The uncorrected 3-finger channels are part of each approved editable V4 file.
Rebuild the index correction in a new action; never edit or import the source.
"""
from pathlib import Path
import sys,os,json,hashlib,array
import bpy
from mathutils import Quaternion
def need(ok,n):
    if not ok:raise RuntimeError(str(n))
def read(p):return json.loads(p.read_bytes())
def smooth(t):
    t=max(0,min(1,t));return t*t*(3-2*t)
def tracks(action):
    return {(c.data_path,c.array_index):c for la in action.layers for st in la.strips for bag in st.channelbags for c in bag.fcurves}
def sig(action):
    h=hashlib.sha256()
    for k,c in sorted(tracks(action).items()):
        h.update(str(k).encode());p=c.keyframe_points
        a=array.array('f',[0])*(2*len(p))
        if p:p.foreach_get('co',a)
        h.update(a)
    return h.hexdigest()
def correct(r,action,held,opened):
    result=action.copy()
    result.use_fake_user=True
    r.animation_data.action=result
    r.animation_data.action_slot=result.slots[0]
    t=tracks(result)
    for n in ('index_01_l','index_02_l','index_03_l'):
        curves=[t['pose.bones["'+n+'"].rotation_quaternion',axis]for axis in range(4)]
        grip=Quaternion(held[n]);spread=Quaternion(opened[n]);prev=None
        for j,k in enumerate(curves[0].keyframe_points):
            f=float(k.co.x);q=Quaternion([c.keyframe_points[j].co.y for c in curves])
            if 20<=f<=254:
                start=q.copy()
                q=q.slerp(spread,smooth((f-20)/12)).slerp(grip,smooth((f-38)/8))
                q=q.slerp(spread,smooth((f-237)/8)).slerp(start,smooth((f-244)/10));q.normalize()
            if prev is not None and prev.dot(q)<0:q.negate()
            prev=q.copy()
            for axis,c in enumerate(curves):
                k=c.keyframe_points[j];k.co.y=q[axis];k.interpolation='LINEAR'
        for c in curves:c.update()
    return result
def export(r,sc,dest,step):
    need(not dest.exists(),dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    r.hide_set(False);r.select_set(True);bpy.context.view_layer.objects.active=r
    sc.frame_set(148);bpy.context.view_layer.update()
    need('FINISHED' in bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'ARMATURE'},
        axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_step=step,bake_anim_simplify_factor=0),dest)
def refs(base,allowed):
    def valid(path):
        p=path.resolve(strict=True)
        need(p.is_relative_to(base) and p.relative_to(base).as_posix()in allowed,p)
    for lib in bpy.data.libraries:
        need(not lib.is_missing,lib.name)
        valid(Path(bpy.path.abspath(lib.filepath,library=lib.parent)))
    for im in bpy.data.images:
        if im.source!='FILE' or im.type in ('RENDER_RESULT','COMPOSITING'):continue
        if not im.packed_file and im.filepath:valid(Path(bpy.path.abspath(im.filepath,library=im.library)))
        need(min(im.size)>0,im.name)
    need(not any(v.is_missing for v in bpy.data.objects),'missing linked object')
def one(base,task,key,product):
    v4=Path(__file__).resolve().parent
    info=task['jobs'][key]
    gun,mag,family,clip=key.split('/')
    p=base/info['scene']
    need(p.parent==v4/gun/mag/family and p.is_file(),p)
    need('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False),p)
    refs(base,task['files'])
    sc=bpy.context.scene;r=bpy.data.objects['SK_M4_Infima']
    previous=r.animation_data.action
    need(previous.name==p.stem+'_IndexClearanceV4' and list(previous.frame_range)==info['frames'],previous.name)
    need(sc.render.fps/sc.render.fps_base==info['fps'],key)
    expected=sig(previous)
    # Deliberately discard the final action in memory before baking its replacement.
    seed=bpy.data.actions[p.stem+'_FingerContactV3']
    need(seed!=previous and list(seed.frame_range)==info['frames'],seed.name)
    seedhash=sig(seed)
    r.animation_data.action=seed;r.animation_data.action_slot=seed.slots[0]
    bpy.data.actions.remove(previous,do_unlink=True)
    hold=read(v4/'selected_grasp.json')[gun]['finger_basis']
    opened=read(v4/'transitions.json')[gun]['open_basis']
    action=correct(r,seed,hold,opened);action.name=p.stem+'_IndexClearanceV4'
    actual=sig(action)
    need(expected==actual and sig(seed)==seedhash,(key,expected,actual))
    export(r,sc,product/'IndexClearanceV4'/Path(key).parent/(p.stem+'.fbx'),info['fps']/info['rate'])
    return dict(scene=info['scene'],action=action.name,seed=seedhash,curves=len(tracks(action)),keys=actual,
                frames=list(action.frame_range),fps=info['fps'],rate=info['rate'])
if __name__=='__main__':
    raise SystemExit('Use Tools/AssetHygiene/SourceConsolidation/Round14/export_current.py with a new Work directory.')
