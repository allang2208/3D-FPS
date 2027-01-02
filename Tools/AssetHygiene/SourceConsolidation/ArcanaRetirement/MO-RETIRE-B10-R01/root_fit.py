"""Neck vine rest offsets in cm, separated from the procedural coffer, tongue and chain."""
from pathlib import Path
import gzip
import json


def apply_fit(mesh, start, lod):
    data = json.loads(gzip.decompress(Path(__file__).with_name("root_offsets.json.gz").read_bytes()))
    fit = data["lod"][str(lod)]
    if data["space"] != "rest-local" or len(mesh.data.vertices) - start != fit["count"]:
        raise ValueError("Neck-vine topology changed. Re-author this LOD before using its fit.")
    groups = mesh.vertex_groups
    for point, (move, changes) in fit["offsets"].items():
        local = int(point)
        if not 0 <= local < fit["count"]:
            raise IndexError(local)
        vertex = mesh.data.vertices[start + local]
        vertex.co = tuple(a + b for a, b in zip(vertex.co, move))
        weights = {groups[g.group].name: g.weight for g in vertex.groups}
        for bone, offset in changes.items():
            value = weights[bone] + offset
            if not 0 < value <= 1:
                raise ValueError((point, bone, value))
            groups[bone].add([vertex.index], value, 'REPLACE')
    mesh.data.update()
