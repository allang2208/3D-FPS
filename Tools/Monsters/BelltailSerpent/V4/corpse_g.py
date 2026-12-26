"""Fit a continuous octagonal XPBD cage to the UE surface of the serpent."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "V2"))
import paths

INPUTS = paths.RECEIPT.parent / "Closeout_V4_J_20261226/inputs"
OLD = INPUTS / "CorpseV3"
OUT = INPUTS / "CorpseG"
# Mesh Y, metres. Extra cuts at the mallet, the narrow tail and the jaw.
Y = np.array([-546.2, -526, -505, -485, -463, -445, -414, -381, -346, -317, -295,
              -277, -253, -225, -197, -169, -141, -112, -84, -56, -28, 0,
              30, 60, 90, 117, 145, 174, 193, 214, 236, 258, 278, 294.4]) * .01
ANGLES = np.arange(8)*np.pi/4
NORMAL = np.c_[np.cos(ANGLES), np.sin(ANGLES)]


def fit(p, slab):
    # Linear supports along Y keep each longitudinal face exactly planar.
    # A separate constraint on each edge prevents collapsed/concave rings.
    u = (p[:, 1]-Y[slab]) / np.diff(Y)[slab]
    n = len(Y)*8
    j = (slab[:, None]*8 + np.arange(8)).ravel()
    t = np.repeat(u, 8)
    # Only the upper envelope of each slab/direction constrains the fit.
    from scipy.spatial import ConvexHull
    support = (p[:, [0, 2]] @ NORMAL.T).ravel()
    keep = []
    order = np.argsort(j)
    for rows in np.split(order, np.flatnonzero(np.diff(j[order]))+1):
        points = np.c_[t[rows], support[rows]]
        keep.extend(rows[ConvexHull(points).vertices])
    a, b, d = j[keep], t[keep], support[keep]
    k = np.arange(n)
    m = len(a)
    rows = np.r_[np.arange(m), np.arange(m), m+k, m+k, m+k]
    cols = np.r_[a, a+8, k, k//8*8+(k-1)%8, k//8*8+(k+1)%8]
    coeff = np.r_[b-1, -b, np.full(n, np.sqrt(2)), -np.ones(2*n)]
    matrix = coo_matrix((coeff, (rows, cols)), shape=(m+n, n))
    # Prevent isolated spikes between samples from shouldering a whole head or mallet.
    bounds = np.ones((len(Y), 8))
    for lo, hi in ((-5.47, -4.63), (-1.41, 1.17), (1.74, 2.95)):
        region = p[(p[:, 1] >= lo) & (p[:, 1] <= hi)]
        bounds[(Y >= lo) & (Y <= hi)] = (region[:, [0, 2]] @ NORMAL.T).max(0) + .002
    result = linprog(np.ones(n), matrix, np.r_[-d-.001, np.full(n, -.024)],
                     bounds=np.c_[-np.ones(n), bounds.ravel()])
    if not result.success:
        raise ValueError(result.message)
    h = result.x.reshape(-1, 8)
    edges = np.stack([NORMAL, np.roll(NORMAL, -1, axis=0)], axis=1)
    corners = np.einsum("ijk,nik->nij", np.linalg.inv(edges), np.stack([h, np.roll(h, -1, axis=1)], -1))
    profile = np.concatenate([corners.mean(1, keepdims=True), corners], axis=1)
    return np.stack([profile[..., 0], np.broadcast_to(Y[:, None], profile.shape[:2]),
                     profile[..., 1]], -1).reshape(-1, 3)


def embed(points, stations, slab):
    tets = []
    ids = np.full((len(points), 4), -1)
    weights = np.zeros_like(ids, dtype=float)
    for i in range(len(Y)-1):
        index = np.flatnonzero(slab == i)
        for side in range(8):
            a = 9*i
            b, c = a+1+side, a+1+(side+1)%8
            for tet in [[a,b,c,c+9], [a,b,b+9,c+9], [a,a+9,b+9,c+9]]:
                corners = stations[tet]
                if np.linalg.det(corners[1:]-corners[0]) < 0:
                    tet[1], tet[2] = tet[2], tet[1]
                    corners = stations[tet]
                tets.append(tet)
                w = (points[index]-corners[0]) @ np.linalg.inv(corners[1:]-corners[0])
                w = np.c_[1-w.sum(1), w]
                inside = np.min(w, axis=1) >= -1.e-8
                ids[index[inside]] = tet
                weights[index[inside]] = w[inside]
                index = index[~inside]
        if len(index):
            raise ValueError((i, len(index), points[index[0]]))
    weights = np.maximum(weights, 0)
    weights /= weights.sum(1, keepdims=True)
    error = np.linalg.norm(np.einsum("ij,ijk->ik", weights, stations[ids])-points, axis=1)
    assert error.max() < 1.e-6 and np.min(ids) >= 0
    return ids, weights, tets


def margins(points, nodes):
    # Compare the support planes for flat, side and inverted sections.
    sections = {"hammer": (-5.47,-4.63), "tail": (-4.45,-3.17), "belly": (-1.4,1.17),
                "head": (1.74,2.95)}
    result = {}
    for key, (lo, hi) in sections.items():
        def support(v):
            sample = v[(v[:, 1] >= lo) & (v[:, 1] <= hi)]
            return (sample[:, [0, 2]] @ NORMAL.T).max(0)
        diff = (support(nodes)-support(points))*100
        result[key] = dict(below_cm=round(float(diff[6]), 2), max_padding_cm=round(float(diff.max()), 2))
    return result


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    v = np.fromfile(OLD/"surface.bin", dtype="<f4", offset=4).reshape(-1, 3)
    points = np.unique(v, axis=0).astype(float)
    slab = np.searchsorted(Y, points[:, 1], side="right")-1
    assert slab.min() == 0 and slab.max() == len(Y)-2
    nodes = fit(points, slab)
    ids, weights, tets = embed(points, nodes, slab)
    old = json.loads((OLD/"cage.json").read_text())
    # Keep only the bronze shell stiff. The narrower joint must still fold.
    metal = sorted({(a, b) for tet in tets for a in tet for b in tet
                    if a < b and max(nodes[a, 1], nodes[b, 1]) <= -4.85})
    cage = dict(coordinates="mesh_m", source=old["source"], spacing_m=.225,
                soft_node_count=len(nodes), nodes=nodes.tolist(), tetrahedra=tets, hardware=[],
                reinforced_edges=metal, collapse_in_place=True, unsupported_min_weight=.42,
                unsupported_source_bones=["spine_02", "spine_05", "abdomen_03", "abdomen_08",
                                          "tail_02", "tail_06", "tail_hammer_neck"])
    (OUT/"cage.json").write_text(json.dumps(cage, separators=(",", ":")), encoding="utf-8")
    records = np.c_[points, ids, weights, -np.ones(len(points)), np.zeros(len(points))]
    with (OUT/"embedding.bin").open("wb") as f:
        np.asarray(records.shape, dtype="<i4").tofile(f)
        records.astype("<f4").tofile(f)
    report = dict(nodes=len(nodes), tets=len(tets), embedded=len(points), reinforced=len(metal),
                  previous=margins(points, np.asarray(old["nodes"])), fitted=margins(points, nodes))
    (OUT/"authoring.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report)
