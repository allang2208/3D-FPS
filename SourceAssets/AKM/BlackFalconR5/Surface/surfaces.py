"""Black Falcon R5.3 finishes: procedural, tileable micro-surface per material family.

  BF_Coat     receiver / dust cover    matte cerakote: fine stipple, roughness ~0.62, dielectric
  BF_Steel    handguard (R5 override)  black hard-anodised aluminium: metal, dark base, brushed streaks
              along the gun axis (U), roughness ~0.40 (WS1: anodised = metal, base 0.02-0.04 linear)
  BF_ForeBand rail body, groove and slot walls: satin, roughness ~0.46 so slot walls catch light
  BF_Liner    slot backing / channel floors: near-black dark steel, roughness ~0.36, reads as a tube
              surface behind the vents rather than a flat painted card

No lighting is baked into albedo. All maps tile (FFT-filtered periodic noise).
"""
from io import BytesIO
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parents[4]
ART = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
FINISH_REVISION = "r5.3-procedural-black"
N = 1024
RNG = np.random.default_rng(20261204)


def field(sx, sy, seed):
    """Periodic gaussian-filtered noise, std-normalised; sx/sy are feature sizes in pixels."""
    white = np.random.default_rng(seed).standard_normal((N, N))
    fy = np.fft.fftfreq(N)[:, None]
    fx = np.fft.fftfreq(N)[None, :]
    filt = np.exp(-2 * (np.pi ** 2) * ((fx * sx) ** 2 + (fy * sy) ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * filt))
    return (out - out.mean()) / (out.std() + 1e-9)


def normal_from_height(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])          # OpenGL (+Y up)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return np.clip(np.rint((n * .5 + .5) * 255), 0, 255).astype(np.uint8)


def write_png(path, values):
    data = BytesIO()
    Image.fromarray(values).save(data, format="PNG")
    enc = data.getvalue()
    if not path.is_file() or path.read_bytes() != enc:
        tmp = path.with_name(path.name + "." + uuid4().hex)
        tmp.write_bytes(enc)
        tmp.replace(path)


def build(kind):
    low = field(180, 180, 11)                         # very soft mottling
    if kind == "stipple":                             # cerakote: isotropic fine stipple
        h = .7 * field(1.6, 1.6, 21) + .3 * field(4, 4, 22)
        return h, low, 1.0
    if kind == "brushed":                             # anodised aluminium: faint machining along U
        h = .7 * field(60, .9, 31) + .3 * field(2.5, 2.5, 32)
        return h, low, .5
    if kind == "satin":
        h = field(3, 3, 41)
        return h, low, .7
    h = field(5, 5, 51)                               # liner: almost smooth
    return h, low, .35


# name: (srgb tint, roughness, rough variation, metallic, surface kind, colour variation)
FINISH = {
    "BF_Coat": ((52, 55, 60), .62, .035, 0.0, "stipple", 1.6),
    "BF_Steel": ((50, 52, 56), .40, .025, 1.0, "brushed", 1.0),
    "BF_ForeBand": ((40, 42, 46), .46, .03, 0.0, "satin", 1.0),
    "BF_Liner": ((24, 25, 28), .36, .03, .55, "liner", .6),
}


def generate():
    out = ART / "R5/Surface"
    out.mkdir(parents=True, exist_ok=True)
    slots = {}
    for name, (tint, rough, rvar, metal, kind, cvar) in FINISH.items():
        h, low, nstr = build(kind)
        color = np.clip(np.rint(np.array(tint)[None, None, :] + (low * cvar + h * .15 * cvar)[:, :, None]), 0, 255).astype(np.uint8)
        orm = np.zeros((N, N, 3))
        orm[:, :, 0] = 255
        orm[:, :, 1] = np.clip((rough + rvar * (.6 * h + .4 * low)) * 255, 0, 255)
        orm[:, :, 2] = metal * 255
        orm = np.rint(orm).astype(np.uint8)
        nrm = normal_from_height(h, nstr * .12)
        entry = {}
        for role, values in (("BaseColor", color), ("NormalGL", nrm), ("ORM", orm)):
            path = out / f"T_{name}_R5_{role}.png"
            write_png(path, values)
            entry[role] = str(path)
        entry.update(normal_scale_baked=1.0, normal_scale=1.0, surface=kind,
                     sha256={r: hashlib.sha256(Path(entry[r]).read_bytes()).hexdigest() for r in ("BaseColor", "NormalGL", "ORM")},
                     mean_srgb_bytes=color.reshape(-1, 3).mean(0).round(2).tolist(),
                     mean_roughness_metallic=(orm[:, :, 1:].reshape(-1, 2).mean(0) / 255).round(4).tolist())
        slots[name] = entry
    meta = dict(finish_revision=FINISH_REVISION, slots=slots, materials=slots,
                basis="Reference rifle is matte black; procedural per-family micro surface, no baked lighting.",
                slot_use={"BF_Steel": "handguard skin (anodised aluminium) - R5 override of the shared R1 MI_BF_Steel"},
                normal_usage="OpenGL; apply at 1.0.")
    path = out / "finish-profile.json"
    tmp = path.with_name(path.name + "." + uuid4().hex)
    tmp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)
    return meta


if __name__ == "__main__":
    for k, v in generate()["slots"].items():
        print(k, v["mean_srgb_bytes"], v["mean_roughness_metallic"])
