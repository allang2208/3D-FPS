# M1911「死眼赏金Deadeye Bounty」全链路开发、拓扑优化与专属消音音频专项收尾发布记录（2026-12-28）

本批为 2026-12-27 至 2026-12-28 **7 项 M1911 专项交付、收尾全景审计 9 项联机/专服/性能加固、双盘可逆归档至 `trash/` 与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8`，基于 `origin/main` 通过独立隔离临时索引精确重放本批改动并推送，不夹带并行会话未发布内容，不提交任何 UE `.uasset`、Blender/FBX 模型、贴图、音频或审片截图。

## 1. 本批核心交付（7 项主交付 + 9 项收尾联机/性能加固）

1. **M1911 传说枪身「死眼赏金Deadeye Bounty」全弧线 Class-A CAD、4K 巴洛克金雕 PBR 与 7 发暴击决算玩法**（`M1911DeadeyeBounty_20261227`）：
   - 全弧线 CNC 雕刻套筒、双侧 3D 18K 金棱面警长星徽纯色象牙白握把片、瘦身清晰机械鬼环瞄具与枪身 7 枚 `.45 ACP` 弹底进度灯（`M_N9DE_TallyPips`）；4K PBR 贴图（`Crown` / `Chassis`）+ 2K `Ivory`，全 6 套骨架网格（单持 Manny / 孤手 Left / 旧双持 r·l / MW19 双持 r·l）完整接入；
   - 服务器权威 `UM1911DeadeyeBountyComponent`：常驻被动物理攻击 `+25%`、有效射程 `+50%`、后坐力 `-25%`、枪械稳定性 `+25%`；每次暴击叠加 `+20%` 暴击伤害（最高 `7` 层，未暴击不中断），第 7 发「末发决算」命中任意部位必暴、命中弱点最终伤害 `×2.0`，切换武器或卸下装备重置；双持合并为同一共享进度条（字典序规范 `TrackedInstanceA/B` + `8` 槽 `RecentFireSeqs` 环形去重）。
2. **M1911 通用防滑纹 V3 原厂轮廓 1:1 精修升级**（`M1911GripUpgradeV3_20261227`）：
   - 对齐原厂 `M_N9_Walnut` 双侧不对称轮廓并配置 4 颗实心 3D 钛钢 Torx T15 螺钉，4K PBR（`Granular / Diamond / QuickDot`）+ 4-LOD + 死眼专属全轮廓版本 `SM_M1911_DeadeyeBounty_GripSurface`。
3. **全系 M1911 弹匣 `19.20°` 共轴纠偏 × 裂栓协议圆弧覆面透弹视窗 × M1911 透明聚合物弹匣双款**（`M1911MagAndWindow_20261227`）：
   - 将全部 12 套骨架内嵌弹匣与静态扩匣/聚合物弹匣（`SM_M1911_Ext`、`SM_M1911_Polymer_Standard`、`SM_M1911_Polymer_Long`）统一共轴至握把真实倾角 `19.20°`（消除旧厂 `11.35°` 带来的 `7.85°` 折角错位）；裂栓协议握把升级为紧贴外曲面的圆弧透明覆面视窗，内部余弹直视可读。
4. **准星下方巴洛克金雕 7 发弹底 GPU HUD × 第 7 发加兰德风格 A/D 随机清鸣音效**（`M1911DeadeyeHUD_20261227`）：
   - 单 DrawCall `MD_UI` 着色器 `M_N9DE_DeadeyeHUD`（4 张紧凑纹理，保持用户认可的精致纯金雕版本、退回未采纳的金光扩散脉冲）；用户选定候选 A/D 压制为 48 kHz / 24-bit 立体声 1P + 单声道 3P 空间音频（`SW_N9DE_FinalePing_{A,D}` + `*_3D` + `ATT` / `CON`）。
5. **正式定名「死眼赏金Deadeye Bounty」× 专属特殊握把「死眼防滑纹」提取、同步解锁与「死眼余势」联动**（`M1911DeadeyeGrip_20261228`）：
   - 提取象牙白曲面握把片为独立 4-LOD 静态网格 `SM_M1911_DeadeyeGrip`（直复用 `MI_N9DE_Ivory` `+0 MB` 显存），解锁传说枪身时自动同步解锁本特殊改造；常驻开镜耗时 `-5%` / 后坐力 `-15%` / 枪械稳定性 `+15%`，触发末发决算后获 6 s「死眼余势」（移动速度 `+10%` / 后坐力 `-15%`）。
6. **无损分件 CAD 拓扑减面优化 v3.1**（`M1911DeadeyeOpt_20261228`）：
   - `5 µm` 退化倒角焊除 + `split_edges` / `index_update()` / `PIN_B` 内部零撕裂塌陷 + `0.15 mm` 内缩同向 BVH 法线传递；枪身 4 槽 `113,949 → 56,239` tris（`-50.6%`，单持整模 `169,211 → 111,639` 低于原厂 `123,144`），独立握把 `27,012 → 7,346` tris（`-72.8%`，4-LOD `7346/3672/1836/918`，体积 `2.78 → 1.31 MB`）；0 贴图重烘、0 UV 撕裂、0 翻转法线、`pip_uvx=7/7`，UE 5.8 D3D12 1:1 实拍 `PSNR 39.77–49.59 dB`。
7. **M1911 专属 MW19 消音器开火声替换**（`M1911SupFireMW19_20261228`）：
   - 提取本地 GMod `[ARC9] MW19` 原包 `weap_mike_sup_fire_plr_01.wav` + 室外反射层，压制 48 kHz / 24-bit 1P 立体声 `SW_M1911_SupFire` 与 3P 单声道 `SW_M1911_SupFire_World`（配 `ATT_M1911_SupFire_3D` / `CON_M1911_SupFire`），经 `PistolAudioAssets::SuppressedFor(Definition)` 严格按 `ue_m1911` 隔离接入全 7 处 C++ 链路，零影响 Pit Viper / G18 / 沙鹰 / RSh-12。
8. **收尾全景审计 9 项联机/专服/性能加固**：
   - 双持共享单条防冲突、远端 `SimulatedProxy` 3P 弹底灯直驱 + `OnRep_State()` 异步预载尾发音频、晚进防幽灵音效、`PipsCaches` 脏检、专服 `-NullRHI` 双持/孤手隐槽与单/双持专属消音软路径、`PresentGunEvent` 消音竞态重试、专服音频预载短路及弹匣子件渲染旗标幂等锁死；UE 5.8 `-NullRHI` 独立冷启复检全 `63` 份资产 `issues=[]`。

## 2. 冗余清理与可逆归档

- 本批共将 **579 份**（`2,209,428,213 B` / `2,107.07 MiB`）本次对话产生的冗余中间阶段制品（R1/R2 模型与贴图、未优化 FBX、烘焙中间通道、旧版 `Before/` 阶段备份、重复/原始图标、`.blend1`、全部审片截图、GMod 试听提取临时文件、退回脉冲脚本、一次性诊断/QA 脚本与日志）经 100% 移前/移后 SHA-256 读回校验可逆归档至 `trash/`（`skipped_count = 0`，清理 `114` 个空目录）：
  - `F:/FPSGAMEData/trash/M1911DeadeyeBountyCloseout_20261228/`：`519` 文件，`2,199,325,354 B`（`2,097.44 MiB`，同盘隔离，不计 F 盘释放量）
  - `D:/FPS3D/FPSGAME/trash/M1911DeadeyeBountyCloseout_20261228/`：`52` 文件，`10,036,974 B`（`9.57 MiB`，同盘隔离，不计 D 盘释放量）
  - `C:` 对话 scratch 迁入 `D:/FPS3D/FPSGAME/trash/M1911DeadeyeBountyCloseout_20261228/C_Scratch/`：`8` 文件，`65,885 B`（`0.06 MiB`，**C 盘实际净释放 `0.06 MiB`**）
- 活跃制作区仅保留最终认可版可编辑 `.blend` 主工程、终稿 4K/2K UE 贴图、终稿优化 FBX、终稿 48 kHz/24-bit WAV 母带、原始参考骨架与核心回执（合计 `119` 文件 / `554.86 MB`）。
- 汇总见 [retired-summary.json](retired-summary.json)，逐文件 SHA-256 清单存于隔离区外 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M1911DeadeyeBountyCloseout_20261228/retired.json`。

## 3. SKILL 沉淀与验证状态

- 新增 [m1911-deadeye-opt-coaxial-mag-and-audio-contracts.md](../../../skills/ue5-weapon-workflow/references/m1911-deadeye-opt-coaxial-mag-and-audio-contracts.md)，并登记至 [skills/ue5-weapon-workflow/SKILL.md](../../../skills/ue5-weapon-workflow/SKILL.md) 与 [closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)。
- 静态与冷启校验：`validate_modification_copy_standard.py` `violations=0`；`audit_closeout_assets_ue5.py` `-NullRHI` 全 `63` 份资产 `issues=[]`；本机 `FPSGAMEEditor Win64 Development` 编链零报错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-28 18:58:59`，`98,142,208 B`）。`runtime_tested=false`（未主动启动交互式 UE 或多人 PIE）。
- 本机拆分共享宿主源码钩子与本地二进制资产依赖边界详见 [Integration/order.json](Integration/order.json)。
