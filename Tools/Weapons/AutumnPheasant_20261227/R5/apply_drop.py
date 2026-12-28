"""Swap the rigid insert in both Blender masters without changing their transforms or animation."""
import bpy,bmesh,sys,pickle,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
profiles=pickle.load((WORK/'drop.pkl').open('rb'))
def change(ob,parts):
    me=ob.data
    group=ob.vertex_groups['j_breakaction'].index
    bm=bmesh.new();bm.from_mesh(me)
    weights=bm.verts.layers.deform.verify()
    finish=bm.faces.layers.int.get('FinishID')
    uvslot=bm.loops.layers.uv.get('UV0')
    previous=[v for v in bm.verts if v[weights].get(group,0.)>.99]
    bmesh.ops.delete(bm,geom=previous,context='VERTS')
    for p in parts:
        verts=[]
        for x,y,z in p['v']:
            v=bm.verts.new(((x-500.)*.001,y*.001,z*.001))
            v[weights][group]=1.
            verts.append(v)
        for tri,chart in zip(p['f'],p['uv']):
            face=bm.faces.new(tuple(verts[i] for i in tri))
            face.smooth=True
            if finish is not None:face[finish]=int(p['mat'])
            for lp,st in zip(face.loops,chart):lp[uvslot].uv=tuple(st)
    bm.normal_update();bm.to_mesh(me);bm.free();me.update()
    ob['contour_revision']='R5 • Dewdrop'
def swap(animate):
    src=MOTION/'AutumnPheasant_Motion.blend' if animate else STATIC/'AutumnPheasant.blend'
    dst=FINAL/'AutumnPheasant_Motion.blend' if animate else MASTER/'AutumnPheasant.blend'
    bpy.ops.wm.open_mainfile(filepath=str(src))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    for p in profiles[0]:change(scene.objects[p['name']],[p])
    if not animate:
        for i in (1,2):change(scene.objects['AP_Bluing_LOD'+str(i)],profiles[i])
    for img in list(bpy.data.images):
        if not img.name.startswith('AP_Bluing_'):continue
        fn=Path(img.filepath).name
        if not fn.startswith('AP_Bluing_'):fn=img.name
        target=MASTER/'Textures/Bluing'/fn
        layer=bpy.data.images.load(str(target),check_existing=False)
        layer.colorspace_settings.name=img.colorspace_settings.name
        layer.alpha_mode=img.alpha_mode
        layer.pack()
        layer.filepath='//Textures/Bluing/'+fn
        img.user_remap(layer)
        bpy.data.images.remove(img)
        layer.name=fn
    scene['AP_model']='Autumn Pheasant • R5'
    if animate:scene['AP_motion']='Motion R3 • retained R2 timing and slots'
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
    print('Updated',str(dst))
for active in (False,True):swap(active)
