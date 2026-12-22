"""Convert generated ruined corrugated rust & mossy yard textures into UE5-standard 2K BC/ORM/N packs."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_v3_prop_textures import build_pbr_from_albedo

ART = Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62")


def main() -> None:
    build_pbr_from_albedo(
        ART / "sw_corrugated_rust_albedo_1797867382337.jpg",
        "T_SW_CorrugatedRust",
        seamless=True, n_str=12.0, rgh_lo=0.44, rgh_hi=0.94, met_base=0.76, rust_met_drop=True,
    )
    build_pbr_from_albedo(
        ART / "sw_ruined_mossy_yard_albedo_1797867393924.jpg",
        "T_SW_RuinedMossyYard",
        seamless=True, n_str=9.0, rgh_lo=0.68, rgh_hi=0.96, met_base=0.0, rust_met_drop=False,
    )
    print("RUINED_TEXTURES_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
