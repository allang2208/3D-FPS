"""Prism Handstop (PRX-7H) Model R2 | Step 6: Compose 4K PBR Overview & UV/Texture Atlas QA Boards."""
from pathlib import Path
import json, sys
import cv2, numpy as np

dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
review.mkdir(parents=True, exist_ok=True)
ms = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))
uvs = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))

def label_bar(im, text, h=40):
    out = im.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], h), (16, 20, 26), -1)
    cv2.putText(out, text, (16, int(h * 0.68)), cv2.FONT_HERSHEY_SIMPLEX, 0.70, (232, 240, 248), 2, cv2.LINE_AA)
    return out

def add_header(grid, title, h=54):
    hdr = np.full((h, grid.shape[1], 3), (12, 16, 22), dtype=np.uint8)
    cv2.putText(hdr, title, (20, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.80, (242, 246, 252), 2, cv2.LINE_AA)
    return np.vstack([hdr, grid])

# 1) 4K PBR Game Low-Poly LOD0 Overview (2x3)
r0 = np.hstack([
    label_bar(cv2.imread(str(work / 'qa_port.png')), 'LOD0 Baked 4K PBR — Port Hero 3/4 (1P View)'),
    label_bar(cv2.imread(str(work / 'qa_stbd.png')), 'LOD0 Baked 4K PBR — Starboard Hero 3/4 & Prism Backstrap'),
])
r1 = np.hstack([
    label_bar(cv2.imread(str(work / 'qa_mac_port.png')), 'Baked Macro 01: /// PRX-7H, 7075-T6, Hex Screws & Bronze Core'),
    label_bar(cv2.imread(str(work / 'qa_mac_stbd.png')), 'Baked Macro 02: MIL-STD-1913 / HEX 4.0NM & Barrel Nuts'),
])
r2 = np.hstack([
    label_bar(cv2.imread(str(work / 'qa_mac_stip.png')), 'Baked Macro 03: 4K Organic-Labyrinth Stipple & Barricade Shoe'),
    label_bar(cv2.imread(str(work / 'qa_mac_rail.png')), 'Baked Macro 04: Open Picatinny Dovetail & Baked Threaded Bolts'),
])
title = (f"PRX-7H Prism Handstop Model R2 (4K PBR Game Low-Poly) | "
         f"LOD0={ms['lod0_tris']} / LOD1={ms['lod1_tris']} / LOD2={ms['lod2_tris']} tris | "
         f"UV={uvs['util_pct']}% ({uvs['px_per_mm']} px/mm)")
cv2.imwrite(str(review / 'PRX_R2_00_PBR_Overview.png'), add_header(np.vstack([r0, r1, r2]), title))

# 2) UV + 4K PBR Texture Atlas Board (2x2 @ 1024 each)
T = dst / 'Textures'
def load_sq(p, lbl):
    im = cv2.resize(cv2.imread(str(p)), (1024, 1024), interpolation=cv2.INTER_AREA)
    return label_bar(im, lbl, h=40)

u_im = load_sq(work / 'uv_prx7h.png', f"UV0_PBR Layout | Fill {uvs['util_pct']}% | {uvs['px_per_mm']} px/mm | {uvs['nested_islands']} islands")
bc_im = load_sq(T / 'T_PRX7H_PrismHandstop_BaseColor_4K.png', 'T_PRX7H_PrismHandstop_BaseColor_4K (sRGB)')
nm_im = load_sq(T / 'T_PRX7H_PrismHandstop_NormalDX_4K.png',  'T_PRX7H_PrismHandstop_NormalDX_4K (MikkTSpace -Y)')
or_im = load_sq(T / 'T_PRX7H_PrismHandstop_ORM_4K.png',       'T_PRX7H_PrismHandstop_ORM_4K (R=AO G=Rough B=Metal)')
cv2.imwrite(str(review / 'PRX_R2_01_UV_PBR_Atlas.png'),
            add_header(np.vstack([np.hstack([u_im, bc_im]), np.hstack([nm_im, or_im])]),
                       'PRX-7H Prism Handstop Model R2 | 4096x4096 Single-Slot PBR Texture Suite + Reserved 256px Adapter Strip'))
print('PRX_R2_COMPOSE_QA_DONE ->', review, flush=True)
