"""Offline catalog icons. Open unmodified prop sources and render scene geometry on alpha."""
import bpy, bmesh, json, sys, math
from pathlib import Path
from mathutils import Vector, Matrix
here=Path(__file__).resolve().parent
project=here.parents[1]
args=sys.argv[sys.argv.index('--')+1:]
art=Path(args[0])
target=here/'Icons'
target.mkdir(exist_ok=True)
ap=art/'Weapons/AutumnPheasant_20261227'
rod=art/'WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218'
def studio(w,h,ambient=.42,exposure=0):
    sc=bpy.context.scene
    for o in list(sc.objects):
        if o.type in ('LIGHT','CAMERA'):bpy.data.objects.remove(o,do_unlink=True)
    sc.render.engine='CYCLES'
    sc.render.film_transparent=True
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGBA'
    sc.render.image_settings.color_depth='8'
    sc.render.resolution_x=w; sc.render.resolution_y=h; sc.render.resolution_percentage=100
    sc.render.use_border=False
    sc.render.use_compositing=False
    sc.render.use_sequencer=False
    sc.render.use_simplify=False
    sc.cycles.samples=96
    sc.cycles.max_bounces=6
    sc.cycles.use_denoising=True
    sc.cycles.adaptive_threshold=.01
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=exposure
    sc.cycles.device='CPU'
    sc.render.threads_mode='FIXED';sc.render.threads=4
    sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu=False
    sc.world=bpy.data.worlds.new('Catalog | cool return')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.72,.79,.93,1)
    bg.inputs['Strength'].default_value=ambient
    return sc
def light(label,pos,look,power,w,h,color=(1,1,1)):
    d=bpy.data.lights.new(label,'AREA')
    d.shape='RECTANGLE'; d.size=w; d.size_y=h; d.color=color; d.energy=power
    o=bpy.data.objects.new(label,d); bpy.context.scene.collection.objects.link(o)
    o.location=pos
    o.rotation_euler=(Vector(look)-o.location).to_track_quat('-Z','Y').to_euler()
def shoot(sc,objects,name,axis,up,fill=.93,ref_length=0):
    bpy.context.view_layer.update()
    cam=bpy.data.cameras.new('Grid ortho')
    cam.type='ORTHO';cam.clip_start=.001;cam.clip_end=100
    ob=bpy.data.objects.new('Grid camera',cam);sc.collection.objects.link(ob)
    sc.camera=ob
    z=Vector(axis).normalized()
    x=Vector(up).cross(z).normalized()
    y=z.cross(x)
    basis=Matrix((x,y,z))
    ob.rotation_euler=basis.transposed().to_euler()
    pts=[basis@(o.matrix_world@v.co) for o in objects for v in o.data.vertices]
    mn=Vector([min(p[i] for p in pts) for i in range(3)])
    mx=Vector([max(p[i] for p in pts) for i in range(3)])
    delta=mx-mn
    ob.location=basis.transposed()@((mx+mn)/2)+z*6
    w,h=sc.render.resolution_x,sc.render.resolution_y
    cam.ortho_scale=max(max(delta.x,ref_length)/w,delta.y/h)*max(w,h)/fill
    sc.render.filepath=str(target/(name+'.png'))
    print('ICON',name,'frame',w,h,'width/height',round(delta.x,5),round(delta.y,5),'span',round(cam.ortho_scale,5),flush=True)
    bpy.ops.render.render(write_still=True)
def resin():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(project/'SourceAssets/SearchMaintenance20261012/Export/SM_Search_Resin.glb'))
    sc=studio(512,256,.22,-.15)
    obj=[o for o in sc.objects if o.type=='MESH']
    for o in obj:
        mat=o.matrix_world.copy()
        o.parent=None
        o.matrix_world=Matrix.Scale(20,4)@mat
    light('Key',(-2.1,-2.8,4.5),(0,0,0),320,3.3,2.4,(1,.94,.82))
    light('Silver strip',(.0,3.1,2.1),(0,0,0),165,4.3,.72,(.83,.94,1))
    light('Fold',(3.6,-1.2,2),(0,0,0),180,1.25,3.4,(.65,.84,1))
    light('Left edge',(-3.1,.8,.6),(0,0,0),105,.6,3.1,(.58,.8,1))
    shoot(sc,obj,'search_resin_adhesive',(0,-.775,.635),(0,0,1),.935)
def fishing():
    bpy.ops.wm.open_mainfile(filepath=str(rod/'Blender/FishingRod_Bamboo_Pure4KPBR.blend'))
    sc=studio(256,1024,.65,.16)
    o=bpy.data.objects['SM_FC_BambooFishingRod']
    # Icon-only display copy. Give the reel equal radial and axial scale near the hub.
    # A progressively wider radius near the tip keeps the bamboo continuous in a 128px slot.
    o.data=o.data.copy()
    for v in o.data.vertices:
        p=v.co
        t=(p.z+.30)/2.28
        radial=2.42
        if t>.194:
            u=min(1,(t-.194)/.806)
            radial*=((1-.53*u)/(1-.80357*u))
        p.x*=radial;p.y*=radial
        if t<.057: pos=t*1.35
        elif t<.121:pos=.057*1.35+(t-.057)*2.42
        elif t<.194:pos=.057*1.35+.064*2.42+(t-.121)*1.48
        else:pos=.33987+(t-.194)*(.66013/.806)
        p.z=-.30+pos*2.28
    # The guide thread is the only connected strand spanning from reel to tip.
    # Keep a constant line weight even where the tip of the bamboo is exaggerated.
    bm=bmesh.new();bm.from_mesh(o.data)
    remaining=set(bm.verts)
    while remaining:
        group=[];todo=[remaining.pop()]
        while todo:
            v=todo.pop();group.append(v)
            for edge in v.link_edges:
                nb=edge.other_vert(v)
                if nb in remaining:
                    remaining.remove(nb);todo.append(nb)
        if max(v.co.z for v in group)-min(v.co.z for v in group)<1.6:continue
        for v in group:
            u=max(0,min(1,((v.co.z+.30)/2.28-.33987)/.66013))
            v.co.y*=(1-.80357*u)/(1-.53*u)*.86
    bm.to_mesh(o.data);bm.free()
    o.data.update()
    o.rotation_euler=(0,math.radians(-7.1),math.radians(161))
    light('Reel softbox',(.85,-1.95,.17),(0,0,.15),108,1.3,1.6,(1,.90,.71))
    light('Shaft return',(-.95,-1.25,1.22),(0,0,1.05),102,.64,2.7,(1,.91,.82))
    light('Silhouette',(-1.0,1.5,1.05),(0,0,.9),184,1.0,2.6,(.62,.79,1))
    light('Brass line',(1.2,.25,.35),(0,0,.35),45,.28,2.0,(1,.87,.62))
    shoot(sc,[o],'fishing_rod',(0,-1,0),(0,0,1),.95)
def short725():
    bpy.ops.wm.open_mainfile(filepath=str(ap/'Short_R1/Source/SK_725_Manny_Short.blend'))
    sc=studio(800,320,.24,-.65)
    o=bpy.data.objects['SK_725_Manny_Short']
    o.parent=None;o.modifiers.clear();o.shape_key_clear()
    o.matrix_world=Matrix.Identity(4)
    mesh=o.data
    b=bmesh.new();b.from_mesh(mesh)
    # Only the external gun. Strip the original first-person arms and loose reload props.
    keep={'AP725_Walnut','AP725_Bluing','AP725_Chase','AP725_Steel'}
    remove=[face for face in b.faces if mesh.materials[face.material_index].name not in keep]
    bmesh.ops.delete(b,geom=remove,context='FACES')
    bmesh.ops.delete(b,geom=[v for v in b.verts if not v.link_faces],context='VERTS')
    b.to_mesh(mesh);b.free();mesh.update()
    for mat in mesh.materials:
        if not mat or mat.name not in keep:continue
        mat.use_nodes=True
        nt=mat.node_tree;p=nt.nodes.get('Principled BSDF')
        key=mat.name[6:]
        if key=='Walnut':p.inputs['Specular IOR Level'].default_value=.21
        if key=='Steel':
            p.inputs['Base Color'].default_value=(.2,.23,.26,1)
            p.inputs['Metallic'].default_value=.87
            p.inputs['Roughness'].default_value=.32
            continue
        def image(suffix):
            n=nt.nodes.new('ShaderNodeTexImage')
            n.image=bpy.data.images.load(str(ap/'Game_R1/Source'/('T_725_'+key+'_'+suffix+'.png')))
            if suffix!='BaseColor':n.image.colorspace_settings.name='Non-Color'
            return n.outputs[0]
        nt.links.new(image('BaseColor'),p.inputs['Base Color'])
        orm=nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(image('ORM'),orm.inputs[0])
        nt.links.new(orm.outputs[1],p.inputs['Roughness'])
        nt.links.new(orm.outputs[2],p.inputs['Metallic'])
        flip=nt.nodes.new('ShaderNodeVectorMath');flip.operation='MULTIPLY_ADD'
        flip.inputs[1].default_value=(1,-1,1);flip.inputs[2].default_value=(0,1,0)
        nt.links.new(image('NormalDX'),flip.inputs[0])
        normal=nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(flip.outputs[0],normal.inputs['Color'])
        nt.links.new(normal.outputs[0],p.inputs['Normal'])
    ctr=(0,0,-.8)
    light('Steel edge',(-.48,.45,.23),ctr,50,1.7,.54,(.92,.96,1))
    light('Walnut',(-1.05,-.35,-.36),ctr,17,1.4,.59,(1,.95,.88))
    light('Crown',(.58,.1,-.29),ctr,74,1.4,.28,(.81,.9,1))
    light('Lower return',(-.62,.3,-1.4),ctr,19,1.5,.31)
    shift=json.loads((ap/'Short_R1/Source/variant.json').read_text())['shift_ue_cm']/100
    length=max(v.co.y for v in mesh.vertices)-min(v.co.y for v in mesh.vertices)
    shoot(sc,[o],'ue_725_short_barrel',(-1,0,0),(0,0,1),.91,length+shift)
for key,fn in [('resin',resin),('rod',fishing),('725',short725)]:
    if len(args)==1 or key in args[1:]:fn()
