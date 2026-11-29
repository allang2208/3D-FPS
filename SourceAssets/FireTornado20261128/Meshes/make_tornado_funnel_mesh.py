"""Generate R2 multi-shell helical Fire Tornado funnel & heat-haze envelope OBJ meshes.

Outputs (D:/FPS3D/FPSGAME/SourceAssets/FireTornado20261128/Meshes/):
  1. SM_FireTornadoFunnel.obj
     Unit dimensions (scaled dynamically at runtime by Radius / 160 and Height / 420):
       - Shell 1 (inner_core): tight fast-twisting incandescent thermal spine
       - Shell 2 (mid_wall): ground suction collar flare -> tight spinning neck -> wide roaring bell
       - Shell 3 (outer_whip): dramatic 4-lobed spiral flame curtains breaking geometric cone silhouette
  2. SM_FireTornadoHeatHaze.obj
     Smooth outer thermal distortion shell enclosing the fire column for refractive heat shimmer.
"""
import math
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
FUNNEL_OBJ = OUT_DIR / "SM_FireTornadoFunnel.obj"
HAZE_OBJ = OUT_DIR / "SM_FireTornadoHeatHaze.obj"


def shell_radius(v: float, kind: str) -> float:
    if kind == "inner":
        # Tight fiery core column with gentle waist pinch and upper flare
        base = 34.0
        top = 114.0
        flare = math.pow(v, 0.80)
        pinch = 1.0 - 0.16 * math.sin(v * math.pi) * (1.0 - 0.55 * v)
        foot = 24.0 * math.exp(-((v / 0.085) ** 2))
        return (base + (top - base) * flare) * pinch + foot
    if kind == "mid":
        # Classic tornado silhouette: wide ground suction skirt -> tight waist -> wide bell crown
        body = 46.0 + (182.0 - 46.0) * math.pow(v, 0.82)
        pinch = 1.0 - 0.14 * math.exp(-(((v - 0.17) / 0.11) ** 2))
        suction_skirt = 78.0 * math.exp(-((v / 0.095) ** 2))
        return body * pinch + suction_skirt
    if kind == "outer":
        # Sweeping outer flame curtains communicating true damage footprint & violent rotation
        body = 66.0 + (198.0 - 66.0) * math.pow(v, 0.74)
        pinch = 1.0 - 0.10 * math.exp(-(((v - 0.18) / 0.12) ** 2))
        suction_skirt = 84.0 * math.exp(-((v / 0.105) ** 2))
        return body * pinch + suction_skirt
    # Heat-haze smooth envelope enclosing the full vortex
    body = 96.0 + (226.0 - 96.0) * math.pow(v, 0.76)
    suction_skirt = 76.0 * math.exp(-((v / 0.11) ** 2))
    return body + suction_skirt


def build_shell(
    verts, uvs, norms, faces,
    kind: str, rings: int, segs: int, height: float, twist_turns: float,
    lobes: int, lobe_amp: float, lobe_phase: float, sway_amp: float, sway_phase: float,
    v_start: float = 0.0,
):
    v_off = len(verts) + 1
    vt_off = len(uvs) + 1
    vn_off = len(norms) + 1

    for r in range(rings + 1):
        v = r / rings
        z = (v_start + (1.0 - v_start) * v) * height
        rad = shell_radius(v, kind)

        # Organic tornadic S-bend anchored strictly at v=0 (ground contact)
        sway_env = math.sin(v * math.pi) * (0.35 + 0.65 * v)
        wobble_x = math.sin(v * math.pi * 2.1 + sway_phase) * sway_amp * sway_env
        wobble_y = math.cos(v * math.pi * 1.65 + sway_phase + 0.9) * sway_amp * 0.82 * sway_env

        dv = 0.01
        r0 = shell_radius(max(0.0, v - dv), kind)
        r1 = shell_radius(min(1.0, v + dv), kind)
        dr_dz = (r1 - r0) / (max(1e-4, min(1.0, v + dv) - max(0.0, v - dv)) * height)

        for s in range(segs + 1):
            u = s / segs
            ang = u * math.tau + v * twist_turns * math.tau

            # Asymmetric fluted spiral ridges so silhouette looks like raging flame ribbons
            lobe_wave = math.sin(u * math.tau * lobes + v * math.tau * 1.6 + lobe_phase)
            lobe_wave2 = 0.42 * math.cos(u * math.tau * (lobes + 2) - v * math.tau * 1.1 + lobe_phase * 1.7)
            rib_env = 0.28 + 0.72 * math.sin(min(1.0, v * 1.15) * math.pi * 0.5)
            rr = rad * (1.0 + lobe_amp * rib_env * (lobe_wave + lobe_wave2))

            ca, sa = math.cos(ang), math.sin(ang)
            x = ca * rr + wobble_x
            y = sa * rr + wobble_y

            nx, ny, nz = ca, sa, -dr_dz
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

            verts.append((x, y, z))
            uvs.append((u, v))
            norms.append((nx, ny, nz))

    stride = segs + 1
    for r in range(rings):
        for s in range(segs):
            i00 = r * stride + s
            i10 = i00 + 1
            i01 = (r + 1) * stride + s
            i11 = i01 + 1
            faces.append((v_off + i00, v_off + i10, v_off + i11, vt_off + i00, vt_off + i10, vt_off + i11, vn_off + i00, vn_off + i10, vn_off + i11))
            faces.append((v_off + i00, v_off + i11, v_off + i01, vt_off + i00, vt_off + i11, vt_off + i01, vn_off + i00, vn_off + i11, vn_off + i01))


def write_obj(path: Path, header: str, obj_name: str, mtl_name: str, verts, uvs, norms, faces) -> None:
    lines = [f"# {header}\n", f"o {obj_name}\n", f"usemtl {mtl_name}\n"]
    for x, y, z in verts:
        lines.append(f"v {x:.4f} {y:.4f} {z:.4f}\n")
    for u, v in uvs:
        lines.append(f"vt {u:.5f} {v:.5f}\n")
    for nx, ny, nz in norms:
        lines.append(f"vn {nx:.5f} {ny:.5f} {nz:.5f}\n")
    for a, b, c, ta, tb, tc, na, nb, nc in faces:
        lines.append(f"f {a}/{ta}/{na} {b}/{tb}/{nb} {c}/{tc}/{nc}\n")
    path.write_text("".join(lines), encoding="utf-8")
    print(f"MESH_WRITTEN {path} verts={len(verts)} tris={len(faces)}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. R2 Hero Triple-Shell Fluted Fire Funnel
    fv, fuv, fn, ff = [], [], [], []
    build_shell(fv, fuv, fn, ff, "inner", rings=30, segs=36, height=410.0, twist_turns=2.10,
                lobes=3, lobe_amp=0.10, lobe_phase=0.0, sway_amp=10.0, sway_phase=0.0)
    build_shell(fv, fuv, fn, ff, "mid", rings=34, segs=40, height=428.0, twist_turns=1.45,
                lobes=3, lobe_amp=0.115, lobe_phase=1.15, sway_amp=14.0, sway_phase=0.75)
    build_shell(fv, fuv, fn, ff, "outer", rings=28, segs=36, height=442.0, twist_turns=1.08,
                lobes=4, lobe_amp=0.145, lobe_phase=2.35, sway_amp=18.0, sway_phase=1.60)
    write_obj(
        FUNNEL_OBJ,
        "SM_FireTornadoFunnel R2 triple-shell fluted helical vortex mesh (units=cm)",
        "FireTornadoFunnel",
        "M_FireTornadoFunnel",
        fv, fuv, fn, ff,
    )

    # 2. R2 Outer Heat-Haze Refraction Envelope
    hv, huv, hn, hf = [], [], [], []
    build_shell(hv, huv, hn, hf, "haze", rings=18, segs=28, height=455.0, twist_turns=0.70,
                lobes=2, lobe_amp=0.025, lobe_phase=0.4, sway_amp=8.0, sway_phase=0.5)
    write_obj(
        HAZE_OBJ,
        "SM_FireTornadoHeatHaze R2 smooth refractive distortion shell (units=cm)",
        "FireTornadoHeatHaze",
        "M_FireTornadoHeatHaze",
        hv, huv, hn, hf,
    )


if __name__ == "__main__":
    main()
