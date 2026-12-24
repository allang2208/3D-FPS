"""Dual-drive (D:/F:) canonical paths for RSH12ForegripDraw_20261222.

Follows FPSGAME AGENTS.md & WORKFLOW.md §4.1:
  - D:/FPS3D/FPSGAME/Tools/RSH12ForegripDraw_20261222/          : authoring/import/verify scripts
  - D:/FPS3D/FPSGAME/Work/RSH12ForegripDraw_20261222/R1/        : intermediate NPZs, audit receipts, temp files
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R1/ : editable master, FBX, WAV, Timeline
  - F:/FPSGAMEData/ArtProduction/RSH12ForegripDraw_20261222/R1/ : isolated UE 5.8 stage & published.json receipt
  - F:/FPSGAMEData/ArtReviews/Weapons/RSH12ForegripDraw_20261222/R1/ : 1P & 4-foregrip review contact sheets
  - /Game/Weapons/RSH12/ForegripDraw20261222/                   : formal UE package (already under DefaultGame.ini AlwaysCook)
"""
from pathlib import Path
import os

tool = Path(__file__).resolve().parent
project = tool.parents[1]
version = 'R1'

work = project / 'Work' / tool.name / version
production = Path(os.environ.get('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
assets = production / 'SourceAssets' / 'Weapons' / tool.name / version
batch = production / tool.name / version
review = production.parent / 'ArtReviews' / 'Weapons' / tool.name / version
ddc = production.parent / 'Caches' / 'DerivedDataCache'

# Existing canonical calibration & editable donor inputs (read-only)
r1_work = project / 'Work' / 'DW715_Basilisk_20261219'
r2_assets = production / 'SourceAssets' / 'Weapons' / 'DW715_Basilisk_20261219' / 'R2'
dw715_blend = project / 'SourceAssets' / 'DanWesson715PalmClearance20260915' / 'DanWesson715_PalmClearance_Editable.blend'
rsh12_base_blend = project / 'SourceAssets' / 'RSH12UnifiedGrip20261004' / 'Single' / 'RSH12_TwoHandGrip_Editable.blend'
rsh12_foregrip_dir = project / 'SourceAssets' / 'RSH12Foregrips20261004'
rsh12_angled_blend = project / 'SourceAssets' / 'RSH12ResonanceWrist20261005' / 'RSH12_ResonanceWrist_Editable.blend'

gma_pistols = Path(os.environ.get(
    'FPS_GMOD_PISTOLS',
    'E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma',
))
gma_base = Path(os.environ.get(
    'FPS_GMOD_BASE',
    'E:/SteamLibrary/steamapps/workshop/content/4000/2459720887/gmpublisher.gma',
))

blender_exe = Path(os.environ.get(
    'FPS_BLENDER_EXE',
    'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
))
ue_cmd = Path(os.environ.get(
    'FPS_UE_CMD',
    'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
))

ue_pkg_root = '/Game/Weapons/RSH12/ForegripDraw20261222'
ue_anim_folder = ue_pkg_root + '/Animations'
ue_audio_folder = ue_pkg_root + '/Audio'
clip_name = 'A_RSH12_foregrip_draw'

# Shared timing contract (must match RSH12WeaponAssets.h & WeaponActionCameraComponent.cpp)
FPS = 180
DURATION = 120.0 / 180.0  # 0.666667 s (121 samples @ 180 Hz)
CATCH_CONTACT = 0.215     # Exact moment left palm locks onto foregrip & catch shock fires
CATCH_AUDIO_CUE = 0.175   # 40 ms pre-roll so acoustic transient peaks at exact CATCH_CONTACT = 0.215 s
