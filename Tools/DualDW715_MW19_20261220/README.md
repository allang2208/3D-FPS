# DualDW715_MW19_20261220 — 双持 Dan Wesson 715 (.357 镀铬左轮) 离线审片管线

## 状态与边界
- **当前阶段**：仅完成 **Dan Wesson 715 (`ue_dan_wesson715`) 离线审片与资产归档**（未改动 UE 正式资产、未修改 C++，待用户审片拍板后再做游戏接入与 RSH-12）。
- **动作源**：本地 Steam 创意工坊 GMA `E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma` -> `models/weapons/cod2019/c_akimbo_357.mdl`（MDL v49，252 骨，30 sequences，51 animdescs，36 条原包 `.357` 音效）。
- **模型与手部**：沿用项目 Chrome DW715 英雄模型 (`DW715_Basilisk_R2.blend` / 124 骨 `SK_DW715_Manny`) + 干净对称 V9 裸手 (`NJ.raw`，零扭转定骨长，左右对称误差 ≤ `0.0006 cm`)。

## 方案 A 逐发换弹架构（复用范式模板）
未安装快装器时的逐发换弹 (`single_3_3` / `single_0_6`) 采用模块化三段衔接：
1. **Phase 1 开巢退壳与收下屏幕 (`0.00..1.80 s`, `109f @ 60Hz`)**：100% 复用 MW19 `reload(43)` 开场范式模板（推开转轮 `-86°` 至 `-X` 左侧 -> 推杆推出黄铜空壳；半仓 `single_3_3` 仅退 3 枚空壳、保留 3 发实弹 -> 平滑收下屏下）。
2. **Phase 2 屏下逐发装填 (`count × 0.60 s`, `36f/发 @ 60Hz`)**：保持在 MW19 屏下装填腔位内，每发带轻触感前臂/手腕压入脉冲（左右微错峰 4 帧），同步驱动 `WPN_Cylinder` 步进 `+60°`、逐粒显现新装黄铜/铜头 `.357` 子弹，并对齐项目已有 `S_DW715_SingleSeat.wav` 音效。
3. **Phase 3 抬枪甩合恢复 (`1.20 s`, `73f @ 60Hz`)**：100% 复用 MW19 `reload(43)` 恢复范式模板（抬回 1P 视野展示 6 发满弹 -> R/L 错峰甩腕闭合转轮 `-86° -> 0°` -> `0.0000 cm` 无缝归位待机）。

## 交付与恢复位置
- **交互审片页与视频**：`F:\FPSGAMEData\ArtReviews\Weapons\DualDW715_MW19_20261220\`
  - `Index.html`（1.0x 原速 / 0.5x 慢放切换、11 章节直达、逐帧步进与循环）
  - `DualDW715_MW19_FullSet_1x.mp4`（60fps 原速全套 `34.27s` + 48kHz 同步音轨）
  - `DualDW715_MW19_SlowMo_05x.mp4`（0.5x 重点段慢放 `22.53s`）
  - `DW715_Grip_Closeup_Audit.jpg` / `DW715_KeyStates_1P_Audit.jpg`
- **可编辑母版与追溯清单**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DualDW715_MW19_20261220\`
  - `Master\DualDW715_MW19_V9_R1.blend`（含 R/L 双持 DW715 + V9 裸手 + 36 条 60Hz 烘焙 Action）
  - `Files.json` / `Recipe\*.py`

## 复现命令
```powershell
python FPSGAME\Tools\DualDW715_MW19_20261220\ingest.py
python FPSGAME\Tools\DualDW715_MW19_20261220\optimize_dw715_grip.py
python FPSGAME\Tools\DualDW715_MW19_20261220\retarget_dw715.py
python FPSGAME\Tools\DualDW715_MW19_20261220\audio.py
& "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --python FPSGAME\Tools\DualDW715_MW19_20261220\render_video_frames.py
python FPSGAME\Tools\DualDW715_MW19_20261220\encode_review.py
& "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --python FPSGAME\Tools\DualDW715_MW19_20261220\archive_master.py
```
