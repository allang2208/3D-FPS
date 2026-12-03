"""Build only the tiling finishes used by the Black Falcon R4 game exterior."""
from io import BytesIO
import hashlib
import json
from uuid import uuid4

import numpy as np
from PIL import Image


FINISH_REVISION = "photo-window-02"
FINISH = {
    # sRGB means, roughness, metallic, roughness scatter relative to the coat.
    "BF_Coat": ((112., 124., 135.), .59, .034, 1.00, .80),
    "BF_ForeBand": ((75., 80., 89.), .56, .095, .70, .33),
    "BF_Liner": ((124., 132., 140.), .36, .16, .90, .23),
}


def liner_field(grain, masks, rough_variation, metallic_variation):
    """A single UV island across the recessed backing, and a separate lane for the two folds."""
    h, w = grain.shape[:2]
    u = 54. + 361. * (np.arange(w)[None, :] + .5) / w
    v = 95. + 120. * (np.arange(h)[:, None] + .5) / h

    def fade(a, b, x):
        t = np.clip((x-a)/(b-a), 0., 1.)
        return t*t*(3.-2.*t)

    # The middle of the backing picks up a soft bounce. The underside, circular
    # reveals and the shaded wall behind the first folded tab stay charcoal.
    row = fade(159., 168., v) * (1.-fade(175., 183., v))
    bounce = row * (.12 + .88 * fade(170., 192., u))
    bounce *= 1. - .20 * fade(333., 369., u)
    fold = 1. - fade(105., 109., v)
    tint = (np.array([36., 41., 47.]) +
            np.array([51., 54., 56.]) * bounce[:, :, None] +
            np.array([93., 96., 98.]) * fold[:, :, None])
    base = np.clip(np.rint(tint + grain*.55), 0, 255).astype(np.uint8)
    packed = masks.copy()
    packed[:, :, 0] *= .67 + .26*bounce + .30*fold
    packed[:, :, 1] = 255*(.68 - .18*bounce - .32*fold) + .65*rough_variation
    packed[:, :, 2] = 255*(.07 + .045*bounce + .09*fold) + metallic_variation
    return base, np.clip(np.rint(packed), 0, 255).astype(np.uint8)


def generate(art, names):
    output = art / "R4/Surface"
    output.mkdir(parents=True, exist_ok=True)
    base = np.array(Image.open(art / "R1/Surface/T_BF_Coat_BaseColor.png").convert("RGB")).astype(float)
    mask = np.array(Image.open(art / "R2/Finish/T_BF_Coat_R2_ORM.png").convert("RGB")).astype(float)
    normal = np.asarray(Image.open(art / "R2/Finish/T_BF_Coat_R2_NormalGL.png").convert("RGB")).astype(float) / 127.5 - 1.
    grain = base - base.mean(axis=(0, 1))
    rough_variation = mask[:, :, 1] - mask[:, :, 1].mean()
    metallic_variation = mask[:, :, 2] - mask[:, :, 2].mean()
    result = {}
    for name in names:
        tint, rough, metal, scatter, normal_scale = FINISH[name]
        color = np.clip(np.rint(tint + grain * .72), 0, 255).astype(np.uint8)
        packed = mask.copy()
        packed[:, :, 1] = rough * 255 + scatter * rough_variation
        packed[:, :, 2] = metal * 255 + metallic_variation
        packed = np.clip(np.rint(packed), 0, 255).astype(np.uint8)
        if name == "BF_Liner":
            color, packed = liner_field(grain, mask, rough_variation, metallic_variation)
        result[name] = {}
        # The GLB's normal texture uses normalScale. Bake its X/Y slope for
        # the project's texture-only shared UE master instead of forking it.
        detail = normal.copy()
        detail[:, :, :2] *= normal_scale
        detail /= np.linalg.norm(detail, axis=2, keepdims=True)
        detail = np.clip(np.rint((detail * .5 + .5) * 255), 0, 255).astype(np.uint8)
        for role, values in (("BaseColor", color), ("NormalGL", detail), ("ORM", packed)):
            path = output / f"T_{name}_R4_{role}.png"
            data = BytesIO()
            Image.fromarray(values).save(data, format="PNG")
            encoded = data.getvalue()
            if not path.is_file() or path.read_bytes() != encoded:
                tmp = path.with_name(path.name + "." + uuid4().hex)
                tmp.write_bytes(encoded)
                tmp.replace(path)
            result[name][role] = str(path)
        result[name]["normal_scale_baked"] = normal_scale
        result[name]["normal_scale"] = normal_scale
        result[name]["dcc_normal_source"] = str(art / "R2/Finish/T_BF_Coat_R2_NormalGL.png")
        result[name]["sha256"] = {role: hashlib.sha256(open(result[name][role], "rb").read()).hexdigest()
                                  for role in ("BaseColor", "NormalGL", "ORM")}
        result[name]["mean_srgb_bytes"] = color.mean(axis=(0, 1)).round(3).tolist()
        result[name]["mean_roughness_metallic"] = (packed[:, :, 1:].mean(axis=(0, 1)) / 255).round(4).tolist()
    return result


def publish_profile(art):
    slots = generate(art, FINISH)
    metadata = dict(finish_revision=FINISH_REVISION, slots=slots, materials=slots,
                    liner_uv="Photo-space projection, horizontal [54,415], vertical [95,215]; separate 2–8% height lane for the two satin folds.",
                    normal_usage="OpenGL. The per-slot NormalGL image already includes its normal scale; apply it at scale 1.0. Alternatively use dcc_normal_source with normal_scale.")
    path = art / "R4/Surface/finish-profile.json"
    tmp = path.with_name(path.name + "." + uuid4().hex)
    tmp.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)
    return metadata
