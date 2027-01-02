"""Cold-open only isolated copies after the authors have exited. No image reloads."""
from pathlib import Path
import hashlib
import json
import sys

import bpy
import numpy as np


def array_id(seq, property_name, count=1, dtype='<i4'):
    data = np.empty(len(seq) * count, dtype=dtype)
    seq.foreach_get(property_name, data)
    return hashlib.sha256(data.tobytes()).hexdigest()


def ordered_rivets(me):
    # BMesh can enumerate generated rivet faces in a different order. Preserve
    # winding, face attributes and UV at each indexed corner before sorting.
    faces = []
    for polygon in me.polygons:
        corners = [(me.loops[i].vertex_index, tuple(tuple(layer.data[i].uv)
                    for layer in me.uv_layers)) for i in polygon.loop_indices]
        i = corners.index(min(corners))
        faces.append((corners[i:]+corners[:i], polygon.material_index, polygon.use_smooth))
    return hashlib.sha256(repr(sorted(faces)).encode()).hexdigest()


def object_shape(o):
    data = dict(name=o.name, type=o.type, matrix=[list(row) for row in o.matrix_world],
                part=o.get('part'), modifiers=[(m.name,m.type) for m in o.modifiers])
    if o.type == 'MESH':
        me = o.data
        data.update(
            size=[len(me.vertices), len(me.loops), len(me.polygons)],
            vertices=array_id(me.vertices, 'co', 3, '<f4'),
            edges=array_id(me.edges, 'vertices', 2),
            corners=array_id(me.loops, 'vertex_index'),
            faces=array_id(me.polygons, 'loop_start'),
            slots=array_id(me.polygons, 'material_index'),
            smooth=array_id(me.polygons, 'use_smooth', 1, '?'),
            materials=[m.name for m in me.materials],
            uvs={layer.name:array_id(layer.data, 'uv', 2, '<f4') for layer in me.uv_layers},
            bevel=[(m.width, m.limit_method, m.angle_limit, m.segments) for m in o.modifiers if m.type=='BEVEL'])
        if 'Rivets' in o.name:
            data['indexedFaceUV'] = ordered_rivets(me)
            edges = sorted(tuple(sorted(e.vertices)) for e in me.edges)
            data['unorderedEdgePairs'] = hashlib.sha256(repr(edges).encode()).hexdigest()
    return data


def inspect(p):
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False, use_scripts=False)
    if bpy.data.libraries:
        raise RuntimeError('Unexpected linked library in '+str(p))
    result = dict(units=bpy.context.scene.unit_settings.scale_length,
                  collections={c.name:[object_shape(o) for o in c.objects] for c in bpy.data.collections},
                  images={}, materials={})
    for image in bpy.data.images:
        if image.source == 'FILE':
            result['images'][image.name] = dict(
                file=Path(image.filepath).name, colorspace=image.colorspace_settings.name,
                packed=hashlib.sha256(image.packed_file.data).hexdigest() if image.packed_file else None)
            if not image.packed_file:
                dest = bpy.path.abspath(image.filepath)
                if p.parent.name == 'V2' and not Path(dest).resolve().is_relative_to(p.parent.resolve()):
                    raise RuntimeError('A working master references an external texture: '+dest)
    for m in bpy.data.materials:
        nt = m.node_tree
        if not nt:
            continue
        result['materials'][m.name] = [
            dict(node_type=n.bl_idname, image=n.image.name if getattr(n, 'image', None) else None,
                 parameters={v.name:str(tuple(v.default_value) if hasattr(v.default_value,'__len__') else v.default_value)
                             for v in n.inputs if hasattr(v,'default_value') and not v.is_linked})
            for n in nt.nodes]
    return result


if __name__ == '__main__':
    root=Path.cwd().resolve()
    if root.parent.name != 'PotGeo-01a2cd38':
        raise RuntimeError('Call BODY/rebuild.py')
    details={}
    for side in ['V1', 'V2', 'ref1', 'ref2']:
        details[side]={p.name:inspect(p) for p in sorted((root/side).glob('*.blend'))}
    with (root/'profiles.json').open('x', encoding='utf8') as out:
        json.dump(details, out, ensure_ascii=False, indent=2)
