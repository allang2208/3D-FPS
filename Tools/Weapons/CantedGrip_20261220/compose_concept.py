"""Compose & label the 4 CantedGrip Concept R1 studio review plates on F: from raw Cycles renders."""
from pathlib import Path
import sys
import cv2
import numpy as np

def label_img(im, title):
    out = im.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], 48), (14, 18, 23), -1)
    cv2.line(out, (0, 48), (out.shape[1], 48), (52, 64, 78), 1)
    cv2.putText(out, title, (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (232, 240, 248), 2, cv2.LINE_AA)
    return out

if __name__ == '__main__':
    work_dir, rev_dir = (Path(p).resolve() for p in sys.argv[1:3])
    rev_dir.mkdir(parents=True, exist_ok=True)
    rd = lambda f: cv2.imread(str(work_dir / f))

    p1 = np.hstack([
        label_img(rd('r_hero_port.png'), '01A  KAG-45M  Port / Shooter-Left Hero (45deg Billet + Diamond Polymer Grip)'),
        label_img(rd('r_hero_stbd.png'), '01B  KAG-45M  Starboard Hero (Two-Piece MIL-STD-1913 Clamp + T25 Torx Bolts)'),
    ])
    cv2.imwrite(str(rev_dir / 'CG_01_Hero_DualAngle.png'), p1)

    p2 = np.vstack([
        np.hstack([
            label_img(rd('r_ortho_front.png'), 'FRONT (+X Barrel Axis) | Exact 45.0deg Cant & Envelope'),
            label_img(rd('r_ortho_port.png'),  'PORT (+Y Shooter-Left) | Hero Plaque & Billet Spine'),
        ]),
        np.hstack([
            label_img(rd('r_ortho_stbd.png'),  'STARBOARD (-Y) | Clamp Jaw, T25 Cross-Bolts & MIL-STD-1913'),
            label_img(rd('r_ortho_cap.png'),   'BOTTOM AXIAL VIEW | 16-Flute Waterproof Cap & Coin-Slot'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'CG_02_Orthographic.png'), p2)

    p3 = np.hstack([
        label_img(rd('r_cmp_front.png'), '1:1 COMPARISON (Starboard) | LEFT: Legacy SM_CantedForegrip   vs   RIGHT: KAG-45M'),
        label_img(rd('r_cmp_port.png'),  '1:1 COMPARISON (Port)      | LEFT: KAG-45M (Exact 45deg)      vs   RIGHT: Legacy'),
    ])
    cv2.imwrite(str(rev_dir / 'CG_03_Legacy_Comparison.png'), p3)

    p4 = np.vstack([
        np.hstack([
            label_img(rd('r_mac_clamp.png'), '04A  Two-Piece MIL-STD-1913 Clamp Jaw + Stainless Torx T25 Bolts'),
            label_img(rd('r_mac_cheek.png'), '04B  Port Hero Plaque (/// KAG-45M) + 45deg CNC Cheek & Lock Collar'),
        ]),
        np.hstack([
            label_img(rd('r_mac_knurl.png'), '04C  3D Helical Diamond-Stipple Nylon-66 + Billet Spine + 5 Traction Rings'),
            label_img(rd('r_mac_cap.png'),   '04D  Flared Pinky Collar + O-Ring + 16-Flute Waterproof Storage Endcap'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'CG_04_Macro_Details.png'), p4)
    print('CG_PLATES_COMPOSED_OK', flush=True)
