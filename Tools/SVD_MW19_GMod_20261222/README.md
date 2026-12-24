# SVD Dragunov · MW2019 GMod R6→V9 离线审片工装（2026-12-22）

## 来源与隔离边界
- **动作与机械音效源**：Steam Workshop `3258297368`（`[ARC9] Modern Warfare 2019`，`arc9_cod2019_sn_svd` / `models/weapons/cod2019/c_snip_svd.mdl` v49，SHA-256 `4c9ce48e78f7`；226 骨骼、40 序列、68 轨、42 条专用 SVD 音效）。
- **项目枪模与扩容弹匣**：`SourceAssets/SVDRefinedFinish20260923/SK_SVD_ModularStock.blend`（保留精修表面 PBR 贴图与原厂 PSO-1 瞄具）+ `SourceAssets/SVDExtendedMagazine20260927/Exports/SM_SVD_ext_mag.fbx`（20 发扩容弹匣）。
- **SVCh 严格隔离**：本轮仅产出离线 Blender 母版与同步声画审片视频，**零修改** `/Game/Weapons/SVDDragunov20260922/`、`SVCHWeaponAssets.h`、UE `Content/` 或任何 C++ 代码。

## 资产分布（遵循 WORKFLOW.md §4.1）
- **工装脚本（D 盘）**：`D:/FPS3D/FPSGAME/Tools/SVD_MW19_GMod_20261222/`
- **中间工作数据（D 盘）**：`D:/FPS3D/FPSGAME/Work/SVD_MW19_GMod_20261222/`
- **可编辑 Blender 5.1 母版（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVD_MW19_GMod_20261222/R3/SVD_MW19_V9_R3.blend`（保留 `R1/`、`R2/` 便于对比）
- **审片视频、静帧审计表与 HTML 播放器（F 盘）**：`F:/FPSGAMEData/ArtReviews/Weapons/SVD_MW19_GMod_20261222/R3/Index.html`

## R3 修正摘要（2026-12-23）
- **拉栓与全 4 段空仓换弹零穿模重构**（`optimize_r3_contacts.py` + `svd_r3_contacts.py`）：
  - 左手托握护木（`lh_hg_brace`）：替换 `draw_first`、`reload_empty`、`reload_xmag_empty` 原本骑上照门座导致拇指穿模的原始姿态，基于零穿模待机护木握姿做 3D SDF 标定（护木最大穿入 `0.17 mm`，机匣余量 `+29.3 mm`）。
  - 右手拉栓（`rh_bolt_rack`）与快手空仓左手枪底拉栓（`lh_bolt_rack`）：刚性跟随 `SVD_Bolt` 运动件并贴紧拉机柄旋钮（右手旋钮贴合 `+0.2 mm` / 机匣余量 `+1.7 mm`；快手左手旋钮贴合 `+0.7 mm` / 机匣余量 `+5.1 mm` / 弹匣余量 `+11.2 mm`）。
- **武器检视全 4.73s 双阶段零穿模**：`inspect` 阶段 A（`0.38..1.90s`）接入 SDF `mag10` 弹匣握姿（最大穿入 `0.1 mm`），阶段 B（`2.02..4.10s`）接入 `lh_hg_brace` 护木托握，消除全段穿模。
- **改装后托通用近战抓握位适配**（`melee_modstock` / `melee2_modstock`，总库扩展至 36 段）：保持原 `melee`/`melee2` 武器与镜头挥击轨迹 100% 不变，仅适配右手抓握位与左手护木反握；对全部 5 款 SVD 改装后托（`SM_SVD_core_stock`、`SM_SVD_qr_performance`、`SM_SVD_skeleton`、`V5 VKT68S`、`SM_SniperSkeleton_SVD`）联合外包络做 3D SDF 握拳环抱适配（5 款全零穿模），R3 视频与母版中可直接预览改装后托近战效果。全 36 段最大骨长误差 `0.0019%`，49/49 状态切换接缝 `0.000 cm`。

## R2 修正摘要（2026-12-23）
- **全 8 段换弹左手弹匣零穿模贴合**（`svd_mag_grasp.py` + `optimize_mag_grasp.py`）：基于已定稿的 `SVD_base_reload_LeftArm.blend` 异形弹匣握姿，构建 10 发钢匣（`SVD_MagA`）与 20 发扩容长匣（`SM_SVD_ext_mag`）3D 封闭外包络 SDF，分别优化 V9 定长左手握姿（10 发最大穿入 0.1 mm / 机匣下沿余量 +3.9 mm，20 发最大穿入 0.4 mm / 机匣下沿余量 +21.4 mm），并平滑接入 `reload`、`reload_empty`、`reload_fast`、`reload_fast_empty`、`reload_xmag`、`reload_xmag_empty`、`reload_xmag_fast`、`reload_xmag_fast_empty` 全 8 段（保留空仓抛匣松手与拉栓动作，43/43 接缝维持 `0.000 cm`，最大骨长误差 `0.00119%`）。
- **PSO-1 预览目镜深度复位**（`blender_stage.py`）：收紧目镜底盖搜索半径，将发光分划板玻璃内收至橡胶眼罩腔内（`disk_y = -11.433 cm`），消除腰射视角眼罩口视差溢边。

## 动作库（5 组 / 36 段 / 60 Hz 母版）
1. `01_Standard`（15 段）：`draw_first`、`idle`、`ads_in`、`aim_idle`、`fire_ads`、`ads_out`、`fire`（MW19 原声）、`fire_sup`（MW19 消音试听）、`fire_project_snd`（工程现用 `S_SVD_Fire_01` 对比试听）、`dryfire`、`reload`（10 发战术 3.57s）、`reload_empty`（10 发空仓抛匣+挂机拉栓 4.57s）、`inspect`、`draw`、`holster`。
2. `02_ReloadFast`（2 段）：`reload_fast`（10 发快手双匣交错速换 2.20s）、`reload_fast_empty`（10 发快手空仓双匣+拉栓 2.80s）。
3. `03_ReloadXMag`（4 段，使用正式 `SM_SVD_ext_mag` 20 发扩容弹匣）：`reload_xmag`、`reload_xmag_empty`、`reload_xmag_fast`、`reload_xmag_fast_empty`。
4. `04_Movement`（9 段）：`walk_loop`、`jog_loop`、`jog_out`、`sprint_in`、`sprint_loop`、`sprint_out`、`super_sprint_in`、`super_sprint_loop`、`super_sprint_out`（左臂单弧 C2 Bezier 自然跑动摆臂与接枪）。
5. `05_Tactical`（6 段）：`bipod_in`、`bipod_out`、`melee`、`melee2`（原厂托）、`melee_modstock`、`melee2_modstock`（通用改装后托适配抓握位）。

## 复现流水线
```powershell
python Tools/SVD_MW19_GMod_20261222/ingest.py
& "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --python Tools/SVD_MW19_GMod_20261222/prep_svd_model.py
python Tools/SVD_MW19_GMod_20261222/library.py
python Tools/SVD_MW19_GMod_20261222/audio.py
python Tools/SVD_MW19_GMod_20261222/verify_svd_audit.py
& "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --python Tools/SVD_MW19_GMod_20261222/master.py
& "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --python Tools/SVD_MW19_GMod_20261222/film_blender.py
python Tools/SVD_MW19_GMod_20261222/encode_review.py
```
