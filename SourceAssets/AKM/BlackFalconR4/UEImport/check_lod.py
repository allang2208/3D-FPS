"""Inspect saved render triangles from both sides and oblique views in the visual art frame."""
import json
from math import radians, tan
from pathlib import Path
import re
import runpy
import sys

from mathutils import Quaternion, Vector
import numpy as np


HERE = Path(__file__).resolve().parent
R3 = HERE.parents[1] / "BlackFalconR3/UEImport/check_mesh.py"
previous = runpy.run_path(str(R3))
tree, ray, read, arrays = [previous[k] for k in ("tree", "ray", "read", "read_arrays")]
PROJECT, ART, CONTENT = [previous[k] for k in ("PROJECT", "ART", "CONTENT")]
RUN = Path(sys.argv[-1])


def sight_gap(shell, vertices):
    current = read(ART / "R2/Sights/published.json")
    if previous["sha"](Path(current["file"])) != current["sha256"]:
        raise ValueError("The active raised factory sight no longer matches the socket readback")
    sockets = current["mesh_sockets"]
    rear, front = (np.array(sockets[k]) * 100 for k in ("BF_VisualIronRear", "BF_VisualIronFront"))
    slit = read(ART / "R2/Sights/author.json")["notch_shoulders"]
    gaps = []
    for x in np.linspace(*sorted(p[0] for p in slit), 9):
        for y in np.linspace(vertices[:, 1].min() + .02, front[1] - .02, 820):
            hit = ray(shell, (x, y, 25.), (0., 0., -1.))
            if hit is not None:
                line = rear[2] + (front[2] - rear[2]) * (y - rear[1]) / (front[1] - rear[1])
                gaps.append(line - hit[0].z)
    return {"roof_samples": len(gaps), "intersecting_samples": sum(bool(g <= 0) for g in gaps),
            "minimum_gap_game_units": round(float(min(gaps)), 5)}


def raised_viewmodel():
    base = ART.parent / "AKMIronSturgeon/R19_RailFit/NativeSightCheck"
    bones = read(base / "native_lod.json")["bones"]["WPN_root"]
    x, y, z, w = bones["rotation"]
    current = ART / "R2/Sights"
    v, t = arrays(current, "derived")
    material_ids = np.fromfile(current / "derived.mat", "<i4")
    slots = [m[0] for m in read(current / "readback.json")["materials"]]
    visible = np.isin(material_ids, [slots.index(k) for k in ("M_AKM_Soviet_Magazine", "M_AKM_Soviet_PBR")])
    v = (v - bones["translation"]) @ np.array(Quaternion((w, x, y, z)).to_matrix())
    return tree(v, t[visible])


def mouth_transition(shell, native, vertices, heel):
    calibration = (PROJECT / "Source/FPSGAME/Weapons/AKMSovietCalibration.h").read_text()
    end = np.array([float(s) for s in re.search(r"FVector Muzzle\(([^)]+)\)", calibration).group(1).split(",")]) * 100
    tip = vertices[:, 1].max()
    samples = missing = native_ahead = 0
    for side in (-1, 1):
        for y in np.linspace(tip - .02 * (tip - heel), tip + .82 * (end[1] - tip), 81):
            origin = (side * 16., y, end[2])
            outer = ray(shell, origin, (-side, 0, 0))
            original = ray(native, origin, (-side, 0, 0))
            samples += 1
            missing += int(outer is None and original is None)
            native_ahead += int(y > tip and original is not None)
    return dict(samples=samples, empty_side_probes=missing, native_visible_beyond_tip=native_ahead,
                original_game_muzzle_ahead=bool(end[1] > tip))


def sample_windows(run, key, art, ref, native):
    vertices, tris = arrays(run, key)
    ids = np.fromfile(run / (key + ".mat"), "<i4")
    slots = [q["name"] for q in read(run / "render-lod.json")["slots"]]
    shell = tree(vertices, tris)
    mapping = art["photo_mapping"]
    heel = art["fore_art_frame"][0]

    def yz(u, v):
        return (heel + (u - mapping["horizontal_origin"]) * mapping["horizontal_scale"],
                mapping["vertical_offset"] + (mapping["vertical_origin"] - v) * mapping["vertical_scale"])

    results = {}
    for side in (-1, 1):
        serial = {}
        # The first two upper windows are exposed in the photo; the third
        # continues the same visual rhythm beneath the photographed ornament.
        upper = ((174.5, 132.1, 213.2, 137.3), (224., 132.45, 262.3, 137.3), (273., 132.65, 309.5, 137.4))
        for row_name, rects in (("main", ref["main_windows"]), ("lower", ref["lower_slits"]), ("upper", upper)):
            rows = []
            for l, t, r, b in rects:
                u, v = .5 * (l + r), .5 * (t + b)
                y, z = yz(r + 1.9, v)
                land = ray(shell, (side * 17., y, z), (-side, 0., 0.))
                if land is None:
                    raise ValueError(("Missing inter-window bridge", key, side, row_name, l))
                by_angle = {}
                for yaw, pitch in ((0, 0), (-26, 0), (26, 0), (0, 16)):
                    direction = Vector((-side, tan(radians(yaw)), -tan(radians(pitch)))).normalized()
                    depth, materials = [], {}
                    empty = blocked = 0
                    for a in np.linspace(-.39, .39, 13):
                        for h in np.linspace(-.26, .26, 5):
                            y, z = yz(u + a * (r - l), v + h * (b - t))
                            start = Vector((land[0].x, y, z)) - direction * 14.
                            obj = ray(shell, start, direction)
                            donor = ray(native, start, direction)
                            if obj is None:
                                empty += 1
                                continue
                            material = slots[ids[obj[1]]]
                            materials[material] = materials.get(material, 0) + 1
                            blocked += int(donor is not None and donor[2] < obj[2] - .012)
                            depth.append(side * (land[0].x - obj[0].x))
                    by_angle[f"{yaw},{pitch}"] = {"samples": 65, "native_ahead": blocked, "empty": empty, "visible": materials,
                        "depth_game_units_p10_p50_p90": np.round(np.quantile(depth, [.1, .5, .9]), 4).tolist() if depth else []}
                rows.append(by_angle)
            serial[row_name] = rows
        results[str(side)] = serial
    return shell, vertices, results


def transverse_materials(shell, vertices, run, native):
    ids = np.fromfile(run / "R4.mat", "<i4")
    names = [q["name"] for q in read(run / "render-lod.json")["slots"]]
    # At each longitudinal station trace from above to below on the outside
    # of the roof, capturing the order of actual exposed finish regions.
    fore = read(ART / "R4/Body/mesh.json")
    lo, hi = fore.get("fore_art_frame", [21.88, 53.02])
    output = {}
    for side in (-1, 1):
        strips = []
        for fraction in (.26, .39, .56, .72, .88):
            y = lo + fraction * (hi - lo)
            bands = []
            for z in np.linspace(11., 0., 245):
                start = (side * 17., y, z)
                h = ray(shell, start, (-side, 0, 0))
                if not h:
                    continue
                n = ray(native, start, (-side, 0, 0))
                label = "native" if n is not None and n[2] < h[2] - .012 else names[ids[h[1]]]
                if not bands or bands[-1][0] != label:
                    bands.append([label, 0])
                bands[-1][1] += 1
            strips.append({"fore_fraction": fraction, "visible_stack": bands})
        output[str(side)] = strips
    return output


def inspect():
    stage = read(RUN / "staged_import.json")
    if previous["sha"](Path(stage["staged_mesh"])) != stage["sha256"]:
        raise ValueError("The recorded stage changed")
    native = raised_viewmodel()
    ref = read(ART / "R3/Body/reference-landmarks.json")
    r3 = read(ART / "R3/PocketFinish/mesh.json")
    r4 = {**r3, **read(ART / "R4/Body/mesh.json")}
    _, _, old = sample_windows(previous["BATCH"], "R3", r3, ref, native)
    shell, v, new = sample_windows(RUN, "R4", r4, ref, native)
    sight = sight_gap(shell, v)
    muzzle = mouth_transition(shell, native, v, r4["fore_art_frame"][0])
    grip = previous["grip_join"](shell)
    diagnostics = []
    parallax = {}
    for side, results in new.items():
        parallax[side] = {}
        for name, windows in results.items():
            record = {}
            for angle in windows[0]:
                cur = [w[angle] for w in windows]
                before = [w[angle] for w in old[side][name]]
                record[angle] = {
                    "R4_median_setback": round(float(np.median([w["depth_game_units_p10_p50_p90"][1] for w in cur])), 4),
                    "R3_median_setback": round(float(np.median([w["depth_game_units_p10_p50_p90"][1] for w in before])), 4),
                    "R4_missing": sum(w["empty"] for w in cur), "R4_native_ahead": sum(w["native_ahead"] for w in cur)}
            frontal = [w["0,0"] for w in windows]
            if not all(w["depth_game_units_p10_p50_p90"][1] > .03 for w in frontal):
                diagnostics.append(f"{side} {name}: one or more window samples are flush")
            if any(w["empty"] or w["native_ahead"] for w in frontal):
                diagnostics.append(f"{side} {name}: uncovered or native surface visible at the aperture")
            parallax[side][name] = record
    if sight["intersecting_samples"] or not muzzle["original_game_muzzle_ahead"] or muzzle["empty_side_probes"]:
        diagnostics.append("Sight line or nose continuity")
    if not muzzle["native_visible_beyond_tip"] or not grip["seated_crown_probes"]:
        diagnostics.append("Native muzzle or fitted game grip visibility")
    result = {"source_package_sha256": stage["sha256"], "sightline": sight, "muzzle_end": muzzle, "grip_connection": grip,
              "window_oblique_summary": parallax, "samples_by_window": new, "exposed_cross_sections": transverse_materials(shell, v, RUN, native),
              "sampler": "Render LOD0 orthographic rays at side, +/-26 degrees yaw and 16 degrees pitch. Setback is measured along shell X from the immediately adjacent flank.",
              "passed": not diagnostics, "findings": diagnostics}
    (RUN / "mesh-check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print("Black Falcon R4", sight, grip, muzzle, diagnostics, flush=True)
    if diagnostics:
        raise RuntimeError("; ".join(diagnostics))


if __name__ == "__main__":
    inspect()
