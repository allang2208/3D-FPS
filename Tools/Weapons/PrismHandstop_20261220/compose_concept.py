"""Compose PRX-7H Prism Handstop Concept R1 4-Plate Review Suite (Hero, Ortho+Ref, Legacy 1:1 Compare, 4 Macros)."""
from pathlib import Path
import sys
import cv2, numpy as np

work, review, ref_img = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
review.mkdir(parents=True, exist_ok=True)

def label_bar(im, text, h=42):
    out = im.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], h), (16, 20, 26), -1)
    cv2.putText(out, text, (16, int(h * 0.68)), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (232, 240, 248), 2, cv2.LINE_AA)
    return out

def add_header(grid, title, h=54):
    hdr = np.full((h, grid.shape[1], 3), (12, 16, 22), dtype=np.uint8)
    cv2.putText(hdr, title, (20, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.84, (242, 246, 252), 2, cv2.LINE_AA)
    return np.vstack([hdr, grid])

# 1) Hero Dual-Angle
p1a = label_bar(cv2.imread(str(work / 'p1_hero_port.png')), 'Port Hero 3/4 (1P View: Low-Profile Clamp, Coaxial Bolts, /// PRX-7H & Elongated Sweep)')
p1b = label_bar(cv2.imread(str(work / 'p1_hero_stbd.png')), 'Starboard Hero 3/4 (Bolt-On Smoked-Titanium Prism Backstrap + Dual Structural Lock Pins)')
cv2.imwrite(str(review / 'PRX_01_Hero_DualAngle.png'),
            add_header(np.hstack([p1a, p1b]), 'PRX-7H Prism Handstop (Concept R2 Elongated) | 64.8 x 27.2 x 76.5 mm | Low-Profile 7075-T6 + Bolt-On Ti Prism Spine'))

# 2) Orthographic 4-View (Matching Reference 3-View + Port!)
o1 = label_bar(cv2.imread(str(work / 'p2_ortho_stbd.png')),  'Starboard Profile (Matches Reference Side View)')
o2 = label_bar(cv2.imread(str(work / 'p2_ortho_front.png')), 'Front Swept Cradle & Open Rail Slot (Matches Ref Center)')
o3 = label_bar(cv2.imread(str(work / 'p2_ortho_top.png')),   'Top-Down Octagonal Clamp & Twin Threaded Bolts (Matches Ref Right)')
o4 = label_bar(cv2.imread(str(work / 'p2_ortho_port.png')),  'Port Profile (1P Primary Face: Hex Screws & /// PRX-7H)')
cv2.imwrite(str(review / 'PRX_02_Orthographic.png'),
            add_header(np.vstack([np.hstack([o1, o2]), np.hstack([o3, o4])]), 'PRX-7H R2 Orthographic 4-View | Sleeker Low-Profile Clamp + Elongated 61.9mm Swept Blade (64.8x76.5mm)'))

# 3) Legacy 1:1 Comparison + User Reference Strip
c1 = label_bar(cv2.imread(str(work / 'p3_cmp_side.png')), '1:1 Side Profile: Legacy SM_PrismHandstop (Left, 58.8x65.0mm) vs PRX-7H R2 Elongated (Right, 64.8x76.5mm)')
c2 = label_bar(cv2.imread(str(work / 'p3_cmp_3qtr.png')), '1:1 Perspective: Legacy Meshy Block (Left) vs PRX-7H R2 Sleek Elongated Hybrid (Right)')
ref = cv2.imread(str(ref_img))
if ref is not None:
    rh = int(1280 * ref.shape[0] / ref.shape[1])
    ref_r = label_bar(cv2.resize(ref, (1280, min(520, rh))), 'User Reference Photo (Emissary Handbrake Picatinny Silhouette & Organic Stipple)')
    cmp_grid = np.vstack([c1, c2, ref_r])
else:
    cmp_grid = np.vstack([c1, c2])
cv2.imwrite(str(review / 'PRX_03_Legacy_Comparison.png'),
            add_header(cmp_grid, 'PRX-7H vs Legacy SM_PrismHandstop (1:1 Drop-In Animation Fit) & Reference Alignment'))

# 4) 4 Macro Details
m1 = label_bar(cv2.imread(str(work / 'p4_mac_port_clamp.png')), '01 Low-Profile Port Clamp: Coaxial Hex Screws, /// PRX-7H & Bronze Core')
m2 = label_bar(cv2.imread(str(work / 'p4_mac_stbd_clamp.png')), '02 Starboard Jaw: MIL-STD-1913 / HEX 4.0NM, Barrel Nuts & Bronze Core')
m3 = label_bar(cv2.imread(str(work / 'p4_mac_stipple.png')),    '03 Elongated Cradle: Bold 2K Organic Stipple, Conformal Barricade Shoe & Pins')
m4 = label_bar(cv2.imread(str(work / 'p4_mac_rail_spine.png')), '04 Open Picatinny Dovetail, Coaxial Threaded Cross-Bolts & Bolt-On Titanium Prism Backstrap')
cv2.imwrite(str(review / 'PRX_04_Macro_Details.png'),
            add_header(np.vstack([np.hstack([m1, m2]), np.hstack([m3, m4])]), 'PRX-7H Concept R2 (Elongated) | Four Industrial Macro Detail Studies'))

print('PRX7H_COMPOSE_DONE ->', review)
