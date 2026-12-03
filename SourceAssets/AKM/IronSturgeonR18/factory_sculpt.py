"""Fit the decorative stock scarf to the R17 artwork and the original factory wood."""
from bisect import bisect_right
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
R17 = runpy.run_path(str(HERE.parent / "IronSturgeonR17/factory_sculpt.py"))
STEM, WOOD, LAYER = (R17[key] for key in ("STEM", "WOOD_SLOT", "LAYER_SLOT"))
read, ease, mix, surface = (R17[key] for key in ("read", "ease", "mix", "surface"))
# Positions are in the existing FBX's Blender frame, in metres.
SEAM = .06890
WOOD_LIP = .0830
WOOD_FULL = .08555
WOOD_CENTER = .027
# Each half progresses from crown centre to sole centre. Caller walks the
# second half backwards when winding the circumference.
SUBDIVISIONS = (8, 4, 3, 5, 2, 1, 1, 3, 3, 8, 8)
FINISHES = ("carbon", "carbon", "carbon", "carbon", "carbon", "shadow",
            "copper", "wine", "wine", "lower", "lower")
POSITIVE = (1,2,3,4,5,6,7,8,9,10)
NEGATIVE = (0,19,18,17,16,15,14,13,12,11)


def lerp(a, b, f):
    return a + (b - a) * f


def angle(point, side, cx, cz):
    return math.atan2(point.z - cz, max(0., side * (point.x - cx)))


class IncomingCollar:
    """Read the two traced wine faces per side and the actual collar drawing."""
    def __init__(self, obj, to_stock):
        xf = to_stock @ obj.matrix_world
        points = [xf @ v.co for v in obj.data.vertices]
        rings = {}
        for index, p in enumerate(points):
            rings.setdefault(round(p.y, 7), []).append(index)
        self.ys = sorted(rings)
        self.rings = {}
        self.wine = {}
        self.tree = surface(obj, xf)
        uv = obj.data.uv_layers.active.data
        # R16 dress_collar projects garnet into the lateral red field. Trace
        # painted faces themselves, so the two sides keep their own boundaries.
        wine_vertices = set()
        for poly in obj.data.polygons:
            mat = obj.data.materials[poly.material_index]
            if mat.name != LAYER:
                continue
            bary = sum((uv[i].uv for i in poly.loop_indices), Vector((0., 0.))) / len(poly.loop_indices)
            if .54 < bary.x < .66 and .57 < bary.y < .68:
                wine_vertices.update(poly.vertices)
        for y in self.ys:
            ids = rings[y]
            roof_mid = (points[ids[0]] + points[ids[1]]) * .5
            sole_mid = (points[ids[10]] + points[ids[11]]) * .5
            for side, layout in ((1, POSITIVE), (-1, NEGATIVE)):
                lateral = [ids[i] for i in layout]
                marks = [i for i in lateral if i in wine_vertices]
                if marks != lateral[6:9]:
                    raise ValueError(f"Unrecognized wine boundaries on side {side} at {y}")
                self.rings[y, side] = [roof_mid, *[points[i] for i in lateral], sole_mid]
                self.wine[y, side] = [points[i] for i in marks]
        self.cx = self.rings[self.ys[0], 1][0].x
        self.xf = xf
        self.donor_front = (xf.inverted() @ points[rings[self.ys[0]][0]]).y
        self.donor_top = (xf.inverted() @ points[rings[self.ys[0]][0]]).z

    def bracket(self, y):
        i = min(len(self.ys)-2, max(0, bisect_right(self.ys, y) - 1))
        return self.ys[i], self.ys[i+1]

    def half(self, y, side):
        lo, hi = self.bracket(y)
        t = min(1., max(0., (y-lo)/(hi-lo)))
        return [a.lerp(b, t) for a, b in zip(self.rings[lo,side], self.rings[hi,side], strict=True)]

    def slopes(self, side):
        lo, hi = self.bracket(SEAM)
        return [(b.z-a.z)/(hi-lo) for a,b in zip(self.wine[lo,side], self.wine[hi,side], strict=True)]

    def registered_heights(self, y, side):
        marks = self.half(SEAM, side)[7:10]
        slopes = self.slopes(side)
        raw = [mark.z + (y-SEAM)*slope for mark,slope in zip(marks, slopes, strict=True)]
        # The incoming edges share their side's rise through the scarf. Only
        # after reaching wood does the stripe turn with the grain and taper.
        fade = ease(WOOD_LIP, .102, y)
        mid = .03515 - .115*(y-.102)
        far = (mid+.00172, mid+.00012, mid-.00172)
        return [mix(a,b,fade) for a,b in zip(raw,far,strict=True)]

    def uv(self, finish, p, side, k, extra):
        donor = self.xf.inverted() @ p
        along = donor.y - self.donor_front
        drop = self.donor_top - donor.z
        if finish == "wine":
            return (1208 + along*2600)/2172, 1-(426 + drop*1070 - 240)/543
        if finish == "carbon":
            # Continue the actual R16 lateral tow chart on each cheek. Unroll
            # the roof in the transverse direction for a usable crown tangent.
            crown = max(0., 1.-k/2)
            transverse = max(0., .0135-abs(p.x-self.cx))
            py = 285 + drop*2760 + side*crown*transverse*1160
            return (1745+along*2760)/2172, 1-(py-240)/543
        if finish == "copper":
            return .39 + .10*along/.057, .158+.020*(k-6)
        # The small dark crease and satin underside use the R16 graphite strip.
        return .408+along*2.07, .080 + .022*extra + side*(p.x-self.cx)*.18 + drop*.32


def outer(tree, center, direction):
    hit = tree.ray_cast(center + .11*direction, -direction, .11)[0]
    return hit


def horizontal(tree, cx, y, z, side):
    return outer(tree, Vector((cx, y, z)), Vector((side, 0., 0.)))


def sample_half(half, k):
    lo = min(10, int(k))
    return half[lo].lerp(half[lo+1], k-lo)


def point_at(collar, stock, side, k, y, last, front):
    half = collar.half(y, side)
    cx = collar.cx
    original = sample_half(half, k)
    # Half-forms are indexed by real collar corners. The copper and wine
    # boundaries are described in Z, independent of stock width or vertex angle.
    source_z = (half[0].z+half[-1].z)*.5
    band = collar.registered_heights(y, side)
    lip_fade = mix(1., .42, ease(WOOD_LIP, .102, y))
    seam_heights = [band[0]+(half[i].z-half[7].z)*lip_fade for i in (5,6)] + band
    wy = max(WOOD_FULL, y)
    mid_wood = Vector((cx, wy, WOOD_CENTER))
    if 5 <= k <= 9:
        j = min(3, int(k)-5)
        target_z = mix(seam_heights[j], seam_heights[j+1], k-5-j)
        wood = horizontal(stock, cx, wy, target_z, side)
        original.z = target_z
    else:
        upper = k < 5
        boundary = 5 if upper else 9
        target_z = seam_heights[0 if upper else -1]
        wood_rail = horizontal(stock, cx, wy, target_z, side)
        end_angle = math.pi/2 if upper else -math.pi/2
        sa = angle(half[boundary], side, cx, source_z)
        frac = (angle(original, side, cx, source_z)-sa)/(end_angle-sa)
        wa = angle(wood_rail, side, cx, WOOD_CENTER)
        theta = mix(wa, end_angle, frac)
        ray = Vector((side*math.cos(theta), 0., math.sin(theta)))
        wood = outer(stock, mid_wood, ray)
        terminal = half[0 if upper else -1].z
        influence = (terminal-original.z)/(terminal-half[boundary].z)
        original.z += (target_z-half[boundary].z)*influence
    if wood is None:
        raise ValueError(f"Wood contour missing at side {side}, station {wy}, rail {k}")
    # Whole perimeter expands into the wood nose. The top scarf folds before
    # the original black strap. The lower scarf begins earlier for a soft sole.
    form = ease(front, WOOD_LIP+.00065, y)
    p = original.lerp(wood, form)
    p.y = y
    inset = lerp(-.00025, 0., ease(front-.00130, front, y))
    land = ease(front, front+.00135, y)
    tail = ease(last-.00135, last, y)
    relief = .000115 if k <= 5 else .000035
    if 7 <= k <= 9:
        relief = .000135*(1.-abs(k-8))
    clearance = land*(.000105+relief) + inset
    clearance = mix(clearance, -.00036, tail)
    # The exposed component is constrained against BOTH real meshes, also
    # where the first stock polygons appear between successive collar rings.
    if 5 <= k <= 9:
        ray = Vector((float(side),0.,0.))
        center = Vector((cx, y, p.z))
    else:
        center = Vector((cx, y, mix(source_z, WOOD_CENTER, form)))
        ray = (p-center).normalized()
    limit = (p-center).dot(ray)
    if y >= front:
        if y < collar.ys[-1]:
            hit = outer(collar.tree, center, ray)
            if hit is not None:
                limit = max(limit, (hit-center).dot(ray))
        if y >= WOOD_LIP-.00050:
            hit = outer(stock, center, ray)
            if hit is not None:
                limit = max(limit, (hit-center).dot(ray))
    return center + (limit+clearance)*ray


def ring_samples():
    half = [i+j/n for i,n in enumerate(SUBDIVISIONS) for j in range(n)] + [11.]
    # Counter-clockwise in the XZ plane: crown -> left -> sole -> right.
    path = [(-1, k) for k in half] + [(1,k) for k in reversed(half[1:-1])]
    return path


def endpoints(collar, side, k):
    half = collar.half(SEAM, side)
    part = sample_half(half,k)
    a = angle(part, side, collar.cx, (half[0].z+half[-1].z)*.5)
    front = SEAM-.0045*ease(9.,11.,k)
    # Side leaves lie along the wood; the crown ends ahead of its metal strap.
    side_tip = math.cos(a)**2.9 * math.exp(-((a-.09)/1.15)**2)
    rear = .09035+.01375*side_tip
    return front, rear


def new_scarf(wood, collar, stock_tree, layer):
    samples = ring_samples()
    # An explicit y=front row puts the visible crossing on the sampled red
    # edges. Actual source ring stations are retained by the collar evaluator.
    stations = ([("front",d) for d in (-.00130,-.00062,0.,.00062,.00135)] +
                [("common",y) for y in (.0710,.07225,.07370,.0750,.07617,.0777,.0792,
                                          .0804,.0815,.08225,.08265,.0830,.08335,.0837,
                                          .0841,.0846,.0851,.08555,.0862,.0870)] +
                [("tail",t) for t in (.10,.23,.38,.53,.68,.80,.89)] +
                [("edge",d) for d in (-.00070,-.00035,0.)])
    verts = []
    for mode, param in stations:
        for side, k in samples:
            front, rear = endpoints(collar, side, k)
            if mode=="front":
                y = front+param
            elif mode=="common":
                y = param
            elif mode=="tail":
                y = mix(.087, rear-.00090, param)
            else:
                y = rear+param
            p = point_at(collar, stock_tree, side, k, y, rear, front)
            verts.append(p)
    faces, charts = [], []
    n = len(samples)
    for row in range(len(stations)-1):
        for j,(side,k0) in enumerate(samples):
            j1 = (j+1)%n
            side1, k1 = samples[j1]
            side = side1 if k0 in (0.,11.) else side
            finish = FINISHES[min(10,int((k0+k1)*.5))]
            a, b = row*n, (row+1)*n
            face = (a+j,b+j,b+j1,a+j1)
            faces.append(face)
            charts.append([collar.uv(finish,verts[vi],side,k,k/11)
                           for vi,k in zip(face,(k0,k0,k1,k1),strict=True)])
    mesh = bpy.data.meshes.new("Factory wood | registered bilateral carbon scarf")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(layer)
    mesh.update()
    uv = mesh.uv_layers.new(name=wood.data.uv_layers.active.name)
    for poly, coords in zip(mesh.polygons, charts, strict=True):
        poly.use_smooth = True
        for loop, pair in zip(poly.loop_indices, coords, strict=True):
            uv.data[loop].uv = pair
    obj = bpy.data.objects.new(mesh.name,mesh)
    bpy.context.collection.objects.link(obj)
    # Capture the two generated seam vertices and the first strip segment
    # directly from this build. Measurements describe authoring geometry.
    result = {}
    for side, name in ((-1,"left"),(1,"right")):
        lo, hi = collar.bracket(SEAM)
        info = {"incoming_rings_y_mm":[lo*1000, hi*1000],"y_mm":SEAM*1000}
        incoming = collar.half(SEAM,side)
        for which,k in (("upper",7),("lower",9)):
            j = samples.index((side,float(k)))
            v, aft = verts[2*n+j], verts[3*n+j]
            si = 0 if k==7 else 2
            info[which] = dict(collar_xyz_mm=[round(q*1000,5) for q in incoming[k]],
                               scarf_xyz_mm=[round(q*1000,5) for q in v],
                               collar_dz_dy=round(collar.slopes(side)[si],6),
                               scarf_dz_dy=round((aft.z-v.z)/(aft.y-v.y),6))
        info["collar_width_z_mm"] = round(1000*(incoming[7].z-incoming[9].z),5)
        info["scarf_width_z_mm"] = round(info["upper"]["scarf_xyz_mm"][2]-info["lower"]["scarf_xyz_mm"][2],5)
        result[name] = info
    return obj, result


def author(archive,batch,output):
    output.mkdir(parents=True, exist_ok=True)
    old = archive/"R15_InlineMounts"
    r17 = archive/"R17_ReferenceFinishInline"
    master = r17/"AKM_RedRidge_R17_Master.blend"
    fit = read(r17/"FactoryStock/factory_ready.json")
    donor = old/(STEM+".fbx")
    front = next(f for f in read(batch/"R15_StockFit/published.json")["stock_fits"] if f["part"]=="factory")
    matrix = Matrix(read(batch/"R16_Game11_LayeredReturn/root_transform.json")["donor_to_blender_root"])
    to_stock = Matrix.Translation(-Vector(fit["stock_frame_translation"])) @ matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(donor),use_custom_normals=True)
    wood, = [o for o in bpy.context.selected_objects if o.type=="MESH"]
    temp = wood.data.materials[0]
    base = R17["load_material"](HERE.parents[1]/front["source"],"M_AKM_FactoryStock")
    wood.data.materials[0] = base
    bpy.data.materials.remove(temp)
    base.name = WOOD
    with bpy.data.libraries.load(str(master),link=False) as (_, target):
        target.objects = [R17["BODY_PARTS"][0]]
    source, = target.objects
    collar = IncomingCollar(source,to_stock)
    layer = source.data.materials[LAYER]
    wrap, alignment = new_scarf(wood,collar,surface(wood,wood.matrix_world),layer)
    bpy.data.objects.remove(source,do_unlink=True)
    source_path = output/"AKM_RedRidge_R18_FactoryWood_Master.blend"
    model = output/(STEM+".fbx")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), compress=True, relative_remap=True)
    wood_faces, wrap_faces = len(wood.data.polygons), len(wrap.data.polygons)
    bpy.ops.object.select_all(action="DESELECT")
    wood.select_set(True)
    wrap.select_set(True)
    bpy.context.view_layer.objects.active = wood
    bpy.ops.object.join()
    wood.name = wood.data.name = STEM
    for mat in wood.data.materials:
        if mat.node_tree:
            mat.node_tree.nodes.clear()
    bpy.ops.export_scene.fbx(filepath=str(model), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
                             use_tspace=True, bake_anim=False, path_mode="RELATIVE")
    record = dict(revision="R18_SeamContinuity",factory_wood_source=donor.as_posix(),
                  collar_reference=master.as_posix(),factory_materials=R17["ROLE_PATHS"],
                  runtime_placement_source=fit["runtime_placement_source"],stock_frame_translation=fit["stock_frame_translation"],
                  body_anchors=fit["body_anchors"],blend=source_path.name,fbx=model.name,original_wood_polygons=wood_faces,
                  ornamental_quads=wrap_faces,combined_triangles=sum(len(f.vertices)-2 for f in wood.data.polygons),
                  exported_parts=["original factory wood","height-registered bilateral scarf"],
                  intended_combination=fit["intended_combination"],gameplay_tested=False,
                  seam_alignment_in_stock_frame=alignment,
                  wood_transition={"garnet_taper_begins_at_y_mm":WOOD_LIP*1000,"far_ribbon_z_width_mm":3.44,
                                   "crown_edge_y_mm":90.35,"leading_scarf_inset_mm":.25,"buried_rear_edge_mm":.36})
    ready = output/"factory_ready.json"
    pending = ready.with_suffix(".tmp")
    pending.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    pending.replace(ready)
    print("Factory stock saved", model, "and", ready, flush=True)


if __name__=="__main__":
    author(*(Path(arg).resolve() for arg in sys.argv[sys.argv.index("--")+1:]))
