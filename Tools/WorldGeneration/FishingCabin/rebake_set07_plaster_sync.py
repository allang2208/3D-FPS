"""Sync-bake Set07_Cabin_PlasterWalls & Wild_Set07_Cabin_PlasterWalls onto the EXACT packed UVMap
already saved in SM_FC_FishingCabin[_Wild]_R2_Pure4KPBR.blend (eliminating the Set07 UV shift from
R3-KEEP!), then re-render After_WallShutters_Wide.png & After_WallShutters_Macro.png!
"""
from __future__ import annotations

import sys
from pathlib import Path
import bpy

THIS_DIR = Path(__file__).resolve().parent
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from fc_r2_materials_and_uv import BLEND_DIR, bake_texture_set_4k
from upgrade_cabin_wood_and_colliders_r3 import render_wall_shutter_pair


def sync_bake_set(nm: str, set_idx: int, out_set_name: str):
    # 1. Read exact packed UVMap from Pure4KPBR.blend
    pure_bl = BLEND_DIR / f"{nm}_R2_Pure4KPBR.blend"
    bpy.ops.wm.open_mainfile(filepath=str(pure_bl))
    pure_me = bpy.data.objects[nm].data
    uv_data = [tuple(d.uv) for d in pure_me.uv_layers["UVMap"].data]
    n_loops = len(uv_data)

    # 2. Load Source.blend (with exact source Quixel plaster shader + UV_SourceTile)
    src_bl = BLEND_DIR / f"{nm}_R2_Source.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src_bl))
    obj = bpy.data.objects[nm]
    me = obj.data
    if len(me.loops) != n_loops:
        raise RuntimeError(f"Loop count mismatch on {nm}: src={len(me.loops)} vs pure={n_loops}")
    uv_pack = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for i, uv in enumerate(uv_data):
        uv_pack.data[i].uv = uv
    me.uv_layers.active = uv_pack
    uv_pack.active_render = True

    # 3. GPU-bake Set07 (PlasterWalls) directly into exact packed UVMap!
    bake_texture_set_4k(obj, set_idx, res=4096, ao_samples=16, out_set_name=out_set_name)
    print(f"[PLASTER-SYNC-OK] {nm} -> {out_set_name}", flush=True)


def main():
    sync_bake_set("SM_FC_FishingCabin", 6, "Set07_Cabin_PlasterWalls")
    sync_bake_set("SM_FC_FishingCabin_Wild", 6, "Wild_Set07_Cabin_PlasterWalls")
    render_wall_shutter_pair("After", samples=72)
    print("PLASTER_SYNC_AND_AFTER_RENDERS_DONE", flush=True)


if __name__ == "__main__":
    main()
