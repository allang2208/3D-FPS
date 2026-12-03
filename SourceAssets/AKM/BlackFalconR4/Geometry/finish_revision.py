"""Apply the photographed finish to the Blender master and its lossless GLB companion."""
import hashlib
import json
import os
import shutil
import struct
from pathlib import Path

import bpy

PROJECT = Path(__file__).resolve().parents[4]
ART = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R4"
BODY = ART / "Body"
PROFILE = ART / "Surface/finish-profile.json"
FIELDS = ("BaseColor", "NormalGL", "ORM")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_maps(entry):
    return {k: Path(entry[k]) for k in FIELDS}


def liner_uvs():
    """Map the five visible recesses continuously while giving highlights their own texture lane."""
    faces = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        selected = {i for i, m in enumerate(mesh.materials) if m and m.name == "BF_Liner"}
        if not selected:
            continue
        uv = mesh.uv_layers.active.data
        folded_tab = obj.name.startswith("R4 satin veil fold")
        for face in mesh.polygons:
            if face.material_index not in selected:
                continue
            faces += 1
            for li in face.loop_indices:
                p = obj.matrix_world @ mesh.vertices[mesh.loops[li].vertex_index].co
                u = 80. + (-100.*p.y-21.88)/.0973125
                v = 199. - (100.*p.z-1.36)/.098
                t = .025 + .047 * max(0.,min(1.,(v-164.)/14.)) if folded_tab else (v-95.)/120.
                uv[li].uv = ((u-54.)/361., 1.-t)
    if not faces:
        raise RuntimeError("No liner UV islands were found")
    return faces


def master_rebind(original, result, maps):
    bpy.ops.wm.open_mainfile(filepath=str(original))
    for name, surface in maps.items():
        mat = bpy.data.materials[name]
        loaded = {}
        for tag, path in surface.items():
            image = bpy.data.images.load(str(path), check_existing=False)
            image.name = path.stem + "_bench"
            image.colorspace_settings.name = "sRGB" if tag == "BaseColor" else "Non-Color"
            image.pack()
            loaded[tag] = image
        for node in mat.node_tree.nodes:
            if node.type == "NORMAL_MAP":
                node.inputs["Strength"].default_value = 1.0
            elif node.type == "TEX_IMAGE" and node.image:
                tag = next(k for k in FIELDS if k in node.image.name)
                node.image = loaded[tag]
    bpy.context.preferences.filepaths.save_version = 0
    count = liner_uvs()
    bpy.ops.wm.save_as_mainfile(filepath=str(result), compress=False)
    return count


def export_bound(record, folder):
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = obj.data.name = Path(record["fbx"]).stem
    triangulate = obj.modifiers.new("Game triangles","TRIANGULATE")
    triangulate.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    if len(obj.data.polygons) != record["triangles"]:
        raise RuntimeError("Appearance change altered the triangle count")
    bpy.ops.export_scene.fbx(filepath=str(folder/record["fbx"]),use_selection=True,
                             object_types={"MESH"},axis_forward="-Y",axis_up="Z",apply_unit_scale=True,
                             mesh_smooth_type="FACE",use_tspace=True,bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(folder/record["glb"]),export_format="GLB",
                              use_selection=True,export_texcoords=True,export_normals=True,
                              export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)


def glb_rebind(original, result, maps):
    data = original.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    model = json.loads(data[20:20+n])
    payload = bytearray(data[28+n:])
    def pad():
        payload.extend(b"\x00" * (-len(payload) % 4))
    for mat in model["materials"]:
        if mat["name"] not in maps:
            continue
        slots = mat["pbrMetallicRoughness"]
        refs = {"BaseColor":slots["baseColorTexture"], "NormalGL":mat["normalTexture"], "ORM":slots["metallicRoughnessTexture"]}
        for tag, ref in refs.items():
            filename = maps[mat["name"]][tag]
            image = filename.read_bytes()
            pad()
            view = len(model["bufferViews"])
            model["bufferViews"].append({"buffer":0,"byteOffset":len(payload),"byteLength":len(image)})
            payload.extend(image)
            tex = {**model["textures"][ref["index"]], "source":len(model["images"])}
            model["images"].append({"name":filename.stem, "mimeType":"image/png", "bufferView":view})
            ref["index"] = len(model["textures"])
            model["textures"].append(tex)
        refs["NormalGL"].pop("scale", None)
        mat["occlusionTexture"] = dict(refs["ORM"])
    for mat in model["materials"]:
        mat.setdefault("occlusionTexture",mat["pbrMetallicRoughness"]["metallicRoughnessTexture"].copy())
    # Remove unreferenced texture payloads from previous appearances, retaining
    # the exact vertex, normal, tangent, index and UV bytes of the source mesh.
    texture_refs = []
    for mat in model["materials"]:
        pbr = mat["pbrMetallicRoughness"]
        texture_refs.extend(v for v in (pbr.get("baseColorTexture"),pbr.get("metallicRoughnessTexture"),
                                        mat.get("occlusionTexture"),mat.get("normalTexture")) if v)
    texture_ix = sorted({v["index"] for v in texture_refs})
    tex_lookup = {old:new for new,old in enumerate(texture_ix)}
    model["textures"] = [model["textures"][old] for old in texture_ix]
    for ref in texture_refs:
        ref["index"] = tex_lookup[ref["index"]]
    image_ix = sorted({tex["source"] for tex in model["textures"]})
    image_lookup = {old:new for new,old in enumerate(image_ix)}
    model["images"] = [model["images"][old] for old in image_ix]
    for tex in model["textures"]:
        tex["source"] = image_lookup[tex["source"]]
    view_refs = [v for v in model["accessors"] if "bufferView" in v] + model["images"]
    view_ix = sorted({v["bufferView"] for v in view_refs})
    view_lookup = {old:new for new,old in enumerate(view_ix)}
    packed = bytearray()
    views = []
    for old in view_ix:
        view = model["bufferViews"][old].copy()
        start = view.get("byteOffset",0)
        packed.extend(b"\x00" * (-len(packed)%4))
        view["byteOffset"] = len(packed)
        packed.extend(payload[start:start+view["byteLength"]])
        views.append(view)
    model["bufferViews"] = views
    for ref in view_refs:
        ref["bufferView"] = view_lookup[ref["bufferView"]]
    model["buffers"][0]["byteLength"] = len(packed)
    packed.extend(b"\x00" * (-len(packed)%4))
    header = json.dumps(model, separators=(",",":")).encode()
    header += b" " * (-len(header)%4)
    result.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(header)+len(packed)) +
                       struct.pack("<I4s",len(header),b"JSON") + header +
                       struct.pack("<I4s",len(packed),b"BIN\0") + packed)


def main():
    profile = json.loads(PROFILE.read_text(encoding="utf-8-sig"))
    maps = {slot:get_maps(data) for slot,data in profile["slots"].items()}
    if set(maps) != {"BF_Coat","BF_ForeBand","BF_Liner"}:
        raise RuntimeError("Expected three R4-specific coatings")
    base = BODY / "FirstFinish"
    base.mkdir(exist_ok=True)
    first = base / "mesh.json"
    if not first.exists():
        before = json.loads((BODY/"mesh.json").read_text("utf8"))
        for key in ("master","fbx","glb"):
            src = BODY / before[key]
            if digest(src) != before["sha256"][key]:
                raise ValueError("Input mesh has changed since export")
            shutil.copy2(src, base/src.name)
        shutil.copy2(BODY/"geometry-check.json",base/"geometry-check.json")
        shutil.copy2(BODY/"mesh.json", first)
    record = json.loads(first.read_text("utf-8-sig"))
    build = BODY / "SurfaceExport"
    build.mkdir(exist_ok=True)
    record["mapped_liner_faces"] = master_rebind(base/record["master"], build/record["master"], maps)
    export_bound(record,build)
    glb_rebind(build/record["glb"], build/record["glb"],maps)
    for key in ("master","glb","fbx"):
        os.replace(build/record[key], BODY/record[key])
        record["sha256"][key] = digest(BODY/record[key])
    record["finish_revision"] = profile.get("finish_revision", profile.get("revision","bench-matched"))
    record["finish_profile"] = str(PROFILE)
    record["finish_profile_sha256"] = digest(PROFILE)
    record["geometry_source_sha256"] = record["sha256"]["fbx"]
    for filename in ("export.json","mesh.json"):
        temp = BODY / (filename + ".pending")
        temp.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
        temp.replace(BODY/filename)


if __name__ == "__main__":
    main()
