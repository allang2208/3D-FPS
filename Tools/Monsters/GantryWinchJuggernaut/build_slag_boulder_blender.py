"""Build AAA jagged volcanic molten-slag boulder (LOD0 5,120 tris uniform, LOD1 1,280 tris) for GantryWinchJuggernaut V4.

Key quality refinements:
  - Uniform icosphere topology (subdiv=5 -> 5,120 tris LOD0; subdiv=4 -> 1,280 tris LOD1) — ZERO long decimation sliver triangles!
  - Asymmetric angular volcanic basalt rock chunk (~80% dark craggy charred obsidian-iron basalt, ~20% deep carved 3D magma veins)
  - Multi-plane cleaved volcanic fracture ledges + buckled crust plates + 2 compact breached slag pockets
  - Exact analytic Vertex Color bake (`Col`, BYTE_COLOR CORNER):
      R = Deep carved 3D magma fissure core [0..1]
      G = Heated fracture rim & ember halo [0..1]
      B = Exposed cold basalt ridge / inverse cavity AO [0..1]
  - Clean Smart-UV projection for UE5 scanned basalt PBR (T_Rock_M_02_CA + T_Rock_M_02_NA) + pixel-level crack breakup
"""
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, noise

OUT_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\GantryWinchJuggernaut\Exports\VFX"
os.makedirs(OUT_DIR, exist_ok=True)
LOD0_FBX = os.path.join(OUT_DIR, "SM_GantrySlagBoulder_LOD0.fbx")
LOD1_FBX = os.path.join(OUT_DIR, "SM_GantrySlagBoulder_LOD1.fbx")
PREVIEW_PNG = os.path.join(OUT_DIR, "SM_GantrySlagBoulder_Preview.png")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def make_voronoi_sites(seed: int, count: int):
    rng = random.Random(seed)
    sites = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(count):
        y = 1.0 - (i / float(max(1, count - 1))) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        theta = golden * i + rng.uniform(-0.32, 0.32)
        v = Vector((math.cos(theta) * r, math.sin(theta) * r, y))
        v = (v + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18)))).normalized()
        weight = rng.uniform(0.92, 1.10)
        plate_h = rng.uniform(-0.035, 0.045)
        sites.append((v, weight, plate_h))
    return sites


class SlagBoulderField:
    def __init__(self):
        self.base_radius = 0.40  # ~40 cm radius (~80 cm jagged volcanic boulder diameter in UE5!)
        self.aniso = Vector((1.18, 0.93, 0.84))
        self.major_sites = make_voronoi_sites(seed=20261213, count=10)
        self.minor_sites = make_voronoi_sites(seed=9182736, count=22)
        rng = random.Random(44771)
        self.cleave_planes = []
        for _ in range(10):
            n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
            d = rng.uniform(0.76, 0.92)
            self.cleave_planes.append((n, d))
        self.slag_pockets = [
            (Vector((0.84, 0.38, 0.38)).normalized(), 0.34),
            (Vector((-0.78, -0.48, -0.36)).normalized(), 0.32),
        ]

    def _voronoi(self, dir_v: Vector, sites):
        w1 = noise.turbulence_vector(dir_v * 1.85 + Vector((3.7, -1.9, 5.2)), 3, False)
        w2 = noise.turbulence_vector(dir_v * 4.50 + Vector((-4.1, 6.3, 1.4)), 2, False)
        q = (dir_v + w1 * 0.19 + w2 * 0.048).normalized()
        d1 = 1e9
        d2 = 1e9
        best_h = 0.0
        for sv, sw, ph in sites:
            dist = (q - sv).length * sw
            if dist < d1:
                d2 = d1
                d1 = dist
                best_h = ph
            elif dist < d2:
                d2 = dist
        return (d2 - d1), best_h

    def evaluate(self, dir_v: Vector):
        d = dir_v.normalized()
        n_macro = noise.noise(d * 1.35 + Vector((1.3, 4.7, -2.1)))
        n_med = noise.noise(d * 3.00 + Vector((-2.4, 1.1, 3.9)))
        n_ridge = 1.0 - abs(noise.noise(d * 2.40 + Vector((2.1, -3.7, 1.5))))
        n_fine = noise.noise(d * 6.5 + Vector((5.5, -3.2, 2.7)))

        r_mult = 1.0 + n_macro * 0.15 + n_med * 0.052 + (n_ridge * n_ridge - 0.4) * 0.068 + n_fine * 0.015
        p_unit = Vector((d.x * self.aniso.x, d.y * self.aniso.y, d.z * self.aniso.z)) * r_mult

        # Cleaved planar volcanic basalt faces with natural fractured stone ledges
        facet_edge = 0.0
        for pn, pd in self.cleave_planes:
            proj = p_unit.dot(pn)
            if proj > pd:
                excess = proj - pd
                p_unit -= pn * (excess * (0.78 + 0.08 * n_fine))
                facet_edge = max(facet_edge, smoothstep(0.0, 0.05, excess) * (1.0 - smoothstep(0.05, 0.18, excess)))

        maj_gap, plate_h = self._voronoi(d, self.major_sites)
        min_gap, _ = self._voronoi(d, self.minor_sites)

        # Gate fissures so ~78% of boulder is solid dark volcanic basalt and ~22% is deep glowing magma cracks!
        gate_n = noise.noise(d * 1.80 + Vector((8.2, -5.4, 2.1))) * 0.5 + 0.5
        maj_open = smoothstep(0.22, 0.64, gate_n + 0.18)
        min_open = smoothstep(0.42, 0.80, gate_n + 0.06)

        # Smooth cavity heat envelope (wider than 1 vertex edge so zero zigzag; UE5 pixel shader carves sub-mm lava veins inside!)
        maj_core = (1.0 - smoothstep(0.025, 0.145, maj_gap)) * maj_open
        maj_wall = (1.0 - smoothstep(0.080, 0.240, maj_gap)) * maj_open
        min_core = (1.0 - smoothstep(0.020, 0.095, min_gap)) * min_open * 0.65
        min_wall = (1.0 - smoothstep(0.055, 0.165, min_gap)) * min_open * 0.45

        pocket_core = 0.0
        pocket_wall = 0.0
        for pdir, prad in self.slag_pockets:
            ang_d = (d - pdir).length + n_med * 0.12 + n_fine * 0.035
            pc = 1.0 - smoothstep(prad * 0.28, prad * 0.72, ang_d)
            pw = 1.0 - smoothstep(prad * 0.52, prad * 1.05, ang_d)
            pocket_core = max(pocket_core, pc)
            pocket_wall = max(pocket_wall, pw)

        crevice = max(maj_core, min_core, pocket_core * 0.90)
        rim = max(maj_wall, min_wall, pocket_wall * 0.85)

        crust_mask = 1.0 - rim * 0.85
        lip_bump = max(0.0, rim - crevice) * 0.038
        carve = maj_core * 0.135 + min_core * 0.062 + pocket_core * 0.105
        radial = p_unit.normalized()
        final_p = (p_unit + radial * (plate_h * crust_mask + lip_bump - carve)) * self.base_radius

        ridge_ao = max(0.0, min(1.0, 0.48 + n_ridge * 0.34 + facet_edge * 0.30 + plate_h * 2.2 - crevice * 0.85))
        return final_p, max(0.0, min(1.0, crevice)), max(0.0, min(1.0, rim)), ridge_ao


def bake_vertex_colors(mesh, field: SlagBoulderField):
    while len(mesh.color_attributes) > 0:
        mesh.color_attributes.remove(mesh.color_attributes[0])
    col_attr = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    mesh.color_attributes.active_color = col_attr
    mesh.color_attributes.render_color_index = 0

    r_vals = []
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            co = mesh.vertices[vi].co
            _, r, g, b = field.evaluate(co.normalized())
            col_attr.data[li].color = (r, g, b, 1.0)
            r_vals.append(r)
    hot_pct = 100.0 * sum(1 for x in r_vals if x > 0.25) / max(1, len(r_vals))
    return min(r_vals), max(r_vals), sum(r_vals) / max(1, len(r_vals)), hot_pct


def build_uniform_boulder(field: SlagBoulderField, name: str, subdivisions: int):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()
    # Uniform icosphere: subdiv=5 -> 5,120 tris (LOD0), subdiv=4 -> 1,280 tris (LOD1). Zero decimation slivers!
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
    for v in bm.verts:
        pos, _, _, _ = field.evaluate(v.co)
        v.co = pos
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # 1 gentle relax pass keeps basalt fracture lips natural and eliminates micro-creases
    sm = obj.modifiers.new(name="MicroRelax", type='SMOOTH')
    sm.factor = 0.24
    sm.iterations = 1
    bpy.ops.object.modifier_apply(modifier=sm.name)

    for poly in mesh.polygons:
        poly.use_smooth = True

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')

    stats = bake_vertex_colors(mesh, field)

    # Preview PBR shader with pixel-level procedural basalt noise breaking up vertex-color edges (mirrors UE5 shader!)
    mat = bpy.data.materials.new("M_GantrySlagBoulder")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    sep = nt.nodes.new("ShaderNodeSeparateColor")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    n_tex = nt.nodes.new("ShaderNodeTexNoise")
    n_tex.inputs["Scale"].default_value = 14.0
    n_tex.inputs["Detail"].default_value = 8.0
    n_tex.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex_coord.outputs["Object"], n_tex.inputs["Vector"])

    # Pixel-level crevice breakup: R + (noise - 0.5) * 0.35
    sub_n = nt.nodes.new("ShaderNodeMath")
    sub_n.operation = 'SUBTRACT'
    sub_n.inputs[1].default_value = 0.5
    nt.links.new(n_tex.outputs["Fac"], sub_n.inputs[0])

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = 'MULTIPLY'
    mul_n.inputs[1].default_value = 0.36
    nt.links.new(sub_n.outputs["Value"], mul_n.inputs[0])

    add_c = nt.nodes.new("ShaderNodeMath")
    add_c.operation = 'ADD'
    add_c.use_clamp = True
    nt.links.new(sep.outputs["Red"], add_c.inputs[0])
    nt.links.new(mul_n.outputs["Value"], add_c.inputs[1])

    # Crisp bump from high-freq basalt rock noise
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.015
    nt.links.new(n_tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = ramp.color_ramp.elements.new(0.48)
    e1.color = (0.68, 0.045, 0.004, 1.0)
    e2 = ramp.color_ramp.elements.new(0.76)
    e2.color = (1.0, 0.28, 0.015, 1.0)
    ramp.color_ramp.elements[1].position = 0.96
    ramp.color_ramp.elements[1].color = (1.0, 0.78, 0.22, 1.0)

    bsdf.inputs["Base Color"].default_value = (0.055, 0.048, 0.044, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    bsdf.inputs["Metallic"].default_value = 0.24
    nt.links.new(vcol.outputs["Color"], sep.inputs["Color"])
    nt.links.new(add_c.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])

    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 2.0
    nt.links.new(add_c.outputs["Value"], pw.inputs[0])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 5.5
    nt.links.new(pw.outputs["Value"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj, stats


def export_fbx(obj, filepath: str):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
        use_mesh_modifiers=True,
        colors_type='SRGB',
        path_mode='AUTO',
        bake_anim=False,
    )


def render_preview(obj, out_png: str):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 540
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.052, 0.068, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    obj.location = Vector((-0.88, 0.0, 0.0))
    for loc, rot in [
        (Vector((0.0, 0.0, 0.0)), (math.radians(22), math.radians(125), math.radians(18))),
        (Vector((0.88, 0.0, 0.0)), (math.radians(-48), math.radians(235), math.radians(-26))),
    ]:
        c = obj.copy()
        c.data = obj.data
        c.location = loc
        c.rotation_euler = rot
        bpy.context.collection.objects.link(c)

    for name, loc, energy, color in [
        ("KeyLight", (1.8, -2.5, 2.2), 160.0, (1.0, 0.94, 0.86)),
        ("RimLight", (-2.0, 2.0, 1.6), 190.0, (0.58, 0.76, 1.0)),
        ("WarmBounce", (0.0, -0.8, -1.5), 80.0, (1.0, 0.36, 0.08)),
    ]:
        ldata = bpy.data.lights.new(name, type='AREA')
        ldata.energy = energy
        ldata.color = color
        ldata.size = 1.8
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        lobj.rotation_euler = (Vector((0.0, 0.0, 0.0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(lobj)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 52.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    cam_obj.location = Vector((0.0, -3.15, 0.42))
    cam_obj.rotation_euler = (Vector((0.0, 0.0, 0.0)) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


def main():
    clear_scene()
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0
    field = SlagBoulderField()

    lod0, st0 = build_uniform_boulder(field, "SM_GantrySlagBoulder", subdivisions=5)
    tris0 = sum(len(p.vertices) - 2 for p in lod0.data.polygons)
    bb0 = [Vector(c) for c in lod0.bound_box]
    size0 = Vector((
        max(v.x for v in bb0) - min(v.x for v in bb0),
        max(v.y for v in bb0) - min(v.y for v in bb0),
        max(v.z for v in bb0) - min(v.z for v in bb0),
    ))
    export_fbx(lod0, LOD0_FBX)

    lod1, st1 = build_uniform_boulder(field, "SM_GantrySlagBoulder_LOD1", subdivisions=4)
    tris1 = sum(len(p.vertices) - 2 for p in lod1.data.polygons)
    export_fbx(lod1, LOD1_FBX)

    bpy.data.objects.remove(lod1, do_unlink=True)
    render_preview(lod0, PREVIEW_PNG)

    print(
        f"SLAG_BOULDER_V3_BUILT LOD0_TRIS={tris0} LOD1_TRIS={tris1} "
        f"SIZE_CM=({size0.x*100:.1f},{size0.y*100:.1f},{size0.z*100:.1f}) "
        f"VCOL0=min:{st0[0]:.2f}/max:{st0[1]:.2f}/mean:{st0[2]:.2f}/hot:{st0[3]:.1f}% "
        f"VCOL1=hot:{st1[3]:.1f}%"
    )


if __name__ == "__main__":
    main()
