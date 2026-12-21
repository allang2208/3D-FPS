"""Compose & label the 4 Ergonomic Resonance Foregrip Concept R1 (HRX-8M) studio review plates on F:."""
from pathlib import Path
import sys
import cv2
import numpy as np

def label_img(im, title):
    out = im.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], 48), (14, 18, 23), -1)
    cv2.line(out, (0, 48), (out.shape[1], 48), (52, 64, 78), 1)
    cv2.putText(out, title, (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (232, 240, 248), 2, cv2.LINE_AA)
    return out

if __name__ == '__main__':
    work_dir, rev_dir = (Path(p).resolve() for p in sys.argv[1:3])
    rev_dir.mkdir(parents=True, exist_ok=True)
    rd = lambda f: cv2.imread(str(work_dir / f))

    p1 = np.hstack([
        label_img(rd('r_hero_port.png'), '01A  PORT HERO (+Y) | HRX-8M R1C Monoblock Frame + EPDM Harmonic Dampers + Sculpted Bolsters'),
        label_img(rd('r_hero_stbd.png'), '01B  STARBOARD HERO (-Y) | Scalloped Dark-Ti Jaw + DLC Spec Bay + Analytical Torx T25'),
    ])
    cv2.imwrite(str(rev_dir / 'ERG_01_Hero_DualAngle.png'), p1)

    p2 = np.vstack([
        np.hstack([
            label_img(rd('r_ortho_port.png'),  '02A  PORT (+Y) ELEVATION | 153.8 x 134.6mm Monoblock Profile + Ribbed Thumb Saddle'),
            label_img(rd('r_ortho_stbd.png'),  '02B  STARBOARD (-Y) ELEVATION | Scalloped Clamp Reliefs + Floating Bronze Dampers'),
        ]),
        np.hstack([
            label_img(rd('r_ortho_front.png'), '02C  FRONT (+X BARREL AXIS) | 25.9mm Slim Profile + Smooth Radiused Barricade Waves'),
            label_img(rd('r_ortho_bot.png'),   '02D  UNDERSIDE OBLIQUE | Rounded Dark-DLC Skid Pad + Sculpted Bolster & Palm Ribs'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'ERG_02_Orthographic.png'), p2)

    p3 = np.hstack([
        label_img(rd('r_cmp_legacy.png'), '03A  1:1 SCALE COMPARISON | LEFT: Legacy 112k-Tri Meshy Blob   vs   RIGHT: HRX-8M R1C'),
        label_img(rd('r_cmp_glove.png'),  '03B  4-FINGER GLOVED HAND PROOF | BVH Verified 0 / 11,713 Overlapping Tris (Zero Clip)'),
    ])
    cv2.imwrite(str(rev_dir / 'ERG_03_Legacy_Comparison.png'), p3)

    p4 = np.vstack([
        np.hstack([
            label_img(rd('r_mac_qd_plaque.png'),  '04A  MACRO: EPDM + 6-Rib Bronze Floating Damper + Titanium Bridge + Flush QD & Thumb Saddle'),
            label_img(rd('r_mac_stbd_clamp.png'), '04B  MACRO: Scalloped Dark-Ti Jaw + DLC Spec Bay + Clean Analytical Torx T25 Bolts'),
        ]),
        np.hstack([
            label_img(rd('r_mac_grip_scale.png'), '04C  MACRO: Sculpted Asymmetrical Ergonomic Bolster + 3D Micro-Diamond & 7 Palm Ribs'),
            label_img(rd('r_mac_barricade.png'),  '04D  MACRO: Deep-Shadow Front Truss + Lower 7-Rib Floating Bronze/EPDM Damper'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'ERG_04_Macro_Details.png'), p4)
    print('ERG_CONCEPT_PLATES_COMPOSED_OK', flush=True)
