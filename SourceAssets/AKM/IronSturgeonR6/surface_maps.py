"""Author tileable colour, roughness/metallic and tangent-normal maps for Red Ridge."""
import struct
import zlib

import numpy as np


def write_rgb(path, pixels):
    def chunk(code, data):
        crc = zlib.crc32(code + data) & 0xffffffff
        return struct.pack(">I", len(data)) + code + data + struct.pack(">I", crc)

    image = np.uint8(np.clip(pixels, 0, 255) + 0.499)
    height, width = image.shape[:2]
    scanlines = np.zeros((height, width * 3 + 1), dtype=np.uint8)
    scanlines[:, 1:] = image[::-1].reshape(height, width * 3)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(scanlines.tobytes(), 5)) + chunk(b"IEND", b""))


def smooth_field(n, cells, rng):
    grid = rng.uniform(-1, 1, (cells, cells)).astype("f")
    p = np.arange(n, dtype="f") * cells / n
    i = p.astype(int)
    j = (i + 1) % cells
    t = p - i
    t = (t * t * (3 - 2 * t)).astype("f")
    rows = grid[:, i] * (1 - t) + grid[:, j] * t
    return rows[i] * (1 - t[:, None]) + rows[j] * t[:, None]


def tangent_normal(height, strength):
    dx = (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * strength
    dy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) * strength
    length = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([dx / length, dy / length, 1 / length], axis=-1) * 127.5 + 127.5


# RGB values are authored in sRGB. Data maps use linear channels.
FINISH = {
    "Twill":       ((43, 45, 48), .39, .16, .30, .075),
    "Garnet":      ((137, 16, 34), .265, .54, .56, .061),
    "Copper":      ((194, 84, 31), .33, .82, .18, .051),
    "Ruby":        ((176, 17, 34), .19, .22, .78, .042),
    "ScarletLip":  ((196, 33, 46), .235, .54, .55, .058),
    "Graphite":    ((41, 43, 48), .43, .80, .13, .061),
    "Pewter":      ((138, 140, 145), .34, .92, .11, .048),
}


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for index, (key, (colour, roughness, metallic, coat, repeat)) in enumerate(FINISH.items()):
        n = 2048 if key in {"Twill", "Ruby", "Garnet"} else 1024
        rng = np.random.default_rng(1642 + index)
        axis = np.arange(n, dtype="f") / n
        u, v = axis[None, :], axis[:, None]
        low = smooth_field(n, 7, rng)
        mid = smooth_field(n, 67, rng)
        fine = rng.uniform(-1, 1, (n, n)).astype("f")
        tau = np.float32(2 * np.pi)
        if key == "Twill":
            # A two-over/two-under twill. Both tow profiles blend across crossings.
            a = 22 * u + 10 * v + .029 * low
            b = -10 * u + 22 * v + .031 * mid
            ridge_a = (.5 - .5 * np.cos(tau * a)) ** .34
            ridge_b = (.5 - .5 * np.cos(tau * b)) ** .34
            cross_phase = (np.floor(a) - np.floor(b)) % 4
            top_a = cross_phase < 2
            yarn_a = (.5 + .5 * np.cos(tau * (a * 8 + .11 * np.sin(tau * b) + .15 * mid)))
            yarn_b = (.5 + .5 * np.cos(tau * (b * 8 + .10 * np.sin(tau * a) + .13 * mid)))
            upper = np.where(top_a, ridge_a, ridge_b)
            lower = np.where(top_a, ridge_b, ridge_a)
            fill = .28 * lower + upper * (1 - .28 * lower)
            fibre = np.where(top_a, yarn_a * ridge_a, yarn_b * ridge_b)
            height = .75 * fill + .12 * fibre + .015 * fine
            gain = .48 + .48 * fill + .24 * fibre + .055 * low + .052 * mid
            rough = roughness + .082 * (1 - fill) + .043 * (1 - fibre) + .012 * fine
            normal_strength = 3.0
        elif key == "Ruby":
            # Crazing in the pigmented undercoat; the polished outer coat remains smooth.
            veins = np.exp(-np.abs(mid + .42 * low) * 50) * (.2 + .8 * np.abs(low))
            fleck = np.maximum(fine - .93, 0) * 4
            gain = .93 + .085 * low + .034 * mid + .075 * veins + .13 * fleck
            height = .018 * mid + .012 * fine + .009 * veins
            rough = roughness + .018 * low + .012 * fine
            normal_strength = .68
        else:
            # Narrow, occasional directional hairlines in a broken, mottled finish.
            grain = np.sin(tau * (v * 237 + u * 23 + .14 * mid + .22 * low))
            scratches = np.clip((grain - .959) * 20, 0, 1) * np.clip((low - .18) * 3, 0, 1)
            bare = key in {"Copper", "Graphite", "Pewter"}
            gain = 1 + .035 * low + .017 * mid + .021 * fine + (.09 if bare else .035) * scratches
            height = .055 * mid + .024 * fine - (.21 if bare else .075) * scratches
            rough = roughness + .035 * low + .021 * mid + .025 * fine + .08 * scratches
            normal_strength = .96 if bare else .66

        rgb = np.asarray(colour, dtype="f")[None, None, :] * gain[:, :, None]
        orm = np.stack((np.ones_like(rough), np.clip(rough, 0, 1),
                        np.full_like(rough, metallic)), axis=-1)
        write_rgb(directory / f"{key}_BaseColor.png", rgb)
        write_rgb(directory / f"{key}_ORM.png", orm * 255)
        write_rgb(directory / f"{key}_NormalGL.png", tangent_normal(height, normal_strength))
