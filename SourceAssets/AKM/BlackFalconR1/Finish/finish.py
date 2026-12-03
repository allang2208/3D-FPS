"""Carry the packed Blender master and expose the shared ORM occlusion channel in glTF."""
from pathlib import Path
import json
import struct


PROJECT = Path(__file__).resolve().parents[4]
ART = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1"


def finish():
    output = ART / "Finished"
    output.mkdir(exist_ok=True)
    model = json.loads((ART / "Models/mesh.json").read_text(encoding="utf8"))
    surface = json.loads((ART / "Surface/surface.json").read_text(encoding="utf8"))
    source = ART / "Models" / model["glb"]
    packed = source.read_bytes()
    json_size, chunk = struct.unpack_from("<I4s", packed, 12)
    if chunk != b"JSON":
        raise ValueError("The authoring GLB has no JSON chunk")
    data = json.loads(packed[20:20 + json_size])
    tail = packed[20 + json_size:]
    changed = False
    for material in data["materials"]:
        maps = surface["sets"][material["name"]]
        pbr = material["pbrMetallicRoughness"]
        for role, tex in (("BaseColor", pbr["baseColorTexture"]),
                          ("NormalGL", material["normalTexture"]),
                          ("ORM", pbr["metallicRoughnessTexture"])):
            texture = data["textures"][tex["index"]]
            image = data["images"][texture["source"]]
            view = data["bufferViews"][image["bufferView"]]
            start = 8 + view.get("byteOffset", 0)
            if tail[start:start + view["byteLength"]] != (ART / "Surface" / maps[role]).read_bytes():
                raise ValueError(f"The packed {material['name']} {role} image differs from the game texture")
        occlusion = pbr["metallicRoughnessTexture"].copy()
        if material.get("occlusionTexture") != occlusion:
            material["occlusionTexture"] = occlusion
            changed = True
    deliverable = source
    if changed:
        encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf8")
        encoded += b" " * (-len(encoded) % 4)
        header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(encoded) + len(tail), len(encoded), b"JSON")
        deliverable = output / "AKM_BlackFalcon_PBR.glb"
        deliverable.write_bytes(header + encoded + tail)
    receipt = {
        "master": str(ART / "Models" / model["master"]),
        "glb": str(deliverable),
        "authored_glb": str(source),
        "surface_manifest": str(ART / "Surface/surface.json"),
        "textures_embedded": len(data["images"]),
        "glb_occlusion_from_shared_orm": True,
        "geometry_source": "Original authoring mesh and tangents",
    }
    (output / "source.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    finish()
