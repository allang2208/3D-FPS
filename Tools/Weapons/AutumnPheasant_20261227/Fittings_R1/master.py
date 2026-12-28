"""Build the two editable, self-contained Blender deliverables."""
import sys,bpy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motion import *
CONTROL='00 • 725 | 配件切换'
UPPER=['OFF','Bridge']+ORDER[:7]
LOWER=['OFF','Collar']+ORDER[7:]
def choices(sc,g):
    ctrl=bpy.data.objects.new(CONTROL,None);sc.collection.objects.link(ctrl)
    ctrl.empty_display_type='PLAIN_AXES';ctrl.empty_display_size=.012
    ctrl.location=(.125,0,.158);ctrl.show_in_front=True;ctrl.show_name=False
    ctrl.lock_location=ctrl.lock_rotation=ctrl.lock_scale=(True,True,True)
    for label,values,init in [('Optic',UPPER,2),('Device',LOWER,4)]:
        ctrl[label]=init
        msg='   '.join(str(i)+' '+n for i,n in enumerate(values))
        ctrl.id_properties_ui(label).update(min=0,max=len(values)-1,description=msg,default=init)
        for j,key in enumerate(values[1:],start=1):
            for ob in g[key]:
                if ob.type!='MESH':continue
                for prop in ['hide_render','hide_viewport']:
                    d=ob.driver_add(prop).driver;d.type='SCRIPTED'
                    v=d.variables.new();v.name='slot';v.type='SINGLE_PROP'
                    tar=v.targets[0];tar.id=ctrl;tar.data_path='["'+label+'"]'
                    d.expression='slot == 0' if j==1 else 'slot != '+str(j)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=ctrl;ctrl.select_set(True)
    note=bpy.data.texts.new('00 • AP725 使用说明')
    note.write('秋林飞雉  /  可拆卸附件   Fittings R1\n\n选中 00 • 725 | 配件切换，在物体属性的自定义属性里切换两个整数。数值 0 拆下整套，1 保留空座。\n')
    for name,values in [('Optic',UPPER),('Device',LOWER)]:note.write('\n'+name+'\n'+'\n'.join(str(i)+'  '+s for i,s in enumerate(values))+'\n')
    note.write('\n快捷键 Numpad 0 进入相机。动画版默认播放双发装填片段。按 Alt+P 清除预览范围后可在时间线上选其他动作。原第一人称相机 AP • Eye 保留。\n上下组件均跟随 tag_barrel_attach。附件各自的瞄准与发射标记位于所属集合。')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.overlay.show_overlays=False
                space.clip_start=.0005;space.clip_end=40
                space.shading.type='SOLID';space.shading.color_type='MATERIAL';space.shading.light='STUDIO'
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_camera_zoom=10
            if area.type=='PROPERTIES':
                try:area.spaces.active.context='OBJECT'
                except:pass
    sc['AP725_release']='Fittings_R1'
    sc['AP725_setup']='00 • 725 | 配件切换   /   Object > Custom Properties'
    sc.frame_set(sc.frame_current);bpy.context.view_layer.update()
def save(sc,name):
    # Avoid references to intermediate work paths in the editable models.
    for j in bpy.data.images:
        if not j.users or j.source!='FILE' or j.packed_file:continue
        if not Path(bpy.path.abspath(j.filepath)).is_file():raise ValueError((j.name,j.filepath))
        j.pack()
    sc.render.filepath='//Render/AP725_';sc.cycles.samples=40
    sc.render.image_settings.file_format='PNG'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/name),compress=True)
    print('AP7_SAVED',name,flush=True)
def setup_anim(sc,g):
    bind(sc,g);sc.use_preview_range=True;sc.frame_preview_start=572;sc.frame_preview_end=788
    anchor=frame(sc,648)
    light_case(sc,anchor);sc.view_settings.exposure=-.64
    place(sc,(-84,0,-45),(.47,1,.48),702,(1920,1200),-29,anchor)
    rig=sc.objects['AP • Motion rig'];b=rig.data.bones['tag_sling']
    cam=sc.camera;card=sc.objects['AP7 • Cyclorama']
    for ob in [cam]+[x for x in sc.objects if x.type=='LIGHT' and x.name.startswith('AP7 •')]:
        local=anchor.inverted()@ob.matrix_world.copy()
        ob.parent=rig;ob.parent_type='BONE';ob.parent_bone=b.name
        ob.matrix_parent_inverse=Matrix.Translation((0,-b.length,0))@b.matrix_local.inverted()
        ob.matrix_basis=local
    card.parent=cam;card.matrix_parent_inverse=Matrix.Identity(4)
    card.matrix_basis=Matrix.Translation((0,0,-3.35))@Matrix.Scale(2.,4)
    for fr,phase in [(572,0),(579,0),(617,1),(706,1),(748,0),(788,0)]:
        M=cam.matrix_basis.copy()
        # Lens tracks the approved reload without modifying any original animation curve.
        d=Vector((.47,1,.48)).normalized()
        loc=Vector((-.084,0,.065-.110*phase))+d*(.702*cam.data.lens/36.)
        cam.matrix_basis=Matrix.Translation(loc)@(-d).to_track_quat('-Z','Y').to_matrix().to_4x4()@Matrix.Rotation(math.radians(-21-8*phase),4,'Z')
        for prop in ['location','rotation_euler']:cam.keyframe_insert(data_path=prop,frame=fr)
    sc.frame_set(648)
    for f,label in [(348,'01 / 单发'),(572,'02 / 双发'),(996,'03 / 快装一发'),(1168,'04 / 双联快装')]:
        sc.timeline_markers.new('AP7 • '+label,frame=f)
def main():
    for animated in (False,True):
        bpy.ops.wm.open_mainfile(filepath=str(MOTION if animated else BASE),load_ui=False)
        sc=stage(animated)
        g=create(ORDER)
        if animated:setup_anim(sc,g)
        else:
            place(sc,(-82,0,57),(-.55,-1,.29),582,(2304,1256),-6)
            dump(OUT/'Fittings.json',dict(version='Fittings_R1',joint=ROOT,art_scale=SCALE,choices={'Optic':UPPER,'Device':LOWER},attachments=railmap,
                mounts={key:dict(obj=g[key][0].name,triangles=len(g[key][0].data.loop_triangles),uv=g[key][0].data.uv_layers.active.name) for key in ['Bridge','Collar']}))
        choices(sc,g)
        save(sc,'AP725_Fittings_Motion.blend' if animated else 'AP725_Fittings.blend')
if __name__=='__main__':main()
