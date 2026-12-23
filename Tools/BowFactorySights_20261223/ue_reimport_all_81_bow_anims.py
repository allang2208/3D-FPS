"""Single-boot UE 5.8 headless re-import of all 81 updated bow AnimSequences:
  - 27 Frontier clips (A_FrontierApex_*, skipping audio reimport)
  - 27 Dark clips (A_DarkApex_*, lowered -7.0cm grip + smooth hip-draw/spine)
  - 27 WoodSteel clips (A_WoodSteelApex_*, smooth hip-draw/spine + continuous twist)
Full UE readback gate (max_rot <= 0.35 deg, max_pos <= 0.05 m) on every single clip!
"""
import json, os, sys
from pathlib import Path

PRJ = Path(r"D:\FPS3D\FPSGAME")
fr_manifest = json.loads((PRJ / "Work/FrontierBow_Apex_Game_20261222/tracks_manifest.json").read_text(encoding="utf8"))
all_roles = [c["role"] for c in fr_manifest["clips"]]
os.environ["FRONTIER_APEX_ONLY_ROLES"] = ",".join(all_roles)

sys.path.insert(0, str(PRJ / "Tools/FrontierBow_Apex_Game_20261222"))
import import_to_ue
import_to_ue.main()

sys.path.insert(0, str(PRJ / "Tools/BowApexRetarget_20261223"))
import import_longbows_to_ue
import_longbows_to_ue.main()

print("REIMPORT_ALL_81_ANIMS_OK", flush=True)
