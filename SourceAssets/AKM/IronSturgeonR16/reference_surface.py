"""Repack the archived Red Ridge artwork and signed relief onto the original R7 UVs."""
import argparse
import ast
import hashlib
import json
import runpy
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
AKM = HERE.parent
ARCHIVE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon")
SIZE = (4096, 1024)
ROLES = ("BaseColor", "ORM", "Coat", "NormalGL", "Height16")
R7_RECIPE = AKM / "IronSturgeonR7" / "reference_finish.py"
R7_SHAPE = AKM / "IronSturgeonR7" / "build_exterior.py"
R14_LAYOUT = AKM / "IronSturgeonR13" / "receiver_layout.py"


def filename(role):
    return f"RR_{role}.png"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_maps(folder, roles, size, crop=None):
    maps = {}
    for role in roles:
        path = folder / filename(role)
        with Image.open(path) as image:
            if image.size != size:
                raise ValueError(f"{path} has dimensions {image.size}, expected {size}")
            maps[role] = np.array(image.crop(crop) if crop else image)
    return maps


def flank_pixels(px, py):
    return ((py - 240) * SIZE[1] / 543).astype(int), (px * SIZE[0] / 2172).astype(int)


def data_at(maps, rows, cols, selection):
    def sample(role):
        return maps[role][rows, cols][selection].astype(float)

    color = sample("BaseColor")
    orm = sample("ORM") / 255
    coat = sample("Coat") / 255
    normal = sample("NormalGL") / 127.5 - 1
    angle = np.rad2deg(np.arctan2(np.hypot(normal[:, 0], normal[:, 1]), normal[:, 2]))
    return {
        "samples": int(selection.sum()),
        "mean_srgb8": np.round(color.mean(axis=0), 2).tolist(),
        "red_srgb8_p10_p90": np.round(np.percentile(color[:, 0], [10, 90]), 2).tolist(),
        "roughness": round(float(orm[:, 1].mean()), 4),
        "metallic": round(float(orm[:, 2].mean()), 4),
        "clearcoat": round(float(coat[:, 0].mean()), 4),
        "coat_roughness": round(float(coat[:, 1].mean()), 4),
        "normal_tilt_p90_deg": round(float(np.percentile(angle, 90)), 3),
    }


def material_mask(maps, rows, cols, finish):
    _, _, metal, coat, _ = finish
    return ((maps["ORM"][rows, cols, 2] == round(255 * metal))
            & (maps["Coat"][rows, cols, 0] == round(255 * coat)))


def front_chart_pixels(px, py, layout, stations):
    # R7's lateral projection back to donor Y/Z, then the R14 forward side chart.
    # R14 stretched the geometry after charting these stations. Its UVs followed the mesh.
    def lookup(name):
        return np.interp(px, *np.array(stations[name]).T)

    fraction = np.clip((py - lookup("TOP")) / (lookup("BOTTOM") - lookup("TOP")), 0, 1)
    z = .0290 + (400 - py) * .00035 + lookup("EASE_Z") * (1 - .46 * fraction)
    y = -.515 + (px - 39) * (.665 / 2092)
    u0, u1, v0, v1 = layout["SIDE"]
    u = u0 + (u1-u0) * (y - layout["NOSE"]) / (layout["JOIN"] - layout["NOSE"])
    v = v0 + (v1-v0) * (z - layout["HEM"]) / layout["HEIGHT"]
    return ((1-v) * layout["H"]).astype(int), (u * layout["W"]).astype(int)


def surface_evidence(result, originals, foundation):
    palette = runpy.run_path(str(R7_RECIPE))["PALETTE"]
    py, px = np.mgrid[307:480, 1016:2041]
    rows, cols = flank_pixels(px, py)
    materials = {}
    for name, finish in palette.items():
        selection = material_mask(result, rows, cols, finish)
        materials[name] = data_at(result, rows, cols, selection)
        materials[name]["r7_normal_tilt_p90_deg"] = data_at(
            originals, rows, cols, selection)["normal_tilt_p90_deg"]

    layout = runpy.run_path(str(R14_LAYOUT))
    stations = {}
    for stmt in ast.parse(R7_SHAPE.read_text(encoding="utf8")).body:
        if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            if name in ("TOP", "BOTTOM", "EASE_Z"):
                stations[name] = ast.literal_eval(stmt.value)
    pairs = []
    for material, bounds in (
            ("carbon", (214, 355, 280, 372)),
            ("garnet", (217, 407, 289, 448)),
            ("copper", (380, 390, 500, 432)),
            ("carbon", (647, 302, 767, 330)),
            ("garnet", (647, 404, 767, 448))):
        x0, y0, x1, y1 = bounds
        py, px = np.mgrid[y0:y1, x0:x1]
        rows, cols = flank_pixels(px, py)
        selection = material_mask(result, rows, cols, palette[material])
        r14_rows, r14_cols = front_chart_pixels(px, py, layout, stations)
        pairs.append({
            "r6_art_rectangle_xyxy_exclusive": bounds, "r7_finish": material,
            "r14_side_at_corresponding_donor_yz": data_at(foundation, r14_rows, r14_cols, selection),
            "r16_registered_overlay": data_at(result, rows, cols, selection),
        })
    return materials, pairs


def build(archive):
    old = archive / "R7_Model02" / "Textures"
    relief = archive / "R8_HexRelief_Final" / "Textures"
    base = archive / "R14_LongExterior" / "Textures"
    target = archive / "R16_LayeredReturn"
    out = target / "Textures"
    out.mkdir(parents=True, exist_ok=True)

    originals = read_maps(old, ROLES[:-1], SIZE)
    top = read_maps(relief, ROLES, (SIZE[0], 2*SIZE[1]), (0, 0, *SIZE))
    # The two independent archives have identical colour/material registration.
    for role, channels in (("BaseColor", 3), ("ORM", 3), ("Coat", 2)):
        if not np.array_equal(originals[role][:, :, :channels], top[role][:, :, :channels]):
            raise ValueError(f"R8 upper {role} diverges from R7 registration or pigments")
    height = top["Height16"]
    if height.dtype != np.uint16:
        raise ValueError("The R8 relief master must be single-channel 16-bit")
    packed_height = ((height.astype(np.uint32) + 128) // 257).astype(np.uint8)
    if not np.array_equal(top["Coat"][:, :, 2], packed_height):
        raise ValueError("R8 Coat.B and the signed height master diverge")
    result = dict(top, BaseColor=originals["BaseColor"], ORM=originals["ORM"])
    materials, pairs = surface_evidence(result, originals, read_maps(base, ROLES[:-1], (4096, 2048)))
    reports = {}
    with TemporaryDirectory(prefix=".reference_", dir=out) as pending:
        staging = Path(pending)
        for role in ROLES:
            dest = staging / filename(role)
            if role in ("BaseColor", "ORM"):
                source = old / dest.name
                shutil.copyfile(source, dest)
            else:
                source = relief / dest.name
                Image.fromarray(result[role]).save(dest, compress_level=5)
            reports[role] = dict(file="Textures/" + dest.name, bytes=dest.stat().st_size,
                                 sha256=digest(dest), archive=source.as_posix(), source_sha256=digest(source))
        record = {
            "revision": "R16_LayeredReturn", "slot": "RR_ReferenceLayers",
            "dimensions": SIZE, "recipe": Path(__file__).resolve().as_posix(),
            "roles": reports, "height_bits": 16, "height_neutral_u16": 32768,
            "registration": {
                "side_uv": ["px / 2172", "1 - (py - 240) / 543"],
                "return_uv_bands": {"weave": [.327, .495], "garnet": [.204, .327],
                                    "copper": [.132, .204], "graphite": [.057, .132], "ruby": [0, .057]},
                "r8_uv_for_r7": ["u", "0.5 + 0.5 * v"],
                "r8_raster_crop_xyxy_exclusive": [0, 0, *SIZE],
                "max_pixel_error_r7_base_orm_coat_rg": 0, "height8_packing_max_error_u8": 0,
            },
            "channels": {
                "BaseColor": "sRGB", "ORM": ["AO", "roughness", "metallic"],
                "Coat": ["clearcoat", "clearcoat roughness", "linear height"],
                "NormalGL": "linear OpenGL tangent normal, flip green once at UE texture import",
                "Height16": "linear authoring master, Coat.B = round(Height16 / 257)",
            },
            "reference_side_samples": materials,
            "reference_side_sample_region": "R6 plate x=1016..2040, y=307..479; select R7 class by ORM.B and Coat.R",
            "registered_front_samples": pairs,
            "sample_note": "Nearest texture texels on the archived donor side. Values are shader inputs, not screen brightness.",
            "reference_r7_capture": "F:/FPSGAMEData/ArtReviews/AKMIronSturgeon/R7-ReferenceFinal/AKM-RedRidge-Reference-vs-UE.png",
            "r15_material_receipt": (AKM / "IronSturgeonR15/UEImport/import_receipt.json").as_posix(),
            "r14_art_receipt": (base.parent / "long_finish_ready.json").as_posix(),
            "imported_into_ue_by_recipe": False,
        }
        marker = staging / "reference_surface_ready.json"
        marker.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
        for role in ROLES:
            (staging / filename(role)).replace(out / filename(role))
        marker.replace(target / marker.name)
    print(target / "reference_surface_ready.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    build(parser.parse_args().archive)
