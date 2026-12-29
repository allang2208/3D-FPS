"""Transfer the R5 Viper take to the R12 DE50 contact bind (centimetres)."""
import json
import os
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from numpy.linalg import inv, norm
from scipy.optimize import lsq_linear
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
WORK = TOOL.parents[1] / "Work" / TOOL.name
ART = Path(os.environ.get("FPS_WEAPON_ART_ROOT", "F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons"))
EAGLE = ART / "DE50X_Melee_20261218/Inputs/DE50_R12"
VIPER = ART / "PistolTactical_20261218"
RIG = ART / "GunplayCalibration_20261218/Inputs/Work/PistolFamily_20261217/PitViper2011/rig.npz"
DIGITS = ("index_", "thumb_", "middle_", "ring_", "pinky_")
F = np.arange(217)
LIFT, EXIT, END = 46, 168, 216


def smooth(a, b, f=F):
    t = np.clip((f - a) / (b - a), 0., 1.)
    return t*t*(3.-2.*t)


def unit(x):
    return x / np.maximum(norm(x, axis=-1, keepdims=True), 1.e-10)


def mul(r, v):
    return (r @ v[..., None])[..., 0]


def blend(a, b, w):
    return a + (b - a)*w[:, None]


def rotate(a, b, w):
    delta = Rotation.from_matrix(b @ a.swapaxes(-1, -2)).as_rotvec()
    return Rotation.from_rotvec(delta*w[:, None]).as_matrix() @ a


def align(a, b):
    a, b = unit(a), unit(b)
    cross = np.cross(a, b)
    angle = np.arctan2(norm(cross, axis=1), (a*b).sum(1))
    return Rotation.from_rotvec(unit(cross)*angle[:, None]).as_matrix()


class Skeleton:
    def __init__(self, filename):
        rig = np.load(filename)
        self.names = rig["names"].tolist()
        self.index = self.names.index
        self.parent = [self.index(n) if n else -1 for n in rig["parents"]]
        self.rest = rig["rest"].astype(float)
        self.bind = self.local(self.rest)

    def local(self, world):
        local = inv(world[..., self.parent, :, :]) @ world
        local[..., 0, :, :] = world[..., 0, :, :]
        return local

    def pose(self, channels):
        c = channels.astype(float)
        result = np.tile(np.eye(4), (*c.shape[:2], 1, 1))
        result[..., :3, 3] = c[..., :3]*100.
        quat = c[..., [4, 5, 6, 3]].reshape(-1, 4)
        result[..., :3, :3] = Rotation.from_quat(quat).as_matrix().reshape(*c.shape[:2], 3, 3)
        result = self.bind @ result
        # Socket parents such as WPN_Barrel can follow their children in the R12 table.
        resolved = set()
        def place(i):
            if i in resolved:
                return
            j = self.parent[i]
            if j >= 0:
                place(j)
                result[:, i] = result[:, j] @ result[:, i]
            resolved.add(i)
        for i in range(len(self.names)):
            place(i)
        return result

    def encode(self, pose):
        local = inv(self.bind) @ self.local(pose)
        q = Rotation.from_matrix(local[..., :3, :3].reshape(-1, 3, 3)).as_quat()
        q = q.reshape(*pose.shape[:2], 4)[..., [3, 0, 1, 2]]
        flip = np.where((q[1:]*q[:-1]).sum(-1) < 0, -1., 1.)
        q[1:] *= np.cumprod(flip, axis=0)[..., None]
        return np.concatenate((local[..., :3, 3]*.01, q), axis=-1).astype("f")


def fit_arm(rig, pose, idle, src, side, amount):
    """Hold each fitted wrist. Recover the elbow in the donor bend plane using DE segment lengths."""
    idx = lambda stem: rig.index(stem + "_" + side)
    collar, upper, lower, palm = map(idx, ("clavicle", "upperarm", "lowerarm", "hand"))
    for j in (collar, upper, lower):
        pose[:, j, :3, 3] = blend(idle[j, :3, 3], src[:, j, :3, 3], amount)
        pose[:, j, :3, :3] = rotate(idle[j, :3, :3], src[:, j, :3, :3], amount)
    a = norm(idle[upper, :3, 3] - idle[lower, :3, 3])
    b = norm(idle[lower, :3, 3] - idle[palm, :3, 3])
    start, elbow, end = [pose[:, j, :3, 3].copy() for j in (upper, lower, palm)]
    axis = unit(end - start)
    span = norm(end - start, axis=1, keepdims=True).clip(abs(a-b)+.05, a+b-.05)
    shoulder = end - span*axis
    pole = elbow - shoulder
    pole = unit(pole - axis*(axis*pole).sum(1, keepdims=True))
    along = (a*a - b*b + span*span)/(2*span)
    mid = shoulder + axis*along + pole*np.sqrt(np.maximum(0., a*a-along*along))
    pose[:, collar, :3, 3] += shoulder - start
    for stem, j, child, first, last in (("upperarm", upper, lower, shoulder, mid),
                                          ("lowerarm", lower, palm, mid, end)):
        # Use the fitted local axis rather than imposing a new rest pose on the sleeve.
        base_axis = idle[j, :3, :3].T @ (idle[child, :3, 3]-idle[j, :3, 3])
        r = pose[:, j, :3, :3]
        pose[:, j, :3, :3] = align(mul(r, base_axis), last-first) @ r
        pose[:, j, :3, 3] = first
        for number in ("01", "02"):
            t = idx(stem + "_twist_" + number)
            old = inv(idle[j]) @ idle[t]
            raw = inv(src[:, j]) @ src[:, t]
            twist = np.tile(old, (len(F), 1, 1))
            twist[:, :3, :3] = rotate(old[:3, :3], raw[:, :3, :3], amount)
            if stem == "lowerarm":
                # Carry just the residual wrist roll down the forearm. Preserve the
                # original two twist tracks and distribute the extra DE grip rotation.
                src_wrist = src[:, j, :3, :3].swapaxes(1, 2) @ src[:, palm, :3, :3]
                wrist = pose[:, j, :3, :3].swapaxes(1, 2) @ pose[:, palm, :3, :3]
                delta = Rotation.from_matrix(wrist @ src_wrist.swapaxes(1, 2)).as_rotvec()
                axis_local = unit(base_axis)
                fraction = np.clip(old[:3, 3] @ axis_local / norm(base_axis), 0., 1.)
                roll = (delta @ axis_local)*amount*fraction
                twist[:, :3, :3] = Rotation.from_rotvec(roll[:, None]*axis_local).as_matrix() @ twist[:, :3, :3]
            pose[:, t] = pose[:, j] @ twist


def free_hand_corrective():
    # The Viper contact basis is incompatible with DEContact. Fit only the released
    # hand back toward the shared V9 rest, protecting the right-hand contact surface.
    mesh = np.load(EAGLE / "Mesh.npz")
    basis = np.load(EAGLE / "Basis.npz")
    target = mesh["raw"] - basis["base"]
    right = mesh["right"].astype(bool)
    target[right] = 0.
    gain = np.where(right, 4., 1.)[:, None]
    shapes = basis["shapes"]
    matrix = (shapes*gain).reshape(len(shapes), -1).T
    q, r = np.linalg.qr(matrix, mode="reduced")
    return lsq_linear(r, q.T @ (target*gain).ravel(), bounds=(-1., 1.), method="bvls").x


def transfer(de, pv, suffix, correction):
    take = np.load(VIPER / "PitViper2011/Single" / ("tactical_sprint" + suffix + ".npz"))
    idle = de.pose(np.load(EAGLE / "Single" / ("idle" + suffix + ".npz"))["channels"][:1])[0]
    source = pv.pose(take["channels"])
    # Only mapped arm and gun-root joints are sampled from the donor.
    ids = [pv.index(n) if n in pv.names else -1 for n in de.names]
    src = source[:, ids]
    i = de.index
    gun, right, left = map(i, ("WPN_root", "hand_r", "hand_l"))
    pose = np.tile(idle, (len(F), 1, 1, 1))
    # Retain the R5 angular arc around the registered DE wrist, not the shorter
    # Viper barrel. Ease a little outboard and down while the longer slide lifts.
    carry = smooth(0, 14)*smooth(183, 168)
    envelope = smooth(0, 4)*smooth(END, 202)
    delta = src[:, gun, :3, :3] @ src[0, gun, :3, :3].T
    delta = rotate(np.eye(3), delta, smooth(END, 207))
    travel = src[:, right, :3, 3] - src[0, right, :3, 3]
    wrist = idle[right, :3, 3] + travel*smooth(END, 207)[:, None] + carry[:, None]*[-1.15, .45, -.65]
    drive = np.tile(np.eye(4), (len(F), 1, 1))
    drive[:, :3, :3] = delta
    drive[:, :3, 3] = wrist - mul(delta, idle[right, :3, 3])
    for j, name in enumerate(de.names):
        if (name.startswith("WPN_") or name in ("DE_MagazineB", "hand_r")
                or (name.endswith("_r") and name.startswith(DIGITS))):
            pose[:, j] = drive @ idle[j]

    # The Viper release flag is binary at lift. Carry its actual separation
    # immediately, easing only the difference between the two grip registrations.
    free = (1.-take["support"])*smooth(0, 5)*smooth(180, 174)
    planted = drive @ idle[left]
    relative = src[:, gun] @ inv(src[0, gun]) @ src[0, left]
    adjusted = planted[:, :3, 3] + (src[:, left, :3, 3]-relative[:, :3, 3])*(1.-take["support"][:, None])
    pose[:, left, :3, 3] = blend(adjusted, src[:, left, :3, 3], free)
    pose[:, left, :3, :3] = rotate(planted[:, :3, :3], src[:, left, :3, :3], free)
    origin = de.local(idle)
    for j, name in enumerate(de.names):
        if name.endswith("_l") and name.startswith(DIGITS):
            parent = de.parent[j]
            raw = inv(src[:, parent]) @ src[:, j]
            local = np.tile(origin[j], (len(F), 1, 1))
            local[:, :3, :3] = rotate(origin[j, :3, :3], raw[:, :3, :3], free)
            local[:, :3, 3] = blend(origin[j, :3, 3], raw[:, :3, 3], free)
            pose[:, j] = pose[:, parent] @ local
    for hand in "rl":
        fit_arm(de, pose, idle, src, hand, envelope if hand=="r" else np.maximum(free, carry))
    # Remove sub-millimetre source drift at the shared loop samples. Keep the
    # outgoing sample in sync with the same 217-key camera, including the exit.
    pose[EXIT] = pose[LIFT]
    pose[0] = pose[-1] = idle
    filename = WORK / "Single" / ("tactical_sprint" + suffix + ".npz")
    np.savez_compressed(filename, channels=de.encode(pose), fps=60, support=1.-free,
                        weights=(free[:, None]*correction).astype("f"))
    print("Authored", filename, flush=True)


if __name__ == "__main__":
    (WORK / "Single").mkdir(exist_ok=True, parents=True)
    de, pv = Skeleton(EAGLE / "rig.npz"), Skeleton(RIG)
    corrective = free_hand_corrective()
    for version in ("", "_empty"):
        transfer(de, pv, version, corrective)
    source = json.loads((VIPER / "source.json").read_text())
    source.update(donor=str(VIPER / "PitViper2011/Single"), donor_bind=str(RIG),
                  target=str(EAGLE), cuts=[LIFT, EXIT, END], camera="PistolTacticalCamera.inl")
    (WORK / "source.json").write_text(json.dumps(source, indent=2))
