"""Bake scalar fields in a polar parameterization of the hemisphere. No runtime cell search."""
from pathlib import Path
import argparse
import numpy as np
import cv2
from scipy.spatial import cKDTree

N = 2048
rng = np.random.default_rng(281119)


def octave(count):
    # Smooth periodic value field, including continuity at the boundary.
    plane = rng.normal(0, 1, (count, count)).astype('f')
    coord = np.arange(N, dtype='f') * (count / N)
    u, v = np.meshgrid(coord, coord)
    return cv2.remap(plane, u, v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)


def turbulence():
    return sum(octave(4 << j) * (0.57 ** j) for j in range(9))


def bake(dest):
    coord = (np.arange(N, dtype='f') + .5 - N / 2) / (.487 * N)
    x, y = np.meshgrid(coord, coord)
    a = np.hypot(x, y) * (np.pi / 2)
    f = np.sin(a) / np.maximum(np.hypot(x, y), 1e-5)
    dirs = np.stack((x * f, y * f, np.cos(a)), axis=-1)
    # Large irregular cleavage planes. Use true spherical distance near the pole.
    for i in range(3):
        dirs[..., i] += .010 * turbulence() + .0025 * octave(76) + .0009 * octave(247)
    dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True)
    seeds = rng.normal(size=(550, 3))
    seeds /= np.linalg.norm(seeds, axis=-1, keepdims=True)
    fac = rng.random(len(seeds))
    crystal = np.empty((N, N, 3), 'f')
    tree = cKDTree(seeds)
    for row in range(0, N, 64):
        ds, ids = tree.query(dirs[row:row + 64], k=3, workers=4)
        delta = ds[:, :, 1] - ds[:, :, 0]
        edge = .70 * np.exp(-delta * 325) + .30 * np.exp(-delta * 65)
        joint = np.exp(-(ds[:, :, 2] - ds[:, :, 0]) * 142)
        shade = fac[ids[:, :, 0]]
        crystal[row:row + 64] = np.stack((edge, shade, joint), axis=-1)
    # Sub-pixel emissive pinpricks and lengthwise inclusions, with a separate
    # soft glow. Quantize only after filtering so distant mips stay stable.
    stars = np.zeros((N, N), 'f')
    for i in range(3900):
        xx, yy = rng.integers(0, N, size=2)
        s = rng.random() ** 4
        cv2.circle(stars, (int(xx), int(yy)), int(1.2 + s * 2), .25 + .75 * s, -1)
        if s > .91:
            cv2.line(stars, (int(xx-8), int(yy)), (int(xx+8), int(yy)), .62, 1)
            cv2.line(stars, (int(xx), int(yy-12)), (int(xx), int(yy+12)), .75, 1)
    crystal[..., 2] += cv2.GaussianBlur(stars, (0, 0), .85) + .48 * cv2.GaussianBlur(stars, (0, 0), 3.6)
    # A separate seamless curl-advection channel for rim plasma and the wake.
    cloud = turbulence()
    cloud = .49 + cloud * (.171 / cloud.std())
    packed = np.dstack((crystal[:, :, ::-1], cloud))
    dest.mkdir(exist_ok=True, parents=True)
    if not cv2.imwrite(str(dest / 'T_Pavel_NovaLattice.png'), np.clip(packed * 255 + .5, 0, 255).astype('uint8')):
        raise OSError(dest)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--output', type=Path, required=True)
    bake(cli.parse_args().output)
