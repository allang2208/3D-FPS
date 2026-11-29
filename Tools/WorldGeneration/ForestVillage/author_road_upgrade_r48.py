"""Master UE 5.8 headless authoring script for RoadUpgrade-R48 (isolated Stage host)."""
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import unreal as u

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))

import author_cliff_exposure as cliff_mod
import author_forest_road_mix as road_mix
import author_roadside_leaves as leaves_mod
import author_trail_cover_level as level
import author_trail_cover_materials as art
import import_road_upgrade_r48 as r48_import
import landscape_themes as themes

R48_SRC = Path(os.environ["FPS_ROAD_R48_SOURCE"])
R48_BATCH = Path(os.environ["FPS_FOREST_REFERENCE_BATCH"])
BASE_ROAD_THEME = Path("D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/RoadLandscape")
ROCK_CATALOG = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils


def run_py311(script_path: Path, *args):
    py = os.environ.get("FPS_TERRAIN_PYTHON") or shutil.which("py")
    if not py:
        raise RuntimeError("Missing py -3.11 interpreter")
    cmd = [py] + (["-3.11"] if Path(py).stem.lower() == "py" else []) + [str(script_path), *map(str, args)]
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONHOME", "PYTHONPATH")}
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout, flush=True)
    if res.stderr:
        print(res.stderr, flush=True)
    if res.returncode != 0:
        raise RuntimeError(f"Subprocess failed ({res.returncode}): {script_path.name}")


def refit_road_pcg_and_spawners(region, rules_path: Path):
    """Apply exact physical grounding (closed post-to-post fences, corner-min seating) and per-category render/collision rules."""
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    spans_path = rules_path.parent / "fence-spans.json"
    fence_spans = json.loads(spans_path.read_text(encoding="utf-8")) if spans_path.is_file() else []
    road_dir = "/Game/ForestPathStudy/VillageRegion/Themes/Road"
    tuned_spawners = 0
    refitted_points = 0
    updated_his_components = 0
    # Collect live HISM components on ForestVillageRegion so we also update placed instances synchronously
    live_hisms = list(region.get_components_by_class(u.InstancedStaticMeshComponent))

    # Bit-exact Python mirror of AForestVillageRegion::GroundHeight(X, Y) over region.i16 (Y<=704m) + plains.bin (Y>704m)!
    raw_h = (R48_SRC / "Terrain/region.i16").read_bytes()
    heights = struct.unpack("<" + str(1025 * 1025) + "h", raw_h)
    plains_heights = None
    pl_x0 = -624
    pl_y0 = 704
    pl_step = 2
    pl_gw = 513
    pl_gh = 513
    plains_bin_path = R48_SRC / "Terrain/plains.bin"
    if plains_bin_path.is_file():
        pb = plains_bin_path.read_bytes()
        magic, _ver, pl_x0, pl_y0, _sx, _sy, pl_step, pl_gw, pl_gh = struct.unpack_from("<4sIiiiiiii", pb, 0)
        if magic == b"FPL1":
            plains_heights = struct.unpack_from("<" + str(pl_gw * pl_gh) + "h", pb, 44)

    def ground_z(x, y):
        if plains_heights is not None and y > float(pl_y0) * 100.0:
            gx = max(0.0, min(float(pl_gw - 1), (x * 0.01 - float(pl_x0)) / float(pl_step)))
            gy = max(0.0, min(float(pl_gh - 1), (y * 0.01 - float(pl_y0)) / float(pl_step)))
            i = max(0, min(pl_gw - 2, int(math.floor(gx))))
            j = max(0, min(pl_gh - 2, int(math.floor(gy))))
            u_f, v_f = gx - i, gy - j
            a = plains_heights[j * pl_gw + i]
            d = plains_heights[(j + 1) * pl_gw + (i + 1)]
            if u_f >= v_f:
                return float(a * (1.0 - u_f) + plains_heights[j * pl_gw + (i + 1)] * (u_f - v_f) + d * v_f)
            return float(a * (1.0 - v_f) + plains_heights[(j + 1) * pl_gw + i] * (v_f - u_f) + d * u_f)
        gx = max(0.0, min(1024.0, x * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        mx = i0 - 624
        my = j0 - 320
        fine_x = (-252 <= mx < 252)
        fine_y = (-252 <= my < 704)
        i = i0 if fine_x else (i0 & ~1)
        j = j0 if fine_y else (j0 & ~1)
        k = i + (1 if (-252 <= (i - 624) < 252) else 2)
        l = j + (1 if (-252 <= (j - 320) < 704) else 2)
        u_f = (gx - i) / (k - i)
        v_f = (gy - j) / (l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if u_f >= v_f:
            return float(a * (1.0 - u_f) + heights[j * 1025 + k] * (u_f - v_f) + d * v_f)
        return float(a * (1.0 - v_f) + heights[l * 1025 + i] * (v_f - u_f) + d * u_f)

    def match_fence_span(mpath, x, y):
        best = None
        best_d2 = 120.0 * 120.0
        for sp in fence_spans:
            if sp["mesh"] != mpath:
                continue
            dx = x - sp["p0_cm"][0]
            dy = y - sp["p0_cm"][1]
            d2 = dx * dx + dy * dy
            if d2 < best_d2:
                best_d2 = d2
                best = sp
        return best

    # Map pin -> (mesh_path, rule) per Road layer graph, and configure each spawner node
    layer_graphs = [
        p for p in lib.list_assets(road_dir, recursive=False, include_folder=False)
        if p.split("/")[-1].startswith("PCG_")
    ]
    for gpath in sorted(layer_graphs):
        graph = u.load_asset(gpath)
        if not isinstance(graph, u.PCGGraph):
            continue
        meshname_to_rule = {}
        meshname_to_sm = {}
        for node in graph.get_editor_property("nodes"):
            settings = node.get_settings()
            if isinstance(settings, u.PCGStaticMeshSpawnerSettings):
                sel = settings.get_editor_property("mesh_selector_parameters")
                if not isinstance(sel, u.PCGMeshSelectorWeighted):
                    continue
                entries = list(sel.get_editor_property("mesh_entries"))
                if not entries:
                    continue
                entry = entries[0]
                desc = entry.get_editor_property("descriptor")
                sm = desc.get_editor_property("static_mesh")
                if not sm:
                    continue
                mpath = sm.get_path_name()
                rule = rules.get(mpath)
                if not rule or rule.get("native_wood"):
                    continue
                sm_name = sm.get_name()
                meshname_to_rule[sm_name] = rule
                meshname_to_sm[sm_name] = sm
                cull_end = int(rule.get("cull_end_cm", 8000))
                desc.set_editor_property("instance_end_cull_distance", cull_end)
                desc.set_editor_property("instance_start_cull_distance", (cull_end * 3) // 4)
                desc.set_editor_property("cast_shadow", bool(rule.get("cast_shadow", False)))
                desc.set_editor_property("enable_density_scaling", not bool(rule.get("cast_shadow", False)))
                desc.set_editor_property("visible_in_ray_tracing", False)
                desc.set_editor_property("can_ever_affect_navigation", rule.get("collision") == "BlockAll")
                if not bool(rule.get("cast_shadow", False)):
                    desc.set_editor_property("affect_distance_field_lighting", False)
                    desc.set_editor_property("affect_dynamic_indirect_lighting", False)
                    desc.set_editor_property("receives_decals", False)
                desc.set_editor_property("use_default_collision", False)
                prof = rule.get("collision", "NoCollision")
                body = desc.get_editor_property("body_instance")
                try:
                    body.set_editor_property("collision_profile_name", prof)
                    body.set_editor_property(
                        "collision_enabled",
                        u.CollisionEnabled.QUERY_AND_PHYSICS if prof == "BlockAll" else u.CollisionEnabled.NO_COLLISION,
                    )
                except Exception as exc:
                    print(f"[WARN] BodyInstance collision set on {sm_name}: {exc}")
                desc.set_editor_property("body_instance", body)
                if rule.get("role") == "courtyard_shrub":
                    desc.set_editor_property("world_position_offset_disable_distance", 2500)
                entry.set_editor_property("descriptor", desc)
                entries[0] = entry
                sel.set_editor_property("mesh_entries", entries)
                tuned_spawners += 1
        if meshname_to_rule:
            lib.save_loaded_asset(graph, False)
            # Refit transforms inside corresponding DA_Road* pages for upright seating + exact Min.Z embed
            layer_key = gpath.split("/")[-1].replace("PCG_", "").split(".")[0]
            da_paths = [
                p for p in lib.list_assets(road_dir, recursive=False, include_folder=False)
                if p.split("/")[-1].startswith(f"DA_Road{layer_key}_")
            ]
            for da_path in sorted(da_paths):
                da = u.load_asset(da_path)
                if not isinstance(da, u.PCGDataAsset):
                    continue
                coll = da.get_editor_property("data")
                data_list, tagged_list = coll.get_typed_inputs(u.PCGBasePointData)
                da_dirty = False
                for pdata, td in zip(data_list, tagged_list):
                    pin = str(td.get_editor_property("pin"))
                    matched_name = None
                    if pin in meshname_to_rule:
                        matched_name = pin
                    else:
                        for sn in meshname_to_rule:
                            if pin.endswith("_" + sn):
                                matched_name = sn
                                break
                    if not matched_name:
                        continue
                    rule = meshname_to_rule[matched_name]
                    sm = meshname_to_sm[matched_name]
                    box = sm.get_bounding_box()
                    cx = float(box.min.x + box.max.x) * 0.5
                    cy = float(box.min.y + box.max.y) * 0.5
                    min_z = float(box.min.z)
                    upright = float(rule.get("upright", 0.0))
                    embed = float(rule.get("embed_cm", 2.0))
                    if not isinstance(pdata, u.PCGBasePointData):
                        continue
                    n_pts = int(pdata.get_num_points())
                    if n_pts == 0:
                        continue
                    in_range = u.PCGPointInputRange(point_data=pdata, range_start_index=0, range_size=n_pts)
                    tfs = list(u.PCGBasePointData.get_transform_values_from_range(in_range))
                    new_tfs = []
                    hx_half = float(box.max.x - box.min.x) * 0.5
                    hy_half = float(box.max.y - box.min.y) * 0.5
                    mpath_sm = sm.get_path_name()
                    for tf in tfs:
                        loc = tf.translation
                        sc = float(tf.scale3d.x)
                        x, y = float(loc.x), float(loc.y)
                        rot0 = tf.rotation.rotator() if isinstance(tf.rotation, u.Quat) else tf.rotation
                        fwd0 = u.MathLibrary.get_forward_vector(rot0)
                        yaw = math.atan2(float(fwd0.y), float(fwd0.x))
                        hx, hy = math.cos(yaw), math.sin(yaw)

                        # Case 1: Closed modular fence panel — anchor exact left post at P0, pitch rails straight to P1 (roll=0)!
                        if rule.get("fence_panel"):
                            sp = match_fence_span(mpath_sm, x, y)
                            if sp:
                                x0, y0 = float(sp["p0_cm"][0]), float(sp["p0_cm"][1])
                                x1, y1 = float(sp["p1_cm"][0]), float(sp["p1_cm"][1])
                                z0, z1 = ground_z(x0, y0), ground_z(x1, y1)
                                vx, vy, vz = x1 - x0, y1 - y0, z1 - z0
                                vl = math.sqrt(vx * vx + vy * vy + vz * vz)
                                xx, xy, xz = vx / vl, vy / vl, vz / vl
                                # Keep fence posts strictly vertical in side plane (Z = proj_ortho(world_up, X), zero lateral roll)
                                dot_uz = xz
                                zx, zy, zz = -dot_uz * xx, -dot_uz * xy, 1.0 - dot_uz * xz
                                zl = math.sqrt(zx * zx + zy * zy + zz * zz)
                                zx, zy, zz = zx / zl, zy / zl, zz / zl
                                rot = u.MathLibrary.make_rot_from_zx(u.Vector(zx, zy, zz), u.Vector(xx, xy, xz))
                                # Keep pivot at left post (X=0, Y=0) — DO NOT subtract cx!
                                new_loc = u.Vector(x0, y0, z0 - min_z * sc - embed)
                                new_tfs.append(u.Transform(location=new_loc, rotation=rot, scale=u.Vector(sc, sc, sc)))
                                refitted_points += 1
                                continue

                        # Case 2: Fence end post — stand strictly vertical at exact end socket P_N buried deep!
                        if rule.get("fence_endpost"):
                            gz = ground_z(x, y)
                            rot = u.MathLibrary.make_rot_from_zx(u.Vector(0.0, 0.0, 1.0), u.Vector(hx, hy, 0.0))
                            new_loc = u.Vector(x, y, gz - min_z * sc - embed)
                            new_tfs.append(u.Transform(location=new_loc, rotation=rot, scale=u.Vector(sc, sc, sc)))
                            refitted_points += 1
                            continue

                        # Case 3: Mossy stone retaining wall — match gentle longitudinal pitch + sink lowest corner 14cm below ground!
                        if rule.get("stonewall_pitch"):
                            hl = max(hx_half, hy_half) * sc
                            z_l = ground_z(x - hx * hl, y - hy * hl)
                            z_r = ground_z(x + hx * hl, y + hy * hl)
                            # Follow 60% of longitudinal slope so wall steps gently with the bank, zero lateral roll
                            dz_long = (z_r - z_l) * 0.60
                            vx, vy, vz = hx * (2.0 * hl), hy * (2.0 * hl), dz_long
                            vl = math.sqrt(vx * vx + vy * vy + vz * vz)
                            xx, xy, xz = vx / vl, vy / vl, vz / vl
                            zx, zy, zz = -xz * xx, -xz * xy, 1.0 - xz * xz
                            zl = math.sqrt(zx * zx + zy * zy + zz * zz)
                            zx, zy, zz = zx / zl, zy / zl, zz / zl
                            yx = zy * xz - zz * xy
                            yy = zz * xx - zx * xz
                            yz = zx * xy - zy * xx
                            # Check actual clearance at all 4 base corners and sink so even lowest corner sits >= embed below ground!
                            worst_air = 0.0
                            gz0 = ground_z(x, y)
                            for sx_c in (-hx_half * sc, hx_half * sc):
                                for sy_c in (-hy_half * sc, hy_half * sc):
                                    wx = x + xx * sx_c + yx * sy_c
                                    wy = y + xy * sx_c + yy * sy_c
                                    wz_bot = gz0 + xz * sx_c + yz * sy_c
                                    air = wz_bot - ground_z(wx, wy)
                                    if air > worst_air:
                                        worst_air = air
                            total_sink = embed + worst_air
                            rot = u.MathLibrary.make_rot_from_zx(u.Vector(zx, zy, zz), u.Vector(xx, xy, xz))
                            fx = (xx * cx + yx * cy + zx * min_z) * sc
                            fy = (xy * cx + yy * cy + zy * min_z) * sc
                            fz = (xz * cx + yz * cy + zz * min_z) * sc
                            new_loc = u.Vector(x - fx - zx * total_sink, y - fy - zy * total_sink, gz0 - fz - zz * total_sink)
                            new_tfs.append(u.Transform(location=new_loc, rotation=rot, scale=u.Vector(sc, sc, sc)))
                            refitted_points += 1
                            continue

                        # Case 4: Standard upright/slope seating + exact 4-corner air-gap elimination!
                        gz = ground_z(x, y)
                        nx = ground_z(x - 50.0, y) - ground_z(x + 50.0, y)
                        ny = ground_z(x, y - 50.0) - ground_z(x, y + 50.0)
                        gn_len = math.sqrt(nx * nx + ny * ny + 10000.0)
                        gnx, gny, gnz = nx / gn_len, ny / gn_len, 100.0 / gn_len
                        zx = gnx * (1.0 - upright)
                        zy = gny * (1.0 - upright)
                        zz = gnz * (1.0 - upright) + upright
                        zl = math.sqrt(zx * zx + zy * zy + zz * zz)
                        zx, zy, zz = zx / zl, zy / zl, zz / zl

                        yx = -zz * hy
                        yy = zz * hx
                        yz = zx * hy - zy * hx
                        yl = math.sqrt(yx * yx + yy * yy + yz * yz)
                        if yl < 1e-6:
                            yx, yy, yz = 0.0, 1.0, 0.0
                        else:
                            yx, yy, yz = yx / yl, yy / yl, yz / yl
                        xx = yy * zz - yz * zy
                        xy = yz * zx - yx * zz
                        xz = yx * zy - yy * zx

                        extra_sink = 0.0
                        if rule.get("corner_seat"):
                            # Measure exact bottom-plane air gap at all 4 rotated footprint corners
                            for sx_c in (-hx_half * sc, hx_half * sc):
                                for sy_c in (-hy_half * sc, hy_half * sc):
                                    wx = x + xx * sx_c + yx * sy_c
                                    wy = y + xy * sx_c + yy * sy_c
                                    wz_bot = gz + xz * sx_c + yz * sy_c
                                    air = wz_bot - ground_z(wx, wy)
                                    if air > extra_sink:
                                        extra_sink = air
                            # For foliage, cap sink so clumps never vanish into soil while keeping edges grounded
                            if str(rule.get("role", "")).startswith("fol_"):
                                extra_sink = min(extra_sink * 0.75, float(box.max.z - box.min.z) * sc * 0.35)

                        total_sink = embed + extra_sink
                        rot = u.MathLibrary.make_rot_from_zx(u.Vector(zx, zy, zz), u.Vector(xx, xy, xz))
                        fx = (xx * cx + yx * cy + zx * min_z) * sc
                        fy = (xy * cx + yy * cy + zy * min_z) * sc
                        fz = (xz * cx + yz * cy + zz * min_z) * sc
                        new_loc = u.Vector(x - fx - zx * total_sink, y - fy - zy * total_sink, gz - fz - zz * total_sink)
                        new_tfs.append(u.Transform(location=new_loc, rotation=rot, scale=u.Vector(sc, sc, sc)))
                        refitted_points += 1
                    out_range = u.PCGPointOutputRange(point_data=pdata, range_start_index=0, range_size=n_pts)
                    u.PCGBasePointData.set_transform_values_on_range(out_range, new_tfs)
                    da_dirty = True

                    # Synchronously apply the exact refitted transforms & render/collision settings onto live Road HISM!
                    cull_end = int(rule.get("cull_end_cm", 8000))
                    cull_start = (cull_end * 3) // 4
                    cast_sh = bool(rule.get("cast_shadow", False))
                    prof = rule.get("collision", "NoCollision")
                    for hc in live_hisms:
                        if hc.static_mesh == sm and hc.get_instance_count() == n_pts:
                            hc.clear_instances()
                            hc.add_instances(new_tfs, False, True, False)
                            hc.set_cull_distances(cull_start, cull_end)
                            hc.set_cast_shadow(cast_sh)
                            hc.set_collision_profile_name(prof)
                            hc.set_collision_enabled(
                                u.CollisionEnabled.QUERY_AND_PHYSICS if prof == "BlockAll" else u.CollisionEnabled.NO_COLLISION
                            )
                            if rule.get("role") == "courtyard_shrub":
                                try:
                                    hc.set_editor_property("world_position_offset_disable_distance", 2500)
                                except Exception:
                                    pass
                            updated_his_components += 1
                            break
                if da_dirty:
                    lib.save_loaded_asset(da, False)
    return {
        "tuned_spawners": tuned_spawners,
        "refitted_points": refitted_points,
        "updated_his_components": updated_his_components,
    }


def main():
    R48_BATCH.mkdir(parents=True, exist_ok=True)
    road_theme_out = R48_SRC / "Themes/RoadLandscape"
    refit_only = os.environ.get("FPS_ROAD_R48_REFIT_ONLY") == "1"
    rebake_dressing_only = os.environ.get("FPS_ROAD_R48_REBAKE_DRESSING_ONLY") == "1"

    if rebake_dressing_only:
        catalog = json.loads((R48_SRC / "road-asset-catalog.json").read_text(encoding="utf-8"))
        prev = json.loads((R48_BATCH / "authored.json").read_text(encoding="utf-8"))
        fine_count = int(prev.get("fine_meadow_instances", 0))
        fine_cells = int(prev.get("fine_meadow_cells", 0))
        run_py311(
            TOOLS / "prepare_road_dressing_r48.py",
            R48_SRC,
            R48_SRC / "Terrain",
            BASE_ROAD_THEME,
            ROCK_CATALOG,
            road_theme_out,
        )
        world = save_utils.load_map(level.village)
        if not u.get_editor_subsystem(u.LevelEditorSubsystem).set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select persistent level L_ForestPathVillage")
        actors = level.actor_list()
        region = next(
            a for a in actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(level.village + ".")
        )
        templates = [
            c for a in actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not templates:
            raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")
        road_pts = themes.point_input(themes.preset("RoadLandscape"), road_theme_out)
        if not region.bake_vegetation(road_pts, templates, "RoadLandscape"):
            raise RuntimeError("Failed re-baking RoadLandscape R48b")
    elif refit_only:
        catalog = json.loads((R48_SRC / "road-asset-catalog.json").read_text(encoding="utf-8"))
        prev = json.loads((R48_BATCH / "authored.json").read_text(encoding="utf-8"))
        fine_count = int(prev.get("fine_meadow_instances", 0))
        fine_cells = int(prev.get("fine_meadow_cells", 0))
        world = save_utils.load_map(level.village)
        if not u.get_editor_subsystem(u.LevelEditorSubsystem).set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select persistent level L_ForestPathVillage")
        actors = level.actor_list()
        region = next(
            a for a in actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(level.village + ".")
        )
    else:
        # 1) Import all 32 3D Quixel Megascans assets (wood, rocks, foliage, rustic medieval props)
        catalog = r48_import.import_all(R48_SRC)

        # 2) Generate 5-zone RoadLandscape planting.bin + slot rules using real imported UE cm bounds
        run_py311(
            TOOLS / "prepare_road_dressing_r48.py",
            R48_SRC,
            R48_SRC / "Terrain",
            BASE_ROAD_THEME,
            ROCK_CATALOG,
            road_theme_out,
        )

        # 3) Install R48 RoadMix atlases (2x2 surfaces + 2x1 tracks + 2048x512 flow/topo fields) & shader
        road_mix.install(R48_SRC / "RoadMix", R48_BATCH)

        # 4) Install R48 8-tile shoulder debris/leaves atlas & topology field + recompile terrain materials
        leaves_mod.install(R48_SRC / "RoadMix/Leaves")

        # 5) Update T_ContinuousMeadowField on disk -> UE so grass mask matches updated R48 road heights
        art.src = R48_SRC / "Terrain"
        cm_field = art.tex("T_ContinuousMeadowField", art.ref + "/ContinuousMeadow", "BC7", False)
        for axis in ("address_x", "address_y"):
            cm_field.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
        cm_field.set_editor_property("compression_no_alpha", False)
        art.save(cm_field)

        # 6) Load L_ForestPathVillage, bake updated terrain/collisions, fine grass, and dual-theme PCG
        world = save_utils.load_map(level.village)
        if not u.get_editor_subsystem(u.LevelEditorSubsystem).set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select persistent level L_ForestPathVillage")
        actors = level.actor_list()
        region = next(
            a for a in actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(level.village + ".")
        )
        if not region.bake_reference_surface(str(R48_SRC / "Terrain"), art.asset(art.ref + "/MI_ForestReference")):
            raise RuntimeError("Terrain & collision bake failed for RoadUpgrade-R48")

        # Re-project fine meadow grass onto new road relief
        level.src = R48_SRC / "Terrain"
        fine_count, fine_cells = level.place_meadows(world)

        templates = [
            c for a in actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not templates:
            raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

        # Re-bake HillsLandscape (unchanged points, 0.00cm flush to updated road edge)
        hills_pts = themes.point_input(themes.preset("HillsLandscape"), None)
        if not region.bake_vegetation(hills_pts, templates, "HillsLandscape"):
            raise RuntimeError("Failed re-projecting HillsLandscape")

        # Bake upgraded 5-zone RoadLandscape!
        road_pts = themes.point_input(themes.preset("RoadLandscape"), road_theme_out)
        if not region.bake_vegetation(road_pts, templates, "RoadLandscape"):
            raise RuntimeError("Failed baking RoadLandscape R48")

    # Apply exact per-category cull/shadow/collision & upright refit on RoadLandscape spawners + live HISMs
    tune_stats = refit_road_pcg_and_spawners(region, road_theme_out / "road-slot-rules.json")

    # Count final instances on ForestVillageRegion
    inst_total = sum(c.get_instance_count() for c in region.get_components_by_class(u.InstancedStaticMeshComponent))
    road_mesh_set = {row["mesh"] for row in catalog}
    r48_placed = {}
    for c in region.get_components_by_class(u.InstancedStaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_path_name() in road_mesh_set:
            nm = c.static_mesh.get_name()
            r48_placed[nm] = r48_placed.get(nm, 0) + c.get_instance_count()

    if not save_utils.save_map(world, level.village):
        raise RuntimeError("Failed saving L_ForestPathVillage")

    # Re-read compiled material statistics after road mix, 8-tile leaves, and R48 prop/foliage masters
    road_mix.compile_surfaces(R48_BATCH)
    compiled = json.loads((R48_BATCH / "compiled.json").read_text(encoding="utf-8"))
    for extra_mat in (
        "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/M_RoadPropScan",
        "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/M_RoadFoliageScan",
    ):
        m_obj = u.load_asset(extra_mat)
        if m_obj:
            st = ed.get_statistics(m_obj)
            compiled[m_obj.get_path_name()] = {
                k: st.get_editor_property(k) for k in ("num_pixel_shader_instructions", "num_samplers")
            }

    result = {
        "batch": "RoadUpgrade-R48",
        "imported_meshes": len(catalog),
        "fine_meadow_instances": fine_count,
        "fine_meadow_cells": fine_cells,
        "total_region_instances": inst_total,
        "r48_mesh_instances_total": sum(r48_placed.values()),
        "r48_mesh_variants_placed": len(r48_placed),
        "r48_placed_by_mesh": r48_placed,
        "spawner_tuning": tune_stats,
        "compiled_materials": compiled,
    }
    (R48_BATCH / "authored.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("R48_AUTHOR_DONE:", json.dumps({k: v for k, v in result.items() if k != "r48_placed_by_mesh"}, indent=2))


if __name__ == "__main__":
    main()
