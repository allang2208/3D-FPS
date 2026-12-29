"""Group and save the editable R5 game-prop maquette. Never modifies its inputs."""
import bpy,json,math
from mathutils import Vector,Quaternion,Matrix
from math import pi
from pathlib import Path
def make(name,parent):
    sub=bpy.data.collections.new(name);parent.children.link(sub);return sub

def assign(o,col):
    existing=list(o.users_collection)
    col.objects.link(o)
    for prev in existing:prev.objects.unlink(o)

def package(ctx):
    scene,centre,src=(ctx[k] for k in ('sc','centre','dest'))
    gallery=make('VB-01 L   /   VENOM BITE     •     R5',scene.collection)
    stages=make('STUDIO   /   Cycles',scene.collection)
    rig=make('Lighting',stages)
    angles=make('Views',stages)
    names=['01   Front   /   枪管外观','02   Front   /   斜面过渡','03   Body   /   长管型枪身',
           '04   Core   /   双牙液芯','05   Controls   /   侧饰与拨片','06   Grip   /   无徽微纹',
           '07   Finish   /   铭文与平行嵌纹','08   Sight   /   前后标记']
    children=[make(n,gallery) for n in names]
    holder=bpy.data.objects.new('VB-01 L   |   剧毒蛇咬 • 长管型 R5',None)
    holder.empty_display_type='PLAIN_AXES';holder.empty_display_size=5
    gallery.objects.link(holder)
    holder.location=centre
    holder['edition']='R5 • Display mesh for FPSGAME'
    holder['style']='Graphite / Satin olive / Venom glass'
    current=list(scene.objects)
    # Retire only hidden placeholders from this transient scene.
    for o in current:
        if o.hide_render or o.type=='CAMERA':
            bpy.data.objects.remove(o,do_unlink=True)
    # Outline the lettering so the file does not depend on a locally-installed font.
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    for o in list(scene.objects):
        if o.type!='FONT':continue
        solid=bpy.data.meshes.new_from_object(o.evaluated_get(graph),depsgraph=graph)
        label=bpy.data.objects.new('Etching / '+o.data.body.replace(' ',''),solid)
        scene.collection.objects.link(label);label.matrix_world=o.matrix_world.copy()
        label['caption']=o.data.body
        bpy.data.objects.remove(o,do_unlink=True)
    bpy.context.view_layer.update()
    matt=set()
    def category(o):
        n=o.name.lower()
        if 'terminal' in n or 'satin glint' in n:return 0
        if 'r5 / ' in n or 'r5 /' in n or 'factory compensator' in n or 'copper barrel' in n:return 1
        if 'sight' in n and 'slide and sights' not in n:return 7
        if n.startswith('pv2 / slide and sights') or n.startswith('pv2 / chassis'):return 2
        if any(key in n for key in ['grip frame','vipviper','heel','rakers','micrograin','magazine body','magazine shoe']):return 5
        if any(key in n for key in ['engraving','etching','right flank','satin incision','crown line','filigree']):return 6
        if any(key in n for key in ['fang','inclusion','glass seam','glimmer','cabochon','vignette','luminous','collar','graduation','bubble','index','chamfer','plaque','rim glint','surface highlight']):return 3
        if any(key in n for key in ['fibre','housing','window','light falloff','end key','top inlay','micro ridges','satin track','dark core','thin shoe']):return 7
        return 4
    for o in list(scene.objects):
        if o.type=='LIGHT':assign(o,rig);continue
        if o.type not in ('CURVE','MESH'):continue
        i=category(o)
        assign(o,children[i])
        m=o.matrix_world.copy();o.parent=holder;o.matrix_parent_inverse=holder.matrix_world.inverted();o.matrix_world=m
        for material in o.data.materials:
            if material:matt.add(material)
    # Material colours in solid viewport, authored shader graphs for full Cycles renders.
    used=set()
    for mat in matt:
        if not mat.use_nodes:continue
        shader=mat.node_tree.nodes.get('Principled BSDF')
        if shader:
            c=shader.inputs['Base Color'].default_value
            if mat.name.startswith('Vitrum'):c=(.108,.658,.015,1)
            mat.diffuse_color=tuple(c)
            mat.metallic=shader.inputs['Metallic'].default_value
            mat.roughness=shader.inputs['Roughness'].default_value
        for n in mat.node_tree.nodes:
            if n.type=='TEX_IMAGE' and n.image:used.add(n.image)
    dest=src/'Model'
    dest.mkdir(exist_ok=True,parents=True)
    for image in used:
        f=Path(bpy.path.abspath(image.filepath_raw))
        if not image.packed_file:
            if f.is_file():
                data=f.read_bytes()
                image.pack(data=data,data_len=len(data))
            else:
                image.pack()
        image.filepath_raw='//../Relief/'+f.name
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    def camera(name,focus,delta,span,res,twist=0,rot=None):
        lens=bpy.data.cameras.new(name);lens.type='ORTHO';lens.clip_end=4000
        lens.ortho_scale=span;lens.display_size=9
        o=bpy.data.objects.new(name,lens)
        angles.objects.link(o);o.location=Vector(focus)+Vector(delta)
        o.rotation_euler=(Vector(focus)-o.location).to_track_quat('-Z','Y').to_euler()
        if rot is not None:o.rotation_euler=rot
        if twist:o.rotation_euler=(o.rotation_euler.to_quaternion()@Quaternion((0,0,1),twist)).to_euler()
        o['art_size']=list(res)
        return o
    hero=camera('01_Beauty',centre+Vector((0,0,16.3)),(492,-224,151),276,(3080,2240),-.096)
    camera('02_Port',centre,(425,0,0),280,(3500,2180))
    camera('03_Reverse',centre,(-425,0,0),280,(2440,1520))
    camera('04_Crown',centre,(0,0,425),280,(2650,496),rot=(0,0,pi/2))
    camera('05_Fore',centre,(0,-425,0),169,(508,1540))
    camera('06_Flutes',(0,-143,23),(304,-238,103),88,(1690,1030),-.052)
    camera('07_Shoulder',(9,-72,23),(411,-98,81),75,(1620,944))
    camera('08_Length',(0,-109,18),(470,0,0),151,(2220,905))
    camera('09_Glance',(2,-103,21),(215,-375,130),150,(2100,1240),-.19)
    scene.camera=hero
    bpy.context.view_layer.update()
    for o in scene.objects:
        o.select_set(False)
        if o.type in ('LIGHT','CAMERA'):o.hide_set(True)
    bpy.context.view_layer.objects.active=holder
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active
                view.clip_start=.1;view.clip_end=4000
                view.overlay.show_overlays=False
                view.shading.type='SOLID';view.shading.color_type='MATERIAL'
                view.shading.show_cavity=True;view.shading.cavity_type='WORLD'
                view.shading.show_specular_highlight=True
                view.region_3d.view_rotation=hero.rotation_euler.to_quaternion()
                view.region_3d.view_distance=264
                view.region_3d.view_location=centre+Vector((0,0,16.3))
                view.region_3d.view_perspective='ORTHO'
    scene.name='Venom Bite R5 • 外观模型'
    scene.unit_settings.system='NONE'
    scene.render.resolution_x=3080;scene.render.resolution_y=2240;scene.render.resolution_percentage=100
    scene.render.filepath='//renders/Beauty.png'
    scene.render.use_persistent_data=False;scene.cycles.samples=26
    scene['source_art']='Pit Viper 2011 V2  •  FPSGAME  •  Original by D_U / CC BY 4.0'
    scene['version']='VB–01 L    /    VENOM BITE    /    R5'
    readme=bpy.data.texts.new('READ ME · 外观模型')
    readme.write('剧毒蛇咬  |  Venom Bite  |  R5\n\nGame-art maquette. Unitless, nonfunctional.\nOpen 01–08 for the editable parts. STUDIO contains lighting and orthographic cameras. F12 for the full Cycles surface.\n\n原始基础造型  D_U · Low Poly TTI JW4 Pit Viper 2011  (CC BY 4.0)\nhttps://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153\nhttps://creativecommons.org/licenses/by/4.0/\n\nFPSGAME  |  modified game artwork, elongated silhouette, original graphics, relief and finishes.\n')
    master=dest/'PitViper2011_VenomBite_R5.blend'
    bpy.context.preferences.filepaths.save_version=0
    manifest={'edition':'Model_R5','display_length_relative_to_R4':1+(ctx['reach']+ctx['extension'])/ctx['oldlength'],
              'materials':len(matt),'packed':[im.name for im in used if im.packed_file],
              'collections':{c.name:len(c.objects) for c in children},
              'cameras':[o.name for o in angles.objects],
              'blender':bpy.app.version_string,'master':master.name}
    bpy.ops.wm.save_as_mainfile(filepath=str(master),compress=True,relative_remap=False)
    (src/'model_r5.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PV2ART saved master',master,manifest,flush=True)
