"""One-time registration of the accepted LOD0 glass UV map (not part of normal rebuilds).
Run through Python 3.11 with NumPy. A revision change requires a separate approved edition.
"""
from pathlib import Path
import hashlib
import json
import sys
import types
import numpy as np

SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_20261221")
addon = types.ModuleType("io_scene_fbx")
addon.__path__ = [r"E:\Program Files\Blender Foundation\Blender 5.1\5.1\scripts\addons_core\io_scene_fbx"]
sys.modules["io_scene_fbx"] = addon
from io_scene_fbx import parse_fbx


def layer(part):
    path = SRC / "Export" / f"SM_Potion_CalmingIncense_{part}_LODs.fbx"
    model, _ = parse_fbx.parse(str(path))
    objects = next(elem for elem in model.elems if elem.id == b"Objects")
    section = next(elem for elem in objects.elems if elem.id == b"Geometry")
    props = {}

    def collect(node):
        if node.id in {b"UV", b"UVIndex", b"PolygonVertexIndex", b"Materials"}:
            props[node.id] = np.array(node.props[0])
        for item in node.elems:
            collect(item)
    collect(section)
    manifest = json.loads((SRC / "manifest_calming_incense.json").read_bytes())
    assert manifest["parts"][part]["materials"][0] == "Glass"
    face_ids = np.flatnonzero(props[b"Materials"] == 0)
    assert list(face_ids) == list(range(504))
    poly = props[b"PolygonVertexIndex"]
    end = int(np.flatnonzero(poly < 0)[face_ids[-1]]) + 1
    poly = poly[:end]
    indices = np.where(poly < 0, ~poly, poly)
    assert end == 1992 and len(set(indices)) == 494
    uv = props[b"UV"].reshape(-1, 2)[props[b"UVIndex"][:end]]
    result = []
    for vertex in range(494):
        points = uv[indices == vertex]
        assert np.all(points == points[0]) and np.all(points[0] == points[0].astype("f4"))
        result.append(points[0].tolist())
    return result, hashlib.sha256(poly.tobytes()).hexdigest(), hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    alpha, a_indices, a_hash = layer("Shell")
    beta, b_indices, b_hash = layer("Closed")
    if alpha != beta or a_indices != b_indices:
        raise ValueError("Glass layer differs between closed and shell")
    data = dict(mesh="Bottle_Glass_L0", role="evaluated solidify + bevel UV only", mapped_vertices=len(alpha),
                polygon_sha256=a_indices, Shell=a_hash, Closed=b_hash, uv=alpha)
    with Path(__file__).with_name("glass_uv.json").open("x", encoding="utf8") as handle:
        json.dump(data, handle, separators=(",", ":"))
