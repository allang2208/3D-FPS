"""Finish the recessed cosmetic surfaces of the existing game mesh."""
from math import exp
from pathlib import Path
import importlib.util
import json

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
ART=(PROJECT/"Content").resolve().parent/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
BODY=ART/"R3/Body"
OUT=ART/"R3/PocketFinish"
NAME="SM_AKM_BlackFalcon_Exterior"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relief(obj,floor,index,sign):
    """A slight irregularity of the opaque game liner, confined within its floor."""
    source=obj.data
    verts=[source.vertices[i].co.copy() for i in floor.vertices]
    cy,cz=floor.center.y,floor.center.z
    wy=max(v.y for v in verts)-min(v.y for v in verts)
    wz=max(v.z for v in verts)-min(v.z for v in verts)
    # Two soft, asymmetrical local ridges sit flush along their boundary.
    points=[]; faces=[]
    for j in range(9):
        vz=(j/8-.5)*.91
        for i in range(9):
            uy=(i/8-.5)*.49+(.16 if index==0 else -.19)
            y,z=cy+uy*wy,cz+vz*wz
            n=floor.normal
            x=floor.center.x-(n.y*(y-cy)+n.z*(z-cz))/n.x
            center=(.11+.23*vz+.18*vz*vz if index==0 else -.21-.13*vz)
            fade=min(i,8-i,j,8-j,2)*.5
            depth=wz*(.132 if index==0 else .09)*exp(-((uy-center)/.072)**2)*fade-.000024
            points.append((x+depth*sign,y,z))
    for j in range(8):
        for i in range(8):
            k=j*9+i
            q=(k,k+1,k+10,k+9)
            faces.append(q if sign>0 else tuple(reversed(q)))
    m=bpy.data.meshes.new("Liner relief");m.from_pydata(points,[],faces);m.update()
    m.materials.append(bpy.data.materials["BF_Polymer"])
    part=bpy.data.objects.new(f"Liner relief {sign} / {index+1}",m)
    obj.users_collection[0].objects.link(part)
    uv=m.uv_layers.new(name="FinishUV")
    for poly in m.polygons:
        poly.use_smooth=True
        for li in poly.loop_indices:
            p=m.vertices[m.loops[li].vertex_index].co
            uv.data[li].uv=(p.y*10.,p.z*10.)


def finish():
    OUT.mkdir(parents=True,exist_ok=True)
    author=read(BODY/"mesh.json")
    layout=read(BODY/"reference-landmarks.json")
    mapping=author["photo_mapping"]
    def at(co):
        return (mapping["horizontal_origin"]+(-co.y*100-author["fore_art_frame"][0])/mapping["horizontal_scale"],
                mapping["vertical_origin"]-(co.z*100-mapping["vertical_offset"])/mapping["vertical_scale"])
    bpy.ops.wm.open_mainfile(filepath=str(BODY/author["master"]))
    detail={}
    for obj in list(bpy.context.scene.objects):
        main=obj.name.startswith("R3 central pierced flank")
        lower=obj.name.startswith("R3 lower chamfer with five")
        if not (main or lower):continue
        sign=1 if obj.name.endswith("right") else -1
        rects=layout["main_windows" if main else "lower_slits"]
        m=obj.data
        pigment=m.materials.find("BF_Polymer")
        loop_normals=[item.vector.copy() for item in m.corner_normals]
        changed=0;walls=0;floors={}
        for f in m.polygons:
            u,v=at(f.center)
            idx=next((i for i,(l,t,r,b) in enumerate(rects) if l-.02<=u<=r+.02 and t-.02<=v<=b+.02),None)
            if idx is None:continue
            if len(f.vertices)>4 and m.materials[f.material_index].name=="BF_Polymer":
                floors[idx]=f
                continue
            if len(f.vertices)!=4:continue
            surface=m.materials[f.material_index].name
            if surface=="BF_Steel":
                f.material_index=pigment
                walls+=1
            face=Vector((sign,0,-.38 if lower else 0)).normalized()
            blend={"BF_Coat":.24,"BF_Steel":.73,"BF_Polymer":.61}[surface]
            # A narrow outer bevel retains a highlight. Inside the recess, a
            # face-weighted shading normal removes the long grazing white stripe.
            f.use_smooth=True
            for li in f.loop_indices:
                loop_normals[li]=loop_normals[li].lerp(face,blend).normalized()
            changed+=1
        m.normals_split_custom_set(loop_normals);m.update()
        if len(floors)!=5 or walls==0:raise ValueError((obj.name,len(floors),walls))
        if main:
            for idx in (0,4):relief(obj,floors[idx],idx,sign)
        detail[obj.name]={"soft_return_faces":changed,"matte_inner_faces":walls,"floors":len(floors)}
    if len(detail)!=4:raise ValueError(detail)
    bpy.context.preferences.filepaths.save_version=0
    parts=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
    master=OUT/"AKM_BlackFalcon_R3_PocketFinish_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master))
    bpy.ops.object.join()
    o=bpy.context.view_layer.objects.active;o.name=o.data.name=NAME
    tri=o.modifiers.new("Game triangles","TRIANGULATE");tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(NAME+".fbx")),use_selection=True,object_types={"MESH"},
        axis_forward="-Y",axis_up="Z",apply_unit_scale=True,mesh_smooth_type="FACE",use_tspace=True,bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT/(NAME+".glb")),export_format="GLB",use_selection=True,
        export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    spec=importlib.util.spec_from_file_location("r2_occlusion",HERE.parents[1]/"BlackFalconR2/Body/material_study.py")
    occlusion=importlib.util.module_from_spec(spec);spec.loader.exec_module(occlusion)
    occlusion.OUT=OUT;occlusion.bind_occlusion()
    author.update(master=master.name,source=str(master),triangles=len(o.data.polygons),editable_parts=len(parts),surface_refinement=detail)
    (OUT/"mesh.json").write_text(json.dumps(author,ensure_ascii=False,indent=2),encoding="utf8")


if __name__=="__main__":finish()
