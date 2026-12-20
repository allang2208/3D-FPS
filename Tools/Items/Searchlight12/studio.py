# Packed reference, cameras and studio are separate from the authoring collections.
group("90    •    相机与柔光箱    |    Studio",None)
scene.render.engine='CYCLES'
scene.cycles.samples=80
scene.cycles.use_denoising=True
scene.cycles.max_bounces=12
scene.cycles.transparent_max_bounces=12
scene.render.resolution_x=1800
scene.render.resolution_y=2200
scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Base Contrast'
scene.frame_start=1; scene.frame_end=5
scene.world=bpy.data.worlds.new("Neutral studio  |  灰棚")
scene.world.use_nodes=True
node=scene.world.node_tree.nodes.get("Background")
node.inputs['Color'].default_value=(.245,.25,.26,1)
node.inputs['Strength'].default_value=.86
focus=V((0,-8,321))
def aim(p,target):
    return (V(target)-V(p)).to_track_quat('-Z','Y').to_matrix()
def softbox(name,centre,power,width,height,rgb,point=focus):
    light=bpy.data.lights.new(name,'AREA')
    light.shape='RECTANGLE';light.size=width*mm;light.size_y=height*mm
    light.energy=power; light.color=rgb
    attach(name,light,centre,None,aim(centre,point))
softbox("Key  /  左上柔光",(-550,-680,1160),19,825,720,(1,.969,.927))
softbox("Strip  /  右侧轮廓",(740,215,785),15,275,1020,(.826,.905,1))
softbox("Fill  /  正面长条",(428,-895,445),6.5,230,760,(1,.984,.96))
softbox("Back  /  后上柔光",(-300,800,970),20,690,910,(.91,.947,1))
softbox("Rim  /  掠射光",(-810,110,409),7,145,800,(.865,.915,1))
softbox("Reflector  /  低位反射卡",(-244,-580,6),2.9,524,136,(1,.951,.88))
views=[("01  •  主视角", (960,-1550,718),False),
       ("02  •  正面", (0,-1810,321),True),
       ("03  •  侧面", (1810,-8,321),True),
       ("04  •  背面", (0,1810,321),True),
       ("05  •  背面斜视", (1130,1470,656),False)]
for i,(name,pos,ortho) in enumerate(views):
    ca=bpy.data.cameras.new(name)
    ca.lens=84; ca.sensor_fit='VERTICAL'
    ca.type='ORTHO' if ortho else 'PERSP'
    ca.ortho_scale=.735
    ca.clip_start=.005;ca.clip_end=50
    cam=attach(name,ca,pos,None,aim(pos,focus))
    mark=scene.timeline_markers.new(name,frame=i+1); mark.camera=cam
    if i==0:scene.camera=cam
scene.frame_set(1)
if ref.is_file():
    img=bpy.data.images.load(str(ref))
    img.name="00  |  原始三视图 · Reference"
    img.pack()
    img.filepath="//"+ref.name
    img.use_fake_user=True
    for scr in bpy.data.screens:
        for ar in scr.areas:
            if ar.type=='IMAGE_EDITOR' and scr.name=='UV Editing':
                ar.spaces.active.image=img
info=bpy.data.texts.new("00   •   使用说明.txt")
info.use_fake_user=True
info.write("""十二芯探照灯   |   Blender 5.1   •   V1
底座着地，正面朝 -Y。图纸无标尺，按每像素约 1 毫米制作。目标总高约 640 毫米。
视图方向与用户原图一致，侧面图的灯口朝左。

00 控制器
SL12   整体移动或等比缩放
PAN    绕 Z 轴调整朝向
TILT   绕 X 轴调整灯筒俯仰。线束按图示静态姿势制作，大幅更改角度后可编辑曲线重新布线。

小键盘 0 切入相机。时间轴 1 至 5 只切换观察机位，依次为主视角、正、侧、背、背面斜视。
小键盘 1、3、Ctrl+1 可直接切换正交视图。
图像编辑器可选择「原始三视图」。镜片与玻璃请在材质预览模式查看，选择保护可在大纲视图关闭。
大纲视图中 01 至 13 为模型分件，90 为独立布光与相机。所有材质为本地节点，无外部贴图。
三面可见结构按原图还原。左右遮挡处、固定耳座、背部细字和接线深度按可见轮廓推定。
参考图由用户提供，仅作为造型依据。已内嵌本版 Python 文件。请保留编辑后的母版，在独立目录运行重建。
""")
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type!='VIEW_3D':continue
        space=ar.spaces.active
        space.lens=52
        space.clip_start=.002
        space.clip_end=80
        space.overlay.show_floor=False
        space.overlay.show_axis_x=False;space.overlay.show_axis_y=False
        space.overlay.show_cursor=False
        space.overlay.show_relationship_lines=False
        space.overlay.show_extras=False
        space.region_3d.view_location=focus*mm
        space.region_3d.view_distance=1.155
        space.region_3d.view_rotation=aim(views[0][1],focus).to_quaternion()
        space.region_3d.view_perspective='ORTHO'
        space.shading.type='MATERIAL'
        space.shading.use_scene_lights=False
        space.shading.use_scene_world=False
        space.shading.studio_light='studio.exr'
        space.shading.studiolight_background_alpha=0.0
        space.shading.studiolight_rotate_z=.33
        space.shading.studiolight_intensity=1.24
        space.shading.color_type='MATERIAL'
