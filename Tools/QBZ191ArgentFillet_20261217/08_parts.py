"""Give each part its own centered workspace, retaining WPN_root-space assembly coordinates."""
from pathlib import Path
import bpy,numpy as np,math,os,json
from mathutils import Matrix,Vector
name=Path(__file__).resolve().parent.name
base=Path('F:/FPSGAMEData/ArtProduction')/name
for path in sorted((base/'Parts').glob('AG_*.blend')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.use_preferences_save=False
    sc=bpy.context.scene
    sc.name=path.stem
    with bpy.data.libraries.load(str(path),link=False) as (src,dst):dst.objects=[o for o in src.objects if o.startswith('AG • ')]
    assert dst.objects
    col=bpy.data.collections.new(path.stem)
    sc.collection.children.link(col)
    points=[]
    for ob in dst.objects:
        col.objects.link(ob)
        points.extend(ob.matrix_world@Vector(co) for co in ob.bound_box)
        ob['AssemblySpace']='QBZ191 / WPN_root'
        for m in ob.data.materials:
            for node in m.node_tree.nodes:
                if node.type!='TEX_IMAGE':continue
                im=node.image
                file=base/'PBR'/Path(im.filepath).name
                assert file.exists(),file
                im.filepath='//../PBR/'+file.name
    lo=np.min(points,axis=0);hi=np.max(points,axis=0)
    centre=Vector((lo+hi)*.5)
    size=hi-lo
    bpy.context.view_layer.objects.active=dst.objects[0]
    sc['Placement']='Game art / WPN_root rest. Keep PBR and Parts as sibling folders.'
    turn=-1 if path.stem[3:5] in {'04','07','09'} else 1
    eye=Vector((turn,-.29,.24)).normalized()
    if path.stem[3:5] in {'16','17','15','18'}:eye=Vector((.75,-.5,.61)).normalized()
    if path.stem[3:5] in {'20','05','22'}:eye=Vector((1,.22,.17)).normalized()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            v=area.spaces.active
            v.overlay.show_overlays=False;v.show_gizmo=False;v.show_region_ui=False
            v.lens=50;v.clip_start=.00001
            v.region_3d.view_rotation=eye.to_track_quat('Z','Y')
            v.region_3d.view_location=centre
            v.region_3d.view_perspective='ORTHO'
            v.region_3d.view_distance=max(size[1]*.91,size[2]*1.47,size[0]*1.23,.011)
            v.shading.type='MATERIAL'
            v.shading.studiolight_background_alpha=0
            v.shading.studiolight_rotate_z=1.9
            v.shading.studiolight_intensity=1.4
    stage=path.with_suffix('.ready.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(stage),relative_remap=False,compress=True)
    os.replace(stage,path)
    print('WORKSPACE',path.stem,len(dst.objects),flush=True)
