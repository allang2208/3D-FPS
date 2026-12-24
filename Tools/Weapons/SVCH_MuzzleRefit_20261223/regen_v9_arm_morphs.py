"""Regenerate the canonical 18 BareSkinV9 arm corrective morph payloads (SVD/SVCh family)
into F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/a0cd930b648e_regenerated.json
using the kept canonical BareSkinV9Rollout_20261017 pipeline + Snapshots + ClipsTrue."""
import json
import sys
from pathlib import Path
import numpy as np

R = Path(r"D:\FPS3D\FPSGAME\SourceAssets\BareSkinV9Rollout_20261017")
sys.path.insert(0, str(R))
from rollout import M4Source, load_snapshot
from transfer import M4Index, transfer, weld
from jc import Rig, Driver, grip_examples

pk = "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock"
plan = json.loads((R / "batch1.json").read_text(encoding="utf8"))
src = M4Source()
ix = M4Index(src)
t = load_snapshot(pk)
tr = transfer(t, ix)
X = tr["positions"]
T = np.array(t["triangles"])
w, n = weld(X)
P = np.zeros((n, 3))
P[w] = X
W = [dict(r) for r in t["weights"]]
for v, row in tr["weights"].items():
    W[int(v)] = row
Ww = [None] * n
for v in range(len(X)):
    Ww[w[v]] = W[v]
regw = np.zeros(n, int)
for i, tri in enumerate(T):
    for v in tri:
        regw[w[v]] = max(regw[w[v]], tr["region"][i])
sg = np.sign(
    np.einsum("ij,ij->", np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]]), np.array(t["normals"]).mean(axis=1))
) or 1.0
rig = Rig(P, w[T], Ww, regw, t["bones"], sg)
shapes, meta = rig.joint_keys(log=lambda *a: None)
cd = json.loads((R / "ClipsTrue" / "SVD.json").read_text(encoding="utf8"))
leader = load_snapshot(plan["viewmodels"]["SVD"])["bones"]
driver = Driver(leader)
HELD_SKIP = (
    "reload", "inspect", "sprint", "equip", "walk", "run", "turn", "jump", "land",
    "melee", "combat", "fire", "attack", "charge", "draw", "holster", "break",
    "hit", "enter", "exit", "preview", "before",
)
held = plan["held"].get("SVD") or [
    p for p, c in cd["clips"].items()
    if "frames" in c
    and (
        any(k in "_".join(p.split("/")[-1].lower().split("_")[2:]) for k in ("idle", "hold", "ready"))
        or "_".join(p.split("/")[-1].lower().split("_")[2:]) == "guard"
    )
    and not any(k in "_".join(p.split("/")[-1].lower().split("_")[2:]) for k in HELD_SKIP)
]
grips, gmeta = grip_examples(
    rig, driver, shapes, held, cd,
    log=lambda *a: None,
    existing=[n_ for n_ in shapes if n_.startswith("JC_Grip_")],
)
shapes.update(grips)

VN = np.zeros((len(X), 3))
for i, tri in enumerate(T):
    for c in range(3):
        VN[tri[c]] += tr["normals"][i, c]
VN /= np.maximum(np.linalg.norm(VN, axis=1, keepdims=True), 1e-12)
G0 = rig.vnormals(P)


def rotate(v, a, b):
    ax = np.cross(a, b)
    s = np.linalg.norm(ax)
    c = a @ b
    if s < 1e-9:
        return v
    ax /= s
    th = np.arctan2(s, c)
    return v * np.cos(th) + np.cross(ax, v) * np.sin(th) + ax * (ax @ v) * (1 - np.cos(th))


morph_rows = {}
for name, d in shapes.items():
    moved = np.linalg.norm(d, axis=1) > 0.012
    if not moved.any():
        continue
    G1 = rig.vnormals(P + d)
    rows = []
    for v in range(len(X)):
        if not moved[w[v]]:
            continue
        nn = rotate(VN[v], G0[w[v]], G1[w[v]])
        nn /= np.linalg.norm(nn)
        rows.append([int(t["vertex_ids"][v]), *map(float, X[v] + d[w[v]]), *map(float, nn)])
    morph_rows[name] = rows

out_path = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MuzzleRefit_20261223\a0cd930b648e_regenerated.json")
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(
    json.dumps(
        {
            "path": pk,
            "vertex_ids": [int(v) for v in t["vertex_ids"]],
            "positions": np.round(X, 6).tolist(),
            "morphs": morph_rows,
        }
    ),
    encoding="utf8",
)
print("MORPHS_REGEN_OK", len(morph_rows), json.dumps({k: len(v) for k, v in morph_rows.items()}), flush=True)
