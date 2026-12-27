# 枪械改造件标准化、骨架托重塑、MW19 拍枪还原、左轮后坐力校准与 Pit Viper 穿模根治发布记录（2026-12-27）

本批为 2026-12-26 至 2026-12-27 **7 项枪械外观/模型/动作/数值/手感专项交付、收尾全景审计 4 项 P0 加固、双盘可逆归档至 `trash/` 与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8`，基于 `origin/main`（`9aad08274`）通过独立隔离临时索引精确重放本批改动并推送，不夹带并行会话未发布内容，不提交任何 UE `.uasset`、Blender/FBX 模型、贴图、Excel 或审片截图。

## 1. 本批核心交付（7 项主交付 + 4 项收尾 P0 加固）

1. **M16A2 × 3 零拼缝流线弧面接口 + `BPG-18M` 均衡后握把 4K PBR 升级**：
   - 3 套 M16A2 骨骼枪身（原厂 / 黎明裁决 / 星轨浑天仪）切除旧喇叭裙并重构 $C^2$ 连续流线收束座直抵 UGR-2 平面（0 拼接线）；
   - 重塑 `SM_UGR2_Balanced`（`BPG-18M`，4-LOD `[8136, 4068, 1952, 814]`、Non-Nanite、零碰撞、单槽 `MI_BPG18M_V2` 继承 `M_UGR2_Guard_Master` 原生支持 `WeaponWetness`，4K 流式贴图，侧板防滑筋纹匹配握把人体工学倾角）与双形态图标。
2. **三挺机枪（M249 / PKM / QJB-201）与 M24 先进底盘全量 UGR-2 接口纠偏**：
   - 全量校验并修复 `SK_M249_V7`、`SK_PKM_Manny_Modular`、`SK_LMG201_Cover10` 及 M24 先进底盘前段/默认握把/后托颈部衔接面、护圈与月牙扳机，4 套 2K 护圈贴图重烘合标（`TC_DEFAULT` / `TC_MASKS` / `TC_NORMALMAP`），全部绑定 `DA_FactoryWeapon_LOD` 4 级 LOD。
3. **`SSS-26M` 狙击骨架枪托全弧边 4K 战损重塑 × M24 玄脊碳纤维枪托水平校平**：
   - 全弧边 CAD 重模 `SM_M24_ReceiverStock_{Advanced,Native}`（`32,714` / `22,226` tris）与 `SM_SniperSkeleton_{SVCH,SVD}`（`15,484` tris 单槽 1 DC，较原 20 万面降面 13×），统一三枪水平顶脊与 `14–20 mm` 超短曲面直连，共享 4K 战损硬质阳极 `MI_SSS26M_Weathered`（原生 `WeaponWetness`）；
   - 修复 `SM_M24_CarbonSpine_Advanced` 颈后 `-4.06°` 下垂（$C^2$ 过渡 + `+4.104°` 水平校平 + `(J⁻¹)ᵀ` 法线锁，顶脊均值 `0.000°`）；补齐双形态图标（含独立调试改枪台 `1024²` 透明无框 PNG）。
4. **M4A1 / HK416 / M16A2（18 配置）/ QBZ-191 空仓拍枪 100% 原始 MW19 R8 Blender 源复刻还原**：
   - 60 条空仓换弹 `AnimSequence` 复刻还原原始 MW19 R8 展掌正面侧拍并保留全系大弹鼓零穿模直插（`-NullRHI` 60/60 加载无误）；本机禁用合成拍枪覆写（`SupportsMW19BoltSlap = false`；`origin/main` 原版 `M4HK416BoltSlapPresentation.h` 本身无合成 MW19 拍枪分支）。
5. **枪械专属改造件 24+1 项重平衡 + `dw715_target_wood_grip` 特殊图纸 + `pit_viper_vip_scales` 数值更新**：
   - 按最新平衡表与灵魂耗费更新 `Content/ColdSteelData/gunsmith.json`（含 `pit_viper_vip_scales`：`后坐力 -10% / 枪械稳定性 +10% / 腰射散布 -25%`）、`Content/ColdSteelData/items.json`（新增 `mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip` 并同步远端已发布 `qbz191_argent_*` 蓝图描述；其余 9 份属另批未发布图纸生成器产出，本机已同步）、`Source/FPSGAME/Weapons/GunsmithModificationTier.h`（`Dw715TargetGrip` 晋升 `Special`）、生成脚本与本机 `Docs/Weapons/枪械改造件总表_20261227.xlsx`；通过 `validate_modification_copy_standard.py`（`violations=0`）与 `verify_exclusive_rebalance.py`（`errors=0`）。
6. **左轮（DW715）与 RSh-12 后坐力系统接入校准**：
   - 新增 `Source/FPSGAME/Weapons/RevolverSingleRecoil.inl`（提取实机 UE 5.8 `WPN_root` 轨道），在 `GunplayRecoilMotion.{h,cpp}` 引入 `Definition`-keyed `FindTrack(Clip, Definition)` 区分共享动作轨的 DW715（`155/125/1.0`）与 RSh-12（`225/140/0.4271`）基线，确保减后坐力配件同步收敛枪口上跳与相机后坐；本机 `FPSGAMECharacterFiring.cpp` 同步接入 `UsesBasiliskMotion()` 与孤立左手 ADS 相机系数。
7. **Pit Viper 2011 全 7 套单/双持骨架网格上握把 Z-Fighting 根治与根骨 `_001` 修复**：
   - V2 严格全覆盖删面 + 纯 X 轴 `-1.05 mm` 内缩彻底根治 `PV2 / Chassis` 与 `PV2 / Grip frame` 共面闪动，并剥离 Blender FBX 包装 `EMPTY` 根除 `_001` 缺骨告警（冷启验证全 7 套 `bad001==[]`、5 份 `*_Skeleton.uasset` 零修改、MorphTarget/4-LOD/`MI_BareSkinV10` 全保）。
8. **收尾全景审计 4 项 P0 加固**：
   - 补全独立改枪台透明图标 `stock_sniper_skeleton_stock.png`；本机 `WeaponOwnershipPreloadSubsystem.cpp` 补齐三狙 `SSS-26M`/玄脊异步预载（专服零开销）；`SniperSkeletonStock.h` 与 `PistolGripSurface.cpp` 幂等锁死 1P 复用子件渲染隔离旗标与 `4500 cm` 剔除距；`Config/DefaultGame.ini` 补齐 `/Game/Weapons/LMG201/Cover10` 常驻 Cook。

## 2. 双盘可逆归档至 `trash/`（仅留最终认可版与恢复备份）

- 完整逐文件清单与 SHA-256 校验存于隔离区外本地文件 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/WeaponModStandardAndPitViperCloseout_20261227/retired.json`，汇总见 [retired-summary.json](retired-summary.json)。
- 本批共可逆归档 **463 个文件 / 1,231.28 MiB**（`skipped_count = 0`，全部经移后 SHA-256 100% 复核一致；同盘归档不计释放磁盘空间）：
  - **D 盘**（`D:/FPS3D/FPSGAME/trash/WeaponModStandardAndPitViperCloseout_20261227/`）：`414` 文件 / `880.94 MiB`（5 个 `Work/` 临时目录、`27` 份一次性探针/概念/QA 脚本、`5` 份 `__pycache__`）。
  - **F 盘**（`F:/FPSGAMEData/trash/WeaponModStandardAndPitViperCloseout_20261227/`）：`49` 文件 / `350.34 MiB`（5 个 `ArtReviews/Weapons/` 审片截图目录共 `41` 张图、`4` 个已由终稿 `Model_R1` 替代的 `Concept_R1/R2/R3` `.blend`/`.blend1` 目录）。
- 完整保留：全部最终可编辑 `.blend` 主工程、4K PBR 源贴图、`Before/` / `Backup_*` 改前 SHA-256 备份与 `restore_before.ps1`、导入回执及正式构建/导入/重平衡/校验脚本。

## 3. SKILL 知识沉淀

- 新增 [骨骼 FBX 根骨 `_001` 防坑、共面穿模根治、三狙水平后托与左轮后坐力校准工程契约](../../../skills/ue5-weapon-workflow/references/sniper-stock-revolver-recoil-and-zfight-contracts.md) 并登记至 [ue5-weapon-workflow/SKILL.md](../../../skills/ue5-weapon-workflow/SKILL.md)。
- 更新 [closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md) 固化骨骼枪身 `_001` 冷检、双形态改枪台图标、非 JSON 配件预载、复用渲染锁与 `AlwaysCook` 核查项。

## 4. 验证边界与本机非公开依赖

- 静态校验：`validate_modification_copy_standard.py`（`violations=0`）、`verify_exclusive_rebalance.py`（`errors=0`）、UE 5.8 `-NullRHI` 全量资产冷启回读通过（8 静态网格 Non-Nanite/4-LOD/非零屏占比/0 碰撞、13 骨骼网格 4-LOD/`bad001==[]`、60/60 动画有效、0 `_Staging`/`_Reference` 依赖）。
- 编链状态：6 份主业务 C++ 已入 `UnrealEditor-FPSGAME.dll`（`2026-12-27 02:29:20`），收尾新加固 3 份 C++ 已 0 报错编出 `.obj` 并入 `UnrealEditor-FPSGAME.lib`（`2026-12-27 11:13:44`，仅终步 DLL 覆写因其他并行会话后台 `UnrealEditor-Cmd.exe` 锁占用待并行释放后补链）。`runtime_tested=false`，未执行交互式 PIE 与真实多人会话。
- 本机专属未入公开库拆分文件（`FPSGAMECharacterFiring.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`）及本地二进制依赖边界详见 [Integration/order.json](Integration/order.json)。
