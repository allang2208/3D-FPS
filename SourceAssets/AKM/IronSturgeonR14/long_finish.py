"""Bake the lengthened Red Ridge decorative shell into the existing R13 UV atlas."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cv2 as cv
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "IronSturgeonR13"))
from length_layout import PANELS, long_y, longitudinal_scale
import receiver_finish as receiver

base = receiver.base
NOSE, JOIN = receiver.NOSE, receiver.JOIN
SIDE, CROWN = receiver.SIDE, receiver.CROWN
WIDTH = (JOIN - NOSE) * 1000
SOURCE = base.ART / "R13_SeamFinish" / "Textures"
OUTPUT = base.ART / "R14_LongExterior" / "Textures"


def extended_grain(y, rect, seed):
    """Resample the seeded R13 graphite fields on a grid fixed to the receiver."""
    rows, cols = y.shape
    pitch = (JOIN - NOSE) / ((rect[1] - rect[0]) * receiver.W)
    shift = (long_y(y[0]) - y[0]) / pitch
    extra = int(np.ceil(-shift.min())) + 12
    old_white = np.random.default_rng(seed).standard_normal((rows, cols), dtype=np.float32)
    extension = np.random.default_rng(seed + 14000).standard_normal((rows, extra), dtype=np.float32)
    white = np.concatenate((extension, old_white), axis=1)
    # Blur across the old front edge before sampling. The existing rear noise
    # and its correlation lengths extend through the new panel without tiling.
    x = np.broadcast_to(np.arange(cols, dtype=np.float32) + shift + extra, y.shape)
    v = np.broadcast_to(np.arange(rows, dtype=np.float32)[:, None], y.shape)
    maps = []
    for sigma, gain, limit in ((.70, 2.1, 2.7), (2.1, 6.1, 2.5)):
        field = np.clip(cv.GaussianBlur(white, (0, 0), sigma) * gain, -limit, limit)
        sampled = cv.remap(field, x.astype(np.float32), v, cv.INTER_CUBIC,
                           borderMode=cv.BORDER_REFLECT_101)
        maps.append(np.clip(sampled, -limit, limit))
    return maps


def registered_side(plate, s, t, y, physical_y):
    # Run the original layered artwork with its two substrate samplers replaced.
    # A private recipe module leaves the historical R13 bake available verbatim.
    spec = importlib.util.spec_from_file_location("red_ridge_long_side", base.__file__)
    ink = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ink)
    grain = extended_grain(y, SIDE, 13001)
    ink.texture_grain = lambda shape, seed: grain
    ink.carbon = lambda old_mm, z, fine: base.carbon((physical_y - NOSE) * 1000, z, fine)
    surface = ink.side_art(plate, s, t)
    z = 1000 * (receiver.HEM + t * receiver.HEIGHT)
    lower = base.ramp(-.206, -.185, y) * (1 - base.ramp(.52, .59, t))
    base.layer(surface, receiver.receiver_side(physical_y, z), lower)
    return surface


def registered_crown(s, t, y, physical_y):
    tooth, cloud = extended_grain(y, CROWN, 13002)
    surface = base.graphite(tooth, cloud)
    twill = base.carbon((physical_y - NOSE) * 1000, t * receiver.BREADTH * 1000, .16)
    cross = 1 - base.ramp(.33, .475, np.abs(t - .5))
    base.layer(surface, twill, base.ramp(.44, .76, s) * base.mix(cross, 1., base.ramp(.73, .946, s)))
    # The crown shares its outer rail vertices with side height .962. Continue
    # the oblique copper inlay from both side shoulders across that rail.
    q = y - (-.361 + .046 * .962)
    seat = 1 - base.ramp(.00130, .00166, np.abs(q - .00065))
    trim = 1 - base.ramp(.00066, .00092, np.abs(q - .00068))
    base.layer(surface, dict(color=base.rgb(27 + .55*cloud, 23 + .4*cloud, 23 + .4*cloud),
                            height=-.022, ao=.88, rough=.36, metal=.49, coat=.09, gloss=.27), seat)
    base.layer(surface, dict(color=base.rgb(176 + 1.65*cloud, 86 + 1.4*cloud, 47 + cloud),
                            height=.013 + .0007*tooth, ao=.99, rough=.282 + .009*cloud,
                            metal=.90, coat=.175, gloss=.215), trim)
    return surface


def paint(rect, plate):
    window, s, t = receiver.grid(rect)
    y = NOSE + s * (JOIN - NOSE)
    physical_y = long_y(y).astype(np.float32)
    if rect == SIDE:
        surface = registered_side(plate, s, t, y, physical_y)
        height_mm = receiver.HEIGHT * 1000
    else:
        surface = registered_crown(s, t, y, physical_y)
        height_mm = receiver.BREADTH * 1000
    # The slope is a height difference per physical texel. The texel pitch
    # changes along U only, including through the eased ends of each panel.
    width_mm = WIDTH * longitudinal_scale(y[0]).astype(np.float32)
    channels = receiver.channels(surface, rect, width_mm, height_mm)
    # Leave original atlas bytes in the receiver-side portion of both charts.
    columns = np.flatnonzero(y[0] < max(end for _, end, _ in PANELS))
    end = int(columns[-1]) + 1
    window = (window[0], slice(window[1].start, window[1].start + end))
    for role, values in channels.items():
        dtype = np.uint16 if role == "Height16" else np.uint8
        channels[role] = np.rint(np.clip(values[:, :end], 0, np.iinfo(dtype).max)).astype(dtype)
    return window, channels


def bake(source, output, concept):
    if source.resolve() == output.resolve():
        raise ValueError("Choose a revision directory separate from the source atlas.")
    output.mkdir(parents=True, exist_ok=True)
    with Image.open(concept) as image:
        plate = np.asarray(image.convert("RGB"))
    charts = [paint(rect, plate) for rect in (SIDE, CROWN)]
    outputs = {}
    with TemporaryDirectory(prefix="long_finish_", dir=output.parent) as staging:
        work = Path(staging)
        for role in base.ROLES:
            name = f"RR_{role}.png"
            with Image.open(source / name) as image:
                atlas = np.array(image)
            for window, channels in charts:
                atlas[window] = channels[role]
            path = work / name
            Image.fromarray(atlas).save(path, format="PNG", compress_level=3)
            outputs[role] = dict(file=name, bytes=path.stat().st_size, sha256=base.digest(path))
        for result in outputs.values():
            name = result["file"]
            (work / name).replace(output / name)
        marker = work / "long_finish_ready.json"
        marker.write_text(json.dumps(dict(
            revision="R14_LongExterior", source=str(source.resolve()), output=str(output.resolve()),
            recipe=str(Path(__file__).resolve()), length_recipe=str(HERE / "length_layout.py"),
            artwork=str(concept.resolve()), dimensions=[receiver.W, receiver.H], height_bits=16,
            roles=outputs, revised_charts={"front_side": SIDE, "front_crown": CROWN},
            twill={"spacing_mm": 1.55, "phase_origin_y": NOSE, "receiver_join_y": JOIN},
            inherited_receiver_and_trim=True, imported_into_ue=False,
        ), indent=2) + "\n", encoding="utf8")
        marker.replace(output.parent / marker.name)
    print(output.parent / "long_finish_ready.json", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--concept", type=Path, default=base.CONCEPT)
    args = parser.parse_args()
    bake(args.source, args.output, args.concept)
