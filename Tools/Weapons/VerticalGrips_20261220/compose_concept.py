"""Compose & label the 4 VerticalGrips Concept R1 (VGR-90S & SVF-4K) studio review plates on F:."""
from pathlib import Path
import sys
import cv2
import numpy as np

def label_img(im, title):
    out = im.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], 48), (14, 18, 23), -1)
    cv2.line(out, (0, 48), (out.shape[1], 48), (52, 64, 78), 1)
    cv2.putText(out, title, (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.70, (232, 240, 248), 2, cv2.LINE_AA)
    return out

if __name__ == '__main__':
    work_dir, rev_dir = (Path(p).resolve() for p in sys.argv[1:3])
    rev_dir.mkdir(parents=True, exist_ok=True)
    rd = lambda f: cv2.imread(str(work_dir / f))

    p1 = np.hstack([
        label_img(rd('r_hero_port.png'), '01A  PORT HERO (+Y) | LEFT: VGR-90S (Straight Mil-Spec)   vs   RIGHT: SVF-4K (Pinched-Neck Tactical)'),
        label_img(rd('r_hero_stbd.png'), '01B  STARBOARD HERO (-Y) | LEFT: VGR-90S (Star-Nut Clamp)   vs   RIGHT: SVF-4K (Dual Torx T25 Clamp)'),
    ])
    cv2.imwrite(str(rev_dir / 'VG_01_Hero_Duo.png'), p1)

    p2 = np.vstack([
        np.hstack([
            label_img(rd('r_ortho_port.png'),  'PORT (+Y) | VGR-90S (QD Lever & Bronze Ring) vs SVF-4K (Pinched-Neck Oval)'),
            label_img(rd('r_ortho_stbd.png'),  'STARBOARD (-Y) | VGR-90S (Tension Star-Nut) vs SVF-4K (51.4mm Billet Jaw)'),
        ]),
        np.hstack([
            label_img(rd('r_ortho_front.png'), 'FRONT (+X Barrel Axis) | Circular Straight Tube vs Slim 22mm Pinched Oval'),
            label_img(rd('r_ortho_bot.png'),   'BOTTOM AXIAL | VGR-90S (12-Flute CR123 Cap) vs SVF-4K (Oval Latch Baseplate)'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'VG_02_Orthographic.png'), p2)

    p3 = np.hstack([
        label_img(rd('r_cmp_vg.png'),  '1:1 COMPARISON (vertical_foregrip) | LEFT: Legacy VG_M4   vs   RIGHT: Upgraded VGR-90S'),
        label_img(rd('r_cmp_tvg.png'), '1:1 COMPARISON (tactical_vertical) | LEFT: Legacy TVG_M4  vs   RIGHT: Upgraded SVF-4K'),
    ])
    cv2.imwrite(str(rev_dir / 'VG_03_Legacy_Comparison.png'), p3)

    p4 = np.vstack([
        np.hstack([
            label_img(rd('r_mac_vg_top.png'),  '04A  VGR-90S: QD Cam-Lock Throw Lever + /// VGR-90S Plaque + Bronze Collar'),
            label_img(rd('r_mac_vg_bot.png'),  '04B  VGR-90S: 3D Waffle Polymer + Ordnance Rings + 12-Flute CR123 Battery Cap'),
        ]),
        np.hstack([
            label_img(rd('r_mac_tvg_top.png'), '04C  SVF-4K: 51.4mm Satin Titanium Clamp + /// SVF-4K Plaque + Pinched Neck'),
            label_img(rd('r_mac_tvg_mid.png'), '04D  SVF-4K: Dual Torx T25 Jaw + 3D Micro-Diamond Oval Panel & Index Ribs'),
        ]),
    ])
    cv2.imwrite(str(rev_dir / 'VG_04_Macro_Details.png'), p4)
    print('VG_CONCEPT_PLATES_COMPOSED_OK', flush=True)
