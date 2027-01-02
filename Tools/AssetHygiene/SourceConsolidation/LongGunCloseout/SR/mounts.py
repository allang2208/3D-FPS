"""Derive local placement matrices and contact sets directly from registered author controls.
No runtime UE reads, no old Work NPZ fallback."""
import ast
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.spatial.transform import Rotation

D = Path(__file__).resolve().parent


def text(name):
    return (D / name).read_text(encoding="utf-8-sig")


def read(name):
    return json.loads(text(name))


def numbers(s):
    return np.array([float(v.strip().rstrip("f")) for v in s.split(",")])


def vector(data, key):
    return numbers(re.search(r"FVector\s+" + key + r"\(([^()]+)\)", data)[1])


def transform(rotation, translation, scale=1.):
    mat = np.eye(4)
    mat[:3, :3] = rotation * scale
    mat[:3, 3] = translation
    return mat.tolist()


def attachments(gun):
    bipod = text("UnifiedBipod201Assets.h").split("inline FTransform RelativeMount", 1)[1]
    hinge = vector(text("UnifiedBipod201Assets.h"), "HingeCm")
    if gun == "ue_m24":
        bare = vector(text("M24AttachmentCoordinates.h"), "BareMuzzle")
        seats = re.search(r"TargetHinge = bM24AdvancedAction \? FVector\((.*?)\) : FVector\((.*?)\)", bipod)
        q = np.diag([-1., -1., 1.])
        spec = {"frame": "M24 source cm before M24Attachments::Mount",
                "bipod": {k: transform(q, numbers(v) - q @ hinge)
                          for k, v in zip(("advanced", "native"), seats.groups())}}
        yaw = Rotation.from_euler("z", -90, degrees=True).as_matrix()
        inset = numbers(re.search(r"BareMuzzle\+FVector\((.*?)\)", text("M24Attachments.cpp"))[1])
        spec["sniper_zhiming"] = transform(yaw, bare + inset)
        spec["upgraded_brakes_and_suppressors"] = transform(yaw, bare)
        spec["optics"] = {key: transform(yaw, numbers(pos)) for key, pos in re.findall(
            r'if\(Key==TEXT\("([^"]+)"\)\)Position=FVector\(([^)]+)\);', text("M24OpticCoordinates.h"))}
        if len(spec["optics"]) != 7:
            raise ValueError("Changed optics")
        return spec
    svch = gun == "ue_svch"
    prefix = "SVCH" if svch else "SVD"
    section = bipod.split(prefix + "WeaponAssets::Matches(Rifle))", 1)[1].split("}", 1)[0]
    target = numbers(re.search(r"TargetHinge = FVector\((.*?)\)", section)[1])
    up = vector(text("SVCHWeaponAssets.h"), "SightUp")
    angle = numbers(re.search(r"FMath::Atan2\((.*?)\)", bipod)[1])
    rot = Rotation.from_euler("y", np.arctan2(*angle)).as_matrix() if svch else np.eye(3)
    forward = np.array([0., 1., 0.])
    side = np.cross(up, forward)
    side /= np.linalg.norm(side)
    seat = vector(text("SVCHWeaponAssets.h" if svch else "SVDAttachments.h"), "MuzzleMount")
    heavy = transform(np.column_stack((forward, side, np.cross(forward, side))), seat, .01)
    route = next(r for r in text("ResonanceData.inl").splitlines() if 'TEXT("' + gun + '")' in r)
    translation, quat, idle, aim = map(numbers, re.findall(r"\{([-+.\d,f]+)\}", route))
    pivot = numbers(re.search(r'Family==TEXT\("SVD"\)\)Pivot=FVector\(([^)]+)\)',
                              text("TacticalDeviceComponent.cpp"))[1])
    turn = np.diag([-1., 1., -1.])
    return {"frame": "WPN_root relative transform, mesh cm at 0.01 runtime scale",
            "opposite_device_before_station_overrides": transform(turn, (pivot - turn @ pivot) * .01, .01),
            "bipod": transform(rot, rot @ (target - hinge) * .01, .01),
            "sniper_zhiming": heavy, "sniper_heavy_suppressor": heavy,
            "resonance": dict(mesh=re.findall(r'TEXT\("([^"]+)"\)', route)[2],
                              route=int(re.search(r",Route(\d+),", route)[1]),
                              mount_translation=translation.tolist(), quat=quat.tolist(),
                              idle=idle.tolist(), aim=aim.tolist())}


def motion(gun, mounts):
    # Archive paths in the provenance manifest refer to old scratch tracks.
    # Re-key by actual package and motion role. Never resolve "file" on disk.
    m, imported = read("tracks_manifest.json"), read("ue_import_receipt.json")
    by_name = {}
    for group in ("clips", "grips"):
        published = {c["ue_path"]: c for c in imported.get(group, [])}
        for clip in m.get(group, []):
            row = published.pop(clip["ue_path"])
            if clip["frames"] != row["keys"] or row["fps"] != m["fps"]:
                raise ValueError(clip["asset_name"])
            by_name[clip["asset_name"]] = {k: v for k, v in clip.items() if k not in ("file", "asset_name")}
        if published:
            raise ValueError(published)
    out = {"weapon": gun, "fps": m["fps"], "clips_and_grips": by_name}
    if gun == "ue_svd":
        tree = ast.parse(text("convert_tracks.py"))
        families = next(ast.literal_eval(t.value) for t in tree.body if isinstance(t, ast.Assign)
                        and getattr(t.targets[0], "id", "") == "MODSTOCK_CLIP_FAMILIES")
        raw = read("melee_grasps_6stocks.json")
        anchor = read("melee_grasps_v2.json")["rh_melee_factory"]
        body = np.asarray(anchor["hand_in_wpn_bl1x"])
        offsets = {}
        for family, key in families:
            pose = raw[key]
            hand = np.asarray(pose["hand_in_wpn_bl1x"])
            if pose["finger_locals"] != anchor["finger_locals"] or not np.array_equal(hand[:3,:3], body[:3,:3]):
                raise ValueError(family)
            offsets[family] = (hand[:3,3] - body[:3,3]).tolist()
        for row in by_name.values():
            role = row.get("name", "")
            if role.startswith("melee_"):
                row["contact"] = next((fam for fam in offsets if role.startswith("melee_"+fam+"_")), "factory")
        out["stock_hand"] = {"factory": anchor, "translation_deltas_cm": offsets}
        out["fast_mag_mounts"] = m["fast_mag_mounts"]
        # Historical shared donor preserved independently of the six MW19 stock seats.
        hand = np.asarray(read("fitted_contact.json")["hand_in_root"], dtype=np.float32)
        hand[:3, 3] += np.asarray(read("authoring.json")["charging_handle_root"], dtype=np.float32) - np.array(
            [-.0358, -.1694, .075], dtype=np.float32)
        fingers = {n:q for n,q in read("reference_poses.json")["ASH12"]["samples"]["140.4"]["basis"].items()
                   if n.endswith("_r") and n.startswith(("thumb","index","middle","ring","pinky"))}
        out["legacy_hook"] = dict(hand_in_root=hand.tolist(), finger_basis=fingers)
    elif gun == "ue_svch":
        sweeps = read("resonance_export.json")
        route = mounts["resonance"]
        if route["idle"] != sweeps["native_idle_cm"] or route["aim"] != sweeps["native_aim_cm"]:
            raise ValueError("SVCh resonance targets changed")
        controls = {}
        for row in sweeps["windows"]:
            clip, number = row["clip"], row["route"]
            if number != route["route"] or clip not in by_name:
                raise ValueError(clip)
            values = ",".join(f"{v:.6f}f" for v in row["window"])
            controls[clip] = '    {FName(TEXT("' + clip + '")),' + str(number) + ',' + values + '},'
        live = [v for v in text("ResonanceWindows.inl").splitlines() if '"A_SVCH_MW19_' in v]
        if sorted(live) != sorted(controls.values()):
            raise ValueError("SVCh window changes")
        (D / "Route13.inl").write_text("\n".join(controls.values()) + "\n", encoding="utf8")
        out["resonance_windows"] = len(live)
    else:
        # Use the actual production pose loader and immutable author inputs.
        tree = ast.parse(text("m24_contacts.py"))
        tree.body = [s for s in tree.body if isinstance(s, ast.FunctionDef) and s.name == "_load_pose_dict"]
        scope = dict(np=np, json=json)
        exec(compile(tree, "m24_contacts.py", "exec"), scope)
        poses = {}
        for name in ("project_m24_poses", "r2_solved_poses"):
            source = scope["_load_pose_dict"](D / (name + ".json"))
            for role, pose in source.items():
                key = name + "/" + role + "/"
                poses[key+"hand"] = pose["hand_in_ref"]
                if pose["el_in_ref"] is not None:
                    poses[key+"elbow"] = pose["el_in_ref"]
                for bone, local in pose["finger_locals"].items():
                    poses[key+bone] = local
            out[name] = sorted(source)
        np.savez(D / "M24Contacts.npz", **poses)
    return out


gun = sys.argv[-1]
matrix = attachments(gun)
record = dict(mounts=matrix, motion=motion(gun, matrix))
(D / "binding.json").write_text(json.dumps(record, indent=2, allow_nan=False), encoding="utf8")
