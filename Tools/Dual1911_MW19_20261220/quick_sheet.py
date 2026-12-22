"""Fast GPU contact-sheet & geometric QA check across all retargeted dual-1911 actions."""
from pathlib import Path
import json
import os
import sys
import numpy as np
import cv2
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master" / "Showcase"
CLIPS = WORK / "Clips"

sys.path.insert(0, str(WORK / "py"))
import moderngl  # noqa: F401 - preload before DualPistolFit/render.py path insert
sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, I, D, inv, mv, xform, norm, unit
import render as R  # reuses compiled ModernGL PBR + Shadow + SSAO + Studio shader!

NJ = weapon("N")
NJ.bind = NJ.raw.copy()  # True clean symmetric UE5 V9 open-hand rest mesh (zero closed-grip sculpt offset!)
NJ_NAMES = NJ.names
NJ_ID = NJ.id


class Dual1911Playback:
    def __init__(self, r_arr, l_arr, cam_arr, vis_r=None, vis_l=None, emp_r=None, emp_l=None, shots=None):
        self.r = r_arr
        self.l = l_arr
        self.cam = cam_arr
        self.n = len(r_arr)
        self.vis_r = vis_r if vis_r is not None else np.ones(self.n, bool)
        self.vis_l = vis_l if vis_l is not None else np.ones(self.n, bool)
        self.emp_r = emp_r if emp_r is not None else np.zeros(self.n, bool)
        self.emp_l = emp_l if emp_l is not None else np.zeros(self.n, bool)
        self.shots = shots or []
        self.w = [NJ, NJ]
        self.arms = [R.Arm(NJ, "r"), R.Arm(NJ, "l")]
        self.b = [self.r, self.l]

    def prepare(self, i):
        data, lights, fx = [], [], []
        for side, arm in enumerate(self.arms):
            b = self.b[side][i].astype("d")
            m = b @ inv(NJ.rest)
            arm.update(m)
            data.append((I, arm))
            vis_mag = self.vis_r[i] if side == 0 else self.vis_l[i]
            dry = self.emp_r[i] if side == 0 else self.emp_l[i]
            for j, piece in R.parts("N"):
                k = NJ_NAMES[j]
                if k in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"):
                    if not vis_mag:
                        continue
                    if k == "WPN_Bullet" and dry:
                        continue
                data.append((m[j], piece))
            thrust = 0.0
            s_ch = "r" if side == 0 else "l"
            for sh in self.shots:
                if sh["side"] != s_ch:
                    continue
                d = i - sh["frame"]
                if 0 <= d < 3:
                    thrust = [1.0, 0.42, 0.08][d] * 0.96
                if 0 <= d < 24:
                    fx.append((side, i, sh["frame"]))
            lights.append((*b[NJ_ID("WPN_SOCKET_Muzzle"), :3, 3], thrust))
        return data, lights, fx


def run_qa():
    tl = json.loads((WORK / "Master/Timeline.json").read_text(encoding="utf8"))
    r_all = np.load(MASTER / "r.npy")
    l_all = np.load(MASTER / "l.npy")
    c_all = np.load(MASTER / "Camera.npy")
    pr = dict(np.load(MASTER / "props_r.npz"))
    pl = dict(np.load(MASTER / "props_l.npz"))

    # 1. Check gun-to-gun minimum clearance across all frames (especially draw_first!)
    gun_ids = [NJ_ID(n) for n in NJ_NAMES if n.startswith(("WPN_", "N9_")) and n not in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower")]
    gmask = np.isin(NJ.owner, gun_ids)
    # Sample 400 gun surface points evenly for fast gun-to-gun clearance check
    gpts_idx = np.where(gmask)[0][::max(1, gmask.sum() // 400)]
    gpts_local = NJ.v[gpts_idx]
    min_gg = 999.0
    min_gg_f = -1
    for f in range(0, len(r_all), 2):
        pr_w = xform(gpts_local, r_all[f, NJ.wp] @ inv(NJ.rest[NJ.wp]))
        pl_w = xform(gpts_local, l_all[f, NJ.wp] @ inv(NJ.rest[NJ.wp]))
        d = cKDTree(pr_w).query(pl_w)[0].min()
        if d < min_gg:
            min_gg, min_gg_f = float(d), f
    print(f"Gun-to-gun min clearance across Showcase: {min_gg:.2f} cm @ frame {min_gg_f}")

    # Find which mark each key frame belongs to and pick 20 representative frames
    by_key = {}
    for m in tl["marks"]:
        by_key.setdefault(m["key"], []).append(m)

    picks = [
        ("draw_first f18", by_key["draw_first"][0]["start"] + 36),
        ("draw_first f23 (rack)", by_key["draw_first"][0]["start"] + 46),
        ("idle", by_key["idle"][0]["start"] + 25),
        ("walk", by_key["walk"][0]["start"] + 45),
        ("fire R peak", by_key["fire_combo"][0]["start"] + 15),
        ("fire L peak", by_key["fire_combo"][0]["start"] + 49),
        ("salvo R+L", by_key["fire_combo"][0]["start"] + 151),
        ("slide lock", by_key["fire_combo"][0]["start"] + 225),
        ("reload_emp drop R", by_key["reload_empty"][0]["start"] + 20),
        ("reload_emp drop L", by_key["reload_empty"][0]["start"] + 30),
        ("reload_emp low", by_key["reload_empty"][0]["start"] + 80),
        ("reload_emp release", by_key["reload_empty"][0]["start"] + 152),
        ("reload_tact drop", by_key["reload"][0]["start"] + 24),
        ("sprint loop R-up", by_key["sprint_loop"][0]["start"] + 10),
        ("super_sprint R-up", by_key["super_sprint_loop"][0]["start"] + 10),
        ("super_sprint L-up", by_key["super_sprint_loop"][0]["start"] + 20),
        ("inspect A", by_key["inspect"][0]["start"] + 70),
        ("inspect B", by_key["inspect"][0]["start"] + 160),
        ("melee 1 hit", by_key["melee"][0]["start"] + 12),
        ("melee 2 hit", by_key["melee2"][0]["start"] + 12),
        ("melee 3 hit", by_key["melee3"][0]["start"] + 12),
        ("holster mid", by_key["holster"][0]["start"] + 10),
        ("draw mid", by_key["draw"][0]["start"] + 10),
        ("idle end", len(r_all) - 10),
    ]

    play = Dual1911Playback(r_all, l_all, c_all, pr["mag_vis"], pl["mag_vis"], pr["empty"], pl["empty"], tl["shots"])
    st = R.Stage(640, 360, 1.25)
    tiles = []
    for title, f in picks:
        f = int(np.clip(f, 0, len(r_all) - 1))
        img = st.draw(play, f, fov=74.0)
        cv2.rectangle(img, (0, 0), (640, 32), (14, 20, 28), -1)
        cv2.putText(img, f"{title} [f{f}]", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (235, 240, 245), 1, cv2.LINE_AA)
        tiles.append(img)

    # Stitch 6 rows x 4 cols -> 2560x2160 sheet
    rows = [np.hstack(tiles[k : k + 4]) for k in range(0, len(tiles), 4)]
    sheet = np.vstack(rows)
    out_p = WORK / "qa_contact_sheet_r1.jpg"
    Image.fromarray(sheet).save(out_p, quality=92)
    print(f"Saved contact sheet: {out_p} ({sheet.shape[1]}x{sheet.shape[0]})")

    # Also save 3 full-res 1280x720 closeups (idle, draw_first rack, inspect)
    st_hi = R.Stage(1280, 720, 1.3)
    for tag, f in [("idle", by_key["idle"][0]["start"] + 25),
                   ("rack", by_key["draw_first"][0]["start"] + 46),
                   ("inspect", by_key["inspect"][0]["start"] + 100),
                   ("reload_drop", by_key["reload_empty"][0]["start"] + 24),
                   ("sprint_r", by_key["sprint_loop"][0]["start"] + 10),
                   ("super_sprint", by_key["super_sprint_loop"][0]["start"] + 10)]:
        im = st_hi.draw(play, int(f), fov=74.0)
        Image.fromarray(im).save(WORK / f"qa_hi_{tag}.jpg", quality=94)
    print("Saved 5 high-res inspection frames.")


if __name__ == "__main__":
    run_qa()
