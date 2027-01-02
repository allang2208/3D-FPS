"""Run with Blender -b --factory-startup. The staging folder only contains six editable masters."""
from pathlib import Path
import bpy,json
P = Path(__file__).resolve().parent
out = P / "Export"
out.mkdir()
records={}
for f in sorted((P/"Blends").glob("*.blend")):
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
    obj,=[x for x in bpy.context.scene.objects if x.type=="MESH"]
    name="SM_WoodCore_"+f.stem.rsplit("_",1)[1]
    if name!=obj.name or any(img.filepath and not img.packed_file for img in bpy.data.images if img.source=="FILE"):
        raise ValueError(("Authoring dependencies changed",name))
    scene=bpy.context.scene
    camera=scene.camera
    mat,=obj.data.materials
    attrs=obj.data.color_attributes["SurfaceRole"]
    if attrs.domain!="CORNER" or len(attrs.data)!=len(obj.data.loops):
        raise ValueError(name)
    records[name]=dict(master=f.name,material=mat.name,vertices=len(obj.data.vertices),
        polygons=len(obj.data.polygons),slotCount=len(obj.data.materials),uvLayers=len(obj.data.uv_layers),
        redCorners=sum(c.color[0]>.5 for c in attrs.data),nodes=len(mat.node_tree.nodes),links=len(mat.node_tree.links),
        sizeCM=[round(v*100,5) for v in obj.dimensions],camera=camera.data.type,
        resolution=[scene.render.resolution_x,scene.render.resolution_y],alpha=scene.render.film_transparent)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    result=bpy.ops.export_scene.fbx(filepath=str(out/(name+".fbx")),use_selection=True,object_types={'MESH'},
        apply_unit_scale=True,apply_scale_options="FBX_SCALE_ALL",axis_forward="-Y",axis_up="Z",
        use_mesh_modifiers=True,mesh_smooth_type="FACE",add_leaf_bones=False,bake_anim=False)
    if 'FINISHED' not in result:
        raise ValueError(result)
if len(records)!=6:
    raise ValueError("Expected exactly six cores")
with (P/"geometry.json").open("x",encoding="utf-8") as fp:
    json.dump(records,fp,indent=2)
