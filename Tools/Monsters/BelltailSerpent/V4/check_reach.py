"""Offline G contact and prediction checks using the F readback, 42 x 96 cm player."""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "V2"))
import paths

OUT = paths.RECEIPT.parent / "Closeout_V4_J_20261226"
SRC = paths.PROJECT / "Source/FPSGAME/Monsters"
CPP = (SRC / "BelltailAttacks.cpp").read_text(encoding="utf-8")
SHRIEK = (SRC / "BelltailShriek.h").read_text(encoding="utf-8")
UE = json.loads((OUT / "inputs/ue_tracks.json").read_text(encoding="utf-8"))
SWEEP_RATE = float(re.search(r"SweepRate = ([\d.]+)f", (SRC/"BelltailSerpentLord.h").read_text()).group(1))
SCALE = float(re.search(r"AttackDistanceScale = ([\d.]+)f", (SRC / "MonsterCombatTuning.h")
                        .read_text(encoding="utf-8")).group(1))


def array(name):
    if name == "Mouth":
        text = re.search(r"FMouth Mouth\[\] = (.*?);", SHRIEK, re.S).group(1)
        return np.array(re.findall(r"\{(-?\d+),(-?\d+),(-?\d+),(-?\d+)\}", text), dtype=float)
    text = re.search(rf"(?:FFangPair|FVector) {name}\[\] = (.*?);", CPP, re.S).group(1)
    return np.array(re.findall(r"\{(-?\d+),(-?\d+),(-?\d+)\}", text), dtype=float)


def plan(clip, kind=None):
    move = "TailGroundSlam" if clip == "TailSlamDoubleBite" else clip
    match = re.search(rf"case EAttack::{move}:\s+return \{{\{{(.*?)\}},(.*?)\}}", CPP)
    aim, drive = match.groups()
    if kind in ("FirstFang", "SecondFang"):
        row = CPP.split("FAimWindow Bites[] = {")[1].split(";")[0]
        aim = re.findall(r"\{([^{}]+)\}", row)[int(kind == "SecondFang")]
    return [float(x.rstrip("f")) for x in (aim + "," + drive).split(",")]


def approach(clip):
    _, lock, _, _, _, _, end, base, advance, stop, _ = plan(clip)
    return base * SCALE, advance, stop, lock, end


def window(kind):
    if kind == "Shriek":
        return tuple(int(re.search(rf"int32 {key} = (\d+);", SHRIEK).group(1)) for key in ("First", "Last"))
    return tuple(map(int, re.search(rf"EContact::{kind},(\d+),(\d+),", CPP).groups()))


def track(kind, clip):
    first, last = window(kind)
    rows = [UE[clip][str(f)] for f in range(first - 1, last + 1)]
    if kind == "Sweep":
        actual = np.array([[r["hammer"], r["tip"]] for r in rows]).mean(1, keepdims=True)
        coded = array("Hammer")[:, None, :]
    else:
        actual = np.array([[r["left"], r["right"]] for r in rows])
        coded = array(kind).reshape(-1, 2, 3)
    assert actual.shape == coded.shape and np.max(abs(actual - coded)) <= .501, kind
    # Every sample lies on the cylindrical section: 3D segment distance to
    # the vertical axis is exactly the 2D distance to its projection here.
    assert coded[:, :, 2].min() >= 42 and coded[:, :, 2].max() <= 150
    return coded[:, :, :2], round(float(abs(actual - coded).max()), 3)


def contacts(kind, xy):
    """One row per crossed frame, one column per stationary or moving target."""
    clip, samples = tracks[kind]
    start, delta = samples[:-1, :, None, :], np.diff(samples, axis=0)[:, :, None, :]
    point = np.asarray(xy, dtype=float)
    if point.ndim == 3:  # varying per frame
        point = point[:, None, :, :]
    diff = point - start
    alpha = np.clip((diff * delta).sum(-1) / np.maximum(1e-9, (delta * delta).sum(-1)), 0, 1)
    gap = np.linalg.norm(diff - alpha[..., None] * delta, axis=-1)
    radius = 42 - 10 + (40 if kind == "Sweep" else 5)
    return ((gap <= radius) & (np.linalg.norm(point, axis=-1) <= approach(clip)[0])).any(axis=1)


def check_drops():
    mesh = np.load(paths.SAMPLES / "geometry.npz")
    ids, weights = mesh["ids"], mesh["w"]
    use = ids[np.arange(len(ids)), weights.argmax(1)] == 34
    v = np.c_[mesh["v"][use], np.ones(use.sum())]
    drops = {}
    for kind, clip in [("RearDrop", "CoilLunge"), ("SweepDrop", "TailHammerSweep"),
                       ("Slam", "TailSlamDoubleBite")]:
        first, _ = window(kind)
        folder = "Motion_V4_D_20261224" if kind == "Slam" else "Motion_V3_20261224"
        mat = np.load(paths.BASE / folder / "Samples" / (paths.PREFIX + clip + ".npz"))["mat"]
        def skin(f):
            return np.einsum("nijk,nk,ni->nj", mat[f, ids[use]], v, weights[use])
        p = skin(first)
        assert skin(first - 1)[:, 2].min() > 4 and p[:, 2].min() <= 4
        base = p[p[:, 2] < p[:, 2].min() + 4].mean(0)
        xy = np.rint([-base[1], -base[0]]).astype(int).tolist()
        assert re.search(rf"EContact::{kind},{first},[^{{]+\{{{xy[0]},{xy[1]},", CPP), kind
        drops[kind] = dict(frame=first, xy_cm=xy, clearance_cm=round(float(p[:, 2].min()), 2))
    return drops


def check_shriek():
    first, last = window("Shriek")
    points = []
    for f in range(first, last + 1):
        row = UE["SonicShriek"][str(f)]
        mid = np.mean([row["upper"], row["lower"]], axis=0)
        d = mid - row["pivot"]
        points.append([mid[0], mid[1], np.degrees(np.arctan2(d[1], d[0])), mid[2]])
    mouth = array("Mouth")
    assert np.max(abs(mouth - points)) <= .501
    limit = approach("SonicShriek")[0]
    def hit(frame, x, y):
        a, b, angle = mouth[frame - first, :3]
        d = np.array([x - a, y - b])
        normal = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
        return np.hypot(x, y) <= limit and d @ normal >= .882948 * np.linalg.norm(d)
    assert hit(34, 645, 0) and not hit(34, 646, 0)
    assert hit(43, 480, 330) and not hit(43, 480, -330)
    assert hit(64, 480, -330) and not hit(64, 480, 330)
    return dict(first=first, last=last, yaw_43_64_deg=mouth[[43-first, 64-first], 2].tolist())


def check_combo():
    # Planned recoil on level ground. No control inputs, resistance or obstructions.
    x = np.arange(230., 311.)
    xy = np.c_[x, np.zeros_like(x)]
    side = np.broadcast_to([0., 1.], xy.shape)
    def unit(d):
        return d / np.linalg.norm(d, axis=1, keepdims=True)
    for prev, kind in [("Slam", "FirstFang"), ("FirstFang", "SecondFang")]:
        rule = CPP.split(f"case EContact::{prev}:\n", 1)[1].split("break;", 1)[0]
        goal, minimum, maximum = map(float, re.search(
            r"Clamp\(([\d.]+)f - Range, ([\d.]+)f, ([\d.]+)f\)", rule).groups())
        direction = unit(xy) + (.38 * unit(xy - [286, -4]) if kind == "FirstFang" else -.12 * side)
        xy += unit(direction) * np.clip(goal - np.linalg.norm(xy, axis=1, keepdims=True), minimum, maximum)
        angle = np.arctan2(xy[:, 1], xy[:, 0]) + np.radians(plan("TailSlamDoubleBite", kind)[6])
        front = np.c_[np.cos(angle), np.sin(angle)]
        side = np.c_[-np.sin(angle), np.cos(angle)]
        assert contacts(kind, np.c_[(xy*front).sum(1), (xy*side).sum(1)]).any(0).all(), kind
    return len(x)


def check_lunge():
    limit, travel, stop, lock, end = approach("CoilLunge")
    first, last = window("Lunge")
    assert end < first
    speed = np.arange(526.)
    initial = limit - 35 + travel - .33 * speed
    _, _, peak, strength, cap, *_, extra = plan("CoilLunge")
    lead = np.minimum(cap, speed * strength * (peak - lock) / 60)
    drive = np.clip(initial + lock / 60 * speed + lead - stop, 0, travel + np.minimum(lead, extra))
    x = initial + np.arange(first, last + 1)[:, None] * speed / 60 - drive
    assert (initial > 445).all() and contacts("Lunge", np.stack([x, 0*x], axis=-1)).any(0).all()
    assert not contacts("Lunge", np.c_[initial, 0*speed]).any()  # no movement, no extended hit
    return len(speed)


def moving(kind, clip, distance, speed, motion, old=False, reverse=False, move_after=0):
    """Open level ground; begin each wind-up facing the target. No pathing/physics."""
    values = plan(clip, kind)
    begin, lock, peak, strength, cap, turn = values[:6]
    bias = values[6] if len(values) == 12 else 0
    _, base, advance, stop, extra = values[-5:]
    if old:
        lock = dict(Bite=20, Sweep=26, Slam=50, Lunge=21, Shriek=26,
                    FirstFang=begin, SecondFang=begin)[kind]
        strength, turn, bias = 0, 550, 0
    rate = 60 * (SWEEP_RATE if kind == "Sweep" else 1)
    first, last = window(kind)
    time = np.arange(int(begin), last + 1) - begin
    s = np.maximum(0, time + begin - max(begin, move_after)) * speed / rate
    if reverse:
        s[time > lock-begin] = 2*(lock-begin)*speed/rate - s[time > lock-begin]
    if motion == "circle":
        pos = distance * np.c_[np.cos(s/distance), np.sin(s/distance)]
        vel = speed * np.c_[-np.sin(s/distance), np.cos(s/distance)]
    else:
        pos = np.c_[0*s+distance, s]
        vel = np.c_[0*s, 0*s+speed]
    vel[time+begin < move_after] = 0
    yaw = 0.
    for i in range(1, int(lock-begin)+1):
        point = pos[i] + vel[i]*min(cap/abs(speed), strength*(peak-begin-i)/rate)
        delta = np.arctan2(point[1], point[0]) + np.radians(bias) - yaw
        yaw += np.clip(delta, -np.radians(turn)/rate, np.radians(turn)/rate)
    forward = np.array([np.cos(yaw), np.sin(yaw)])
    drive = 0
    if advance:
        at_lock = pos[int(lock-begin)] @ forward
        lead = max(0, min(extra, point @ forward - at_lock))
        if old and kind == "Lunge":
            lead = np.clip(vel[int(lock-begin)] @ forward, 0, 525)*.40
            point = pos[int(lock-begin)] + lead*forward
        drive = np.clip(point @ forward - stop, 0, advance + lead)
    local = pos[int(first-begin):] @ np.stack([forward, [-forward[1], forward[0]]]).T - [drive, 0]
    if kind == "Slam":
        return bool((np.linalg.norm(local - [286, -4], axis=1) <= 205+42).any())
    if kind == "Shriek":
        mouth = array("Mouth")[:, :3]
        ray = local - mouth[:, :2]
        angle = np.radians(mouth[:, 2])
        dot = (ray * np.c_[np.cos(angle), np.sin(angle)]).sum(1)
        return bool(((dot >= .882948*np.linalg.norm(ray, axis=1)) &
                     (np.linalg.norm(local, axis=1) <= base*SCALE)).any())
    return bool(contacts(kind, local[:, None, :]).any())


def check_prediction():
    cases = [("Bite", "FangBite", 290), ("Sweep", "TailHammerSweep", 300),
             ("Lunge", "CoilLunge", 500), ("Slam", "TailSlamDoubleBite", 290),
             ("FirstFang", "TailSlamDoubleBite", 278), ("SecondFang", "TailSlamDoubleBite", 288),
             ("Shriek", "SonicShriek", 510)]
    result = {}
    for kind, clip, distance in cases:
        runs = {}
        for motion in ["circle", "straight"]:
            for speed in [337.5, 525]:
                def hits(old):
                    return sum(moving(kind, clip, distance, sign*speed, motion, old) for sign in (-1, 1))
                runs[f"{motion}_{speed}"] = dict(F=hits(True), G=hits(False))
        assert runs["circle_337.5"]["G"] == 2, (kind, runs)
        result[kind] = dict(start_cm=distance, hits_out_of_two_directions=runs)
    assert not any(moving("Bite", "FangBite", 290, v, "circle", reverse=True) for v in (-337.5, 337.5))
    # F80 plus the full 0.75 s stun. Central target, no input until release.
    assert all(moving("SecondFang", "TailSlamDoubleBite", 288, v, "straight", move_after=125)
               for v in (-337.5, 337.5))
    return result


def check_openers():
    limits = {}
    for clip, expected in [("FangBite", 322), ("CoilLunge", 648), ("TailHammerSweep", 365),
                           ("TailSlamDoubleBite", 310), ("SonicShriek", 610)]:
        limit, advance, stop, _, _ = approach(clip)
        start = limit - 35 + advance
        assert start == expected, clip
        limits[clip] = start
        if clip in ("FangBite", "TailSlamDoubleBite"):
            assert advance == 0
        if clip == "TailHammerSweep":
            x = np.arange(230., start + 1)
            moved = x - np.clip(x - stop, 0, advance)
            assert contacts("Sweep", np.c_[moved, x*0]).any(0).all()
            assert not contacts("Sweep", [[start, 0]]).any()
    return limits


if __name__ == "__main__":
    # Stop if the C++ assumptions used in the geometric reconstruction change.
    for rule in ("Range - 35.f", "FMath::Min(10.f, Radius * .25f)", "Hammer[I+1], 40.f",
                 "Track[I+1].Left, 5.f", "Track[I+1].Right, 5.f", ">= .882948",
                 "Dist > 445.", ".33f * Retreat", "MonsterSpellAim::PredictTargetPosition",
                 "Drive.MaxAdvance + Lead", "525.f * Remaining"):
        assert rule in CPP, rule
    report = {"scope": "UE pose readback + offline geometry; no gameplay or network simulation"}
    tracks = {}
    for kind, clip, edge in [("Bite", "FangBite", 357), ("Lunge", "CoilLunge", 423),
                             ("FirstFang", "TailSlamDoubleBite", 321), ("SecondFang", "TailSlamDoubleBite", 315),
                             ("Sweep", "TailHammerSweep", 360)]:
        samples, error = track(kind, clip)
        tracks[kind] = clip, samples
        x = np.arange(0, 501)
        hits = np.flatnonzero(contacts(kind, np.c_[x, x*0]).any(0))
        assert hits[-1] == edge and np.all(np.diff(hits) == 1), (kind, hits[-1])
        if kind != "Sweep":
            assert not contacts(kind, np.array([[285, -75], [285, 75]])).any()
        report[kind] = dict(max_axis_cm=int(hits[-1]), max_coordinate_error_cm=error)
    assert not contacts("Bite", np.array([[322 + 100 * f / 60, 0] for f in range(30, 35)])[:, None]).any()
    report.update(openers_cm=check_openers(), drops=check_drops(), shriek=check_shriek(), combo_positions=check_combo(),
                  retreat_speeds=check_lunge(), prediction=check_prediction())
    text = json.dumps(report, indent=2)
    (OUT / "reach.json").write_text(text + "\n", encoding="utf-8")
    print({k:v for k,v in report.items() if k != "prediction"})
    for k, v in report["prediction"].items():
        print(k, v["hits_out_of_two_directions"])
