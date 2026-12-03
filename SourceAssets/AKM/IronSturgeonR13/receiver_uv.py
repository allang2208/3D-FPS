"""Apply the R13 paint registration to the existing decorative shell and trim."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from receiver_layout import H, W, SIGHTS, crown_v, receiver_u, side_v


def move_sight_samples(mesh):
    for corner in mesh.uv_layers.active.data:
        u, v = corner.uv
        for (u0, u1, v0, v1), (dx, dy) in SIGHTS.values():
            if u0-1e-6 <= u <= u1+1e-6 and v0-1e-6 <= v <= v1+1e-6:
                corner.uv = (u+dx/W, v+dy/H)
                break


def project_receiver(obj):
    mesh = obj.data
    uv = mesh.uv_layers.active.data
    points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    for face in mesh.polygons:
        loops = face.loop_indices
        v = uv[loops[0]].uv.y
        # The filled cut and end faces have their own dark edge finish.
        if abs(face.normal.y) > .92:
            stations = [points[mesh.loops[i].vertex_index].y for i in loops]
            if max(stations)-min(stations) < .00025:
                continue
        # R8 packed the old transverse weave swatch in the 0.66-0.75 V lane.
        # This identifies the crown and its rolled shoulder on the two scutes,
        # including the small bevel faces beside the side-art island.
        transverse = (.65 < v < .763 and face.normal.z > .20)
        if obj.name == "Continuous rolled silhouette" and face.normal.z < -.70:
            transverse = True
        for i in loops:
            p = points[mesh.loops[i].vertex_index]
            uv[i].uv = (receiver_u(p.y), crown_v(p.x) if transverse else side_v(p.z))


def apply_receiver_uv(parts):
    for obj in parts:
        groups = {col.name[:2] for col in obj.users_collection}
        if "13" in groups:
            move_sight_samples(obj.data)
        elif groups.intersection({"01", "02", "03", "04", "05"}):
            project_receiver(obj)
