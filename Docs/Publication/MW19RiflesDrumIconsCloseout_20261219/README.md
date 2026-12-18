# MW19 突击步枪体系、4K 精雕弹鼓、全枪械物理落匣与 16 长枪背包图标收尾发布记录（2026-12-19）

本记录汇总 2026-12-17 至 2026-12-19 本轮五项连续交付的源码范围、本地资产与恢复边界、归档清单及沉淀技能：

## 1. 交付内容总览
1. **M4A1 / HK416 / QBZ-191 MW19 动作与音效实机接入**（`M4A1_MW19_20261217` R8 → `Game_R6c`）：96 条 60 Hz 动作、12 条前握把参考、60 条 48 kHz 音效；混合甩匣换弹、Pchip 非线性甩鼓慢放（峰值 `48.7→17.2°/f`）与取鼓间隔动态匹配 `+75%` 属性、全 4 系前握把冲刺退出平滑恢复（`super_sprint_arm.py` + `EGripApproachMode::MW19Sprint / MW19Action`）、离心外甩抛鼓物理修正。
2. **全 6 支步枪共享双 4K PBR 精雕大弹鼓**（`DrumV2_MW19`）：覆盖 M4A1 / HK416 / QBZ-191 / AKM / A762（`0°` 竖直供弹塔）/ M16A2，共享 6 张非 VT 4K 贴图与干/湿 SM6 材质（`+0.0 MB` 增量）；原 6 份 `.uasset` 备份留存于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/Game_R6/Before/`。
3. **AKM / A762 MW19 动作接入与 47 条机械音效补齐**（`AKM_MW19_20261218` R1 → `Game_R1b`）：60 条 60 Hz 动作、8 条前握把参考、47 条增益校准机械/空仓拉栓/落鼓音效（100% 保留自带开火/消音/空击/暴击音库）；全 9 根 `WPN_*` 骨骼基准按各自 `LEGACY_IDLE` 归零、全 6 款弹匣/弹鼓与 11 组后握把对齐、纯客户端 `KnockoutDrum` 空仓撞落双鼓外抛物理。
4. **AKM/A762 前握把开火锁固 × 全 19 支弹匣/弹箱枪械换弹物理残留弹匣**（`DroppedMagazines_20261218`）：`FPSGunplayAnimInstance` 补齐 `AKM_MW19_R1/` 与 `OutgoingGrip` 根治前握把连射抽动；新建 `WeaponMagazineDrop.{h,cpp}` 与 18 套 `SM_DropMag_*`（`/Game/Weapons/DroppedMagazines_20261218/`），运行时按槽继承枪身与传说涂装材质（`+0.0 MB` 显存），纯客户端 `WorldStatic`-only 碰撞与 24 件环形池。
5. **全 16 支长枪背包动态图标 4 级调度修复 × 全枪族预载 × 31 张标准静态目录图**（`WeaponIconsAudit_20261218`）：基于实机 9 分钟 PIE 日志修复 `Pending.Contains(K)` 位置同步、4 级动态优先级（`T0 刚改装 > T1 已装备 > T2 当前打开面板 > T3 关闭仓库`）、零惩罚抢占、`LastFittingByInstance` 单机/联机自识别、着色器全代理并行预热与 `6s/10s` 编译宽限、`StageActiveSeconds` 防单帧卡顿误杀、`IsItemIconPanelOpen()` 覆全改枪台/仓库/商店、`Rig` 脏状态清理及 `ue_super90 / ue_svch / ue_svd / ue_m24 / ue_saiga12k / ue_ash12 / ue_m4a1` 全枪族预载修复；重绘 31 张标准目录 PNG（含修正 `ue_svch.png` `1536×640→800×320` 与新增 `ue_m249_no_bipod.png`）。

## 2. 沉淀技能（3 项）
- [ue5-gmod-workflow](../../skills/ue5-gmod-workflow/SKILL.md) & [定稿接入要点](../../skills/ue5-gmod-workflow/references/approved-to-ue.md)
- [ue5-weapon-workflow](../../skills/ue5-weapon-workflow/SKILL.md) & [全枪械物理残留弹匣与共享双 4K PBR 跨步枪弹鼓规范](../../skills/ue5-weapon-workflow/references/dropped-magazines-and-4k-drum-pbr.md)（同步至 `skills/_shared/ue5-weapon-workflow/`）
- [ue5-ui-umg-slate](../../skills/ue5-ui-umg-slate/SKILL.md) & [运行时图标准备与定向刷新](../../skills/ue5-ui-umg-slate/references/runtime-icon-pipeline.md)

## 3. 冗余与废案归档（`trash/`）
- 归档目录：`D:/FPS3D/FPSGAME/trash/MW19RiflesDrumIconsCloseout_20261219/`（已被 `.gitignore` 忽略，不入 Git）
- 归档总量：**`3,167` 文件 / `5,269.07 MiB`（`5.15 GiB`）**（含本轮临时 `Work/` 拷贝、M4A1 早期 `R1..R7` 与 `Game_R1..R5` 旧稿、被用户否决的 V1 `DrumAAA` 脚本/工程/贴图、初版概念图与散帧 QA PNG、Python `__pycache__`）
- 外部逐文件 SHA-256 恢复清单：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/MW19RiflesDrumIconsCloseout_20261219/trash-manifest.json`

## 4. 本机二进制资产与未入 Git 依赖
- 遵循 [Docs/AssetSetup.md](../../Docs/AssetSetup.md) 与 `.gitignore`：UE `.uasset`、4K 贴图、Blender `.blend`、FBX、音频 WAV、31 张本地目录 PNG 均留存本机 `F:/FPSGAMEData/` 与 `Content/`，Git 仅提交源码、配置、制作/QA 工具脚本、文档与技能。
- 本机最新构建：`FPSGAMEEditor Win64 Development`（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-19 00:22:39`，`86,777,344 B`）；`runtime_tested=false`（已通过 D3D12 无头实拍与批量校验，待用户 PIE 实机复核最终动态图标调度）。
