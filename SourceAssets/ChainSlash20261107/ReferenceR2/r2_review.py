"""Offline preview of ChainSlash R2: reference | installed (2026-11-07) | R2 skin, plus a skin audit.

Not a gameplay test; it rasterises the actual V7 bind (linear blend, checked against the Blender sample)
and the project's sword parts in the 75 degree viewmodel camera.
"""
import json
import sys
from pathlib import Path
import numpy as np
import cv2
from numba import njit
from r2_rig import CS, SA, HERE, Grip, Skin, globalize, to_camera

W, H = 480, 270


@njit(cache=True)
def drawmesh(v, tri, col, pixels, depth, W, H):
    focal = (H/2)/np.tan(np.pi*75/360)
    for t in tri:
        a, b, c = v[t[0]], v[t[1]], v[t[2]]
        if min(a[1], b[1], c[1]) < 1.:
            continue
        ax, ay = W/2+focal*a[0]/a[1], H/2-focal*a[2]/a[1]
        bx, by = W/2+focal*b[0]/b[1], H/2-focal*b[2]/b[1]
        cx, cy = W/2+focal*c[0]/c[1], H/2-focal*c[2]/c[1]
        det = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(det) < .0001:
            continue
        xmin = max(0, int(np.floor(min(ax, bx, cx)))); xmax = min(W-1, int(np.ceil(max(ax, bx, cx))))
        ymin = max(0, int(np.floor(min(ay, by, cy)))); ymax = min(H-1, int(np.ceil(max(ay, by, cy))))
        if xmin > xmax or ymin > ymax:
            continue
        ux, uy, uz = b[0]-a[0], b[1]-a[1], b[2]-a[2]
        vx, vy, vz = c[0]-a[0], c[1]-a[1], c[2]-a[2]
        nx, ny, nz = uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx
        light = .40+.60*abs((-.48*nx-.55*ny+.68*nz)/max(1.e-9, (nx*nx+ny*ny+nz*nz)**.5))
        for y in range(ymin, ymax+1):
            for x in range(xmin, xmax+1):
                l = ((by-cy)*(x+.5-cx)+(cx-bx)*(y+.5-cy))/det
                m = ((cy-ay)*(x+.5-cx)+(ax-cx)*(y+.5-cy))/det
                n = 1-l-m
                if min(l, m, n) < 0:
                    continue
                inv = l/a[1]+m/b[1]+n/c[1]
                if inv > depth[y, x]:
                    depth[y, x] = inv
                    for k in range(3):
                        pixels[y, x, k] = col[k]*light


def sword_parts(grip):
    folder = SA/'HighlandBroadbladeSweep20261104/Review/ReferenceV2'/(grip+'IdleEntry')
    if not folder.is_dir():
        folder = folder.parent/'StandardIdleEntry'
    out = []
    for i in range(4):
        a = np.fromfile(folder/f'part{i}.vertices', dtype=np.float32).reshape(-1, 3)*[1, -1, 1]
        b = np.fromfile(folder/f'part{i}.indices', dtype=np.uint32).reshape(-1, 3)
        out.append((a.astype(np.float64), b.astype(np.int64)))
    return out


def raster(verts, tri, weapon, parts, w=W, h=H, wcol=None):
    depth = np.zeros((h, w), np.float32)
    img = np.full((h, w, 3), (50, 42, 37), np.uint8)
    drawmesh(np.ascontiguousarray(verts), tri, np.array([155., 181., 208.]), img, depth, w, h)
    r, p = weapon
    for j, (a, b) in enumerate(parts):
        col = np.array([224., 198., 159.]) if j == 0 else np.array([118., 153., 169.])
        drawmesh(np.ascontiguousarray(a@r.T+p), b, col, img, depth, w, h)
    return img


def load_clip(path, grip):
    data = json.loads(Path(path).read_text())
    return [to_camera(globalize(f))[0] for f in data['frames']], data


def installed(grip):
    g = Grip(grip)
    v = np.load(CS/f'RootClearance/Before/{grip}-verts.npy', mmap_mode='r')
    rig = np.load(CS/f'RootClearance/Before/{grip}-rig.npz')
    names = [str(x) for x in rig['names']]; wi = names.index('WPN_root')
    r0, p0 = g.weapon0
    def at(i):
        rel = rig['mats'][i, wi]@np.linalg.inv(rig['mats'][0, wi])
        r = rel[:3, :3]@r0; u, _, vt = np.linalg.svd(r)
        return np.asarray(v[i])*100., (u@vt, rel[:3, :3]@p0+rel[:3, 3]*100)
    return at


def label(img, text):
    cv2.putText(img, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, .45, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def contact(clip_path, out, grip='Standard', times=None, scale=1, with_installed=None):
    g = Grip(grip); sk = Skin(grip); parts = sword_parts(grip)
    poses, _ = load_clip(clip_path, grip)
    old = installed(grip)
    with_installed = len(sys.argv) > 5 if with_installed is None else with_installed
    times = times or [.10, .20, .30, .40, .55, .75, .85, .95, 1.15, 1.25, 1.35, 1.45, 1.60, 1.70, 1.80, 2.05, 2.30, 2.50]
    rows = []
    for t in times:
        i = int(round(t*120))
        ref = cv2.resize(cv2.imread(str(CS/'Reference'/f'f{2238+i//2:04}.jpg')), (W*scale, H*scale))
        b = raster(sk.deform(g, poses[i]), sk.tri, poses[i]['WPN_root'], parts, W*scale, H*scale)
        tiles = [label(ref, f'ref {37.3+t:.2f}s')]
        if with_installed:
            ov, ow = old(i)
            tiles.append(label(raster(ov, sk.tri, ow, parts, W*scale, H*scale), f'installed {t:.2f}s'))
        tiles.append(label(b, f'R2 {t:.2f}s'))
        rows.append(np.hstack(tiles))
    per = 1 if with_installed else 2
    if len(rows) % per:
        rows.append(np.zeros_like(rows[0]))
    cv2.imwrite(str(out), np.vstack([np.hstack(rows[k:k+per]) for k in range(0, len(rows), per)]))


def video(clip_path, out, grip='Standard'):
    import subprocess, imageio_ffmpeg
    g = Grip(grip); sk = Skin(grip); parts = sword_parts(grip)
    poses, _ = load_clip(clip_path, grip)
    old = installed(grip)
    enc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                            '-s', f'{W*3}x{H}', '-r', '60', '-i', '-', '-an', '-c:v', 'libx264', '-crf', '18',
                            '-pix_fmt', 'yuv420p', str(out)], stdin=subprocess.PIPE)
    for i in range(0, len(poses), 2):
        ref = cv2.resize(cv2.imread(str(CS/'Reference'/f'f{2238+i//2:04}.jpg')), (W, H))
        ov, ow = old(i)
        a = raster(ov, sk.tri, ow, parts); b = raster(sk.deform(g, poses[i]), sk.tri, poses[i]['WPN_root'], parts)
        enc.stdin.write(np.hstack([label(ref, f'ref {37.3+i/120:.2f}s'), label(a, f'installed {i/120:.2f}s'),
                                   label(b, f'R2 {i/120:.2f}s')]).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError('encode failed')


def strips(clip_path, out, grip='Standard'):
    """Per cut: reference row above R2 row, 30 ms apart, for reading the motion."""
    g = Grip(grip); sk = Skin(grip); parts = sword_parts(grip)
    poses, _ = load_clip(clip_path, grip)
    w, h = 320, 180
    blocks = []
    for start, end in ((.08, .44), (.62, .98), (1.14, 1.50), (1.52, 1.88), (2.0, 2.66)):
        ts = np.linspace(start, end, 9)
        top, bot = [], []
        for t in ts:
            i = int(round(t*120))
            ref = cv2.resize(cv2.imread(str(CS/'Reference'/f'f{2238+i//2:04}.jpg')), (w, h))
            top.append(label(ref, f'{37.3+t:.2f}'))
            bot.append(label(raster(sk.deform(g, poses[i]), sk.tri, poses[i]['WPN_root'], parts, w, h), f'{t:.2f}'))
        blocks.append(np.vstack([np.hstack(top), np.hstack(bot), np.zeros((6, w*9, 3), np.uint8)]))
    cv2.imwrite(str(out), np.vstack(blocks))


if __name__ == '__main__':
    mode, clip, out = sys.argv[1:4]
    grip = sys.argv[4] if len(sys.argv) > 4 else 'Standard'
    {'contact': contact, 'video': video, 'strips': strips}[mode](clip, out, grip)
