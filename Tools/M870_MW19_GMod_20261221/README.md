# M870 Tactical (MW19 Model 680 R6 -> V9) 离线第一人称动作工具链（R1）

- **状态**：基础全套 R2 已认可；新增 **管式快速装填器 R1 离线 GIF 审片**（未改动 `/Game/` 资产与 `Source/FPSGAME/` C++，待用户看 GIF 认可后一并接入游戏）
- **快速装填器产出**：
  - 脚本：`prep_speedloader_model.py`、`speedloader_motion.py`、`render_speedloader_audit.py`、`render_speedloader_gif.py`、`encode_speedloader_gif.py`
  - 成品：`F:/FPSGAMEData/ArtReviews/Weapons/M870_MW19_GMod_20261221/Speedloader_R1/{M870_Speedloader_Showcase_1x.gif,M870_Speedloader_SlowMo_05x.gif,M870_Speedloader_Showcase.mp4,M870_Speedloader_Audit.png}`
- **动作源**：Workshop `3258297368` (`[ARC9] Modern Warfare 2019`) → `arc9_cod2019_sh_model680` / `models/weapons/cod2019/c_shot_model680.mdl` (v49, 223 骨, 42 序列, 71 animdesc)
- **目标枪模**：`D:/FPS3D/FPSGAME/SourceAssets/M870Tactical20261015/Exports/SK_M870_V7.fbx` + `SM_12G_Buckshot_Shell.fbx` + UE5 纯净开放 V9 裸手骨架
- **产出位置**：
  - 工具链：`D:/FPS3D/FPSGAME/Tools/M870_MW19_GMod_20261221/`
  - 中间数据：`D:/FPS3D/FPSGAME/Work/M870_MW19_GMod_20261221/`
  - 可编辑母本：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/R1/M870_MW19_V9_R1.blend`
  - 审片成品：`F:/FPSGAMEData/ArtReviews/Weapons/M870_MW19_GMod_20261221/R1/Index.html`
- **重跑命令**：
  1. `python ingest.py`
  2. `blender -b --python-exit-code 1 --python prep_m870_model.py`
  3. `python library.py && python audio.py && python verify_m870_audit.py`
  4. `blender -b --python-exit-code 1 --python master.py`
  5. `blender -b --python-exit-code 1 --python film_blender.py && python encode_review.py`
