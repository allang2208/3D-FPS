# 密陵守卫重铠 · PlayerR1

> [本批清退与恢复](../Wardrobe20261226/Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

2026-12-26，玩家装备。沿用[秘陵祭卫 R8 高模与 R9 分件](README.md)，保留持戟领主、怪物数值和掉落。独立腰带不算套装部件。工程 `Content/` 实际指向 `F:/FPSGAMEData/Content/`。

## 穿戴与裁制

重甲分目第四套，ID 为 `priestess_guard`。使用一卷 `craft_plan_tailor_set_priestess_guard` 收录总览和五张分件图纸。单件配方 ID 在下表物品 ID 前加 `tailor_`。每件另选一匹面料，胸铠还消耗 1 块魔晶矿。

| 部位 | 物品 ID | 槽 | 占格 | 基础物防 / 魔防 | 金属锭 / 皮革 |
| --- | --- | ---: | --- | ---: | ---: |
| 翎盔 | `ue_priestess_guard_helmet` | 1 | 2×2 | 29 / 2 | 3 / 2 |
| 胸铠 | `ue_priestess_guard_cuirass` | 7 | 3×3 | 45 / 4 | 6 / 3 |
| 腿甲 | `ue_priestess_guard_legs` | 15 | 2×3 | 27 / 2 | 4 / 2 |
| 护手 | `ue_priestess_guard_gauntlets` | 3 | 2×2 | 13 / 1 | 3 / 2 |
| 战靴 | `ue_priestess_guard_boots` | 13 | 2×3 | 16 / 1 | 4 / 2 |

基础合计物防 130、魔防 10。强化上限 +10，单件按物品表的两条二次曲线取整，再乘裁制倍率取整。静态词条不跟随品质放大。五个指定槽位各自穿戴对应实物时，物理防御 +15%、负面状态持续时间 -20%。[计件与加成](../../Source/FPSGAME/Combat/PriestessGuardArmor.h)供战斗、属性页和浮窗共用。材质保底上限 10%，裁剪加成上限 15%。工单、学习记录和临时解锁沿用重甲现有事务。

## 来源与重建顺序

以下路径以工程根为起点。[脚本目录](../../Tools/PriestessGuardSet/PlayerR1/)中 `common.py` 以 `FPS_ART_PRODUCTION` 定位制作库，当前值为 `F:/FPSGAMEData/ArtProduction`。使用 Python 3.11、Blender 5.1 后台及 UE 5.8。按恢复需要执行相应步骤。恢复前保留活动文件，回执有记录的同名包不直接覆盖。

1. [外置制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/PlayerR1/)与 [R9](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R9/) 相邻。保留 R9 的 Authored、Binding、Maps、Drape、LP.blend 和上游高模、材质。先恢复领主共享的材质、纹理和 `DA_PG_Armor_LOD`。在本目录的工具中执行 `fit.py`，按各骨参考系、腰胯截面和手指权重制作 Kaitlin 三档网格。碰撞胶囊取自 Kaitlin 原生开叉重铠，布料约束取 R9。用 Blender 后台执行 `icons.py` 生成背包图标。使用贴图原件及实际分件，护手、战靴按重甲图标规则取单侧。
2. `run.ps1 -Stage wear` 从 R9 宿主发布 Jason 的分件和独立拾取件，再保存 Kaitlin 身体和本人视角、头盔遮罩及第一人称部件。24 组近景臂甲与护手沿用苍穹秘典的原生分指甲和腕口绑定，另存守卫材质版。世界与低头网格取 R9。头盔按头骨挂接，遮罩复用封闭盔母材质。袍摆用 Chaos，远景保留蒙皮。蒙皮、头挂和小型拾取件沿用三级 LOD，不开启 Nanite。拾取沿用 R9 碰撞策略及物品交互体，光追、距离场沿用供体和工程设置。未测运行开销。
3. `publish_wear.py` 按字段写入 `Content/ColdSteelData/modular_outfits.json` 与 `player_body.json`。执行 `profiles.py` 和 `run.ps1 -Stage waist` 生成裤腰及独立腰带配对。普通和靴型腿甲共用上口，保留未穿裤子时的上衣、现有扎腰与长袍内层回退。设置 `BACKPACK_FIT_SHIRT=ue_priestess_guard_cuirass` 后执行 [背包制作工具](../../Tools/BackpackFit/run.ps1) 的 `-Revision PriestessGuardPlayerR1` 批次。脚本只对本件胸铠登记配对。
4. `catalog.py` 写入 `Content/ColdSteelData/{items,source-combat-items,tailoring-recipes,heavy-designs}.json`、`Icons/PriestessGuardSet20261222/` 和 `Icons/ue_priestess_guard_*.png`。从最终透明图标提取裁剪线。沿用 [重甲目录和手记](../../Tools/Items/EquipmentBlueprint/Pages/Heavy/)。运行 [印刷工具](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs)，参数依次为[本套印刷目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-PriestessGuard/)、同一目录、Edge 路径、`Heavy --production-set=priestess_guard`。只输出六张正式跨页。再用 `folio.ps1` 从独立宿主发布。编号 123 直接取胸铠 UI 纹理，旧图集和专用武器编号不动。

## 恢复位置

本机 PlayerR1 共发布 123 个新包。穿戴、视角、拾取和遮罩 68 个。腰部 24 个，含双体型四款短上衣的世界及低头版本 16 个和四款腰带 8 个。背包 14 个蒙皮版本和 6 个刚性包体。UI 纹理 11 个，含五张物品图标与六张图册跨页。共享的 R9 材质、纹理和骨骼 LOD 设置不重复计数。

FPSGAMEEditor Win64 Development [本次编链](../../Saved/BuildEditor/build-20261226-081609.log)成功。资产保存期间有一次共享链接遇到 DLL 占用，释放后链接成功，[最终增量构建](../../Saved/BuildEditor/build-20261226-083441.log)返回成功，无剩余构建动作。项目指定的改造目录与附魔文案门禁报告零违规。

- [制作与发布回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/PlayerR1/) 中 `Jason.json`、`wear.json`、`outfit.json`、`catalog.json`、`waist.json`、`art.json` 分别记录各批次。正式包在 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/` 下的 Helmet、Cuirass、Legs、Gauntlets、Boots、Pickups、Player、Icons、Waist。图册在 `/Game/Items/EquipmentBlueprint/Pages/Heavy/T_Workshop_{set_priestess_guard,ue_priestess_guard_*}`。两处上级目录已有 Cook 收录。
- [背包制作批次](../BackpackFit20261024/PriestessGuardPlayerR1/) 对应 `/Game/Characters/BackpackFit20261024/PriestessGuardPlayerR1/`。依赖登记见 [fit_registry.json](../../Tools/BackpackFit/fit_registry.json)。
- `Before/` 是本机改前表。回退只合并本套 ID、对应配对键及图册记录，保留其他任务和存档。不可把旧的玩家配置整表写回。NAS 待备份。没有进行游戏、联机、动作或混穿验收。

## 2026-12-26 穿戴审图

首发后按要求单独做了 UE 5.8 D3D12 离屏检查。[审图目录](F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR1_20261226/)下 `Idle/Jason.png` 与 `Idle/Kaitlin.png` 是同机位三视图。姿势取各自 `Unarmed.Idle` 0.21 秒，按装备表挂头盔、臂甲、护手、靴型腿甲和战靴。未模拟持续运动的布料，未运行 PIE。前两批 `Studio`、`Posed` 仍在绑定姿势，不能用于动作判读。

第一人称使用 Eye 正式取景（已归档） 和材质分色（已归档），镜头按项目 16∶9、垂直视野 75°、近裁面 1 cm 设置。按冻结动作取景，未叠加运行时镜头偏移、头盔遮罩和界面。ASH-12 持枪时左下角能看进上臂袖筒，和手腕连接处是两个不同位置。结合 局部放大（已归档） 判断。旧的 `Idle` 仅使用全身图，Super 90 取景以 `Eye` 为准。

- `Detail/Arms.png` 为方便观察手臂而调整过角度的动作近景。`Detail/Coverage.png` 中绿色标出护手及臂甲上的皮革，`Detail/Elbows.png` 中浅蓝为内衬或锁甲。原生手臂皮肤标记色为洋红。分色只应用在临时审图场景。女版膝甲上方布料穿出见 `Detail/KneeFit.png`。臂甲外侧沿 UV 有拉纹，保留原材质待处理。
- `arms_assets.json` 记录正式资产、LOD 与材质。`profile_sections.json` 记录身体遮盖。按 24 个第一人称配置分别读回左右有效侧，Super 90 现役 MW22 武器用 M4 臂甲，旧 Super90 的静态参考另计。`coverage.json` 含 13 个动作各 15 个时间点及一次 M4 空手握拳。对每侧沿腕至肘的 0.5% 至 40% 取 41 圈，每圈 72 个方向，检查是否穿过护臂或护手。196 个姿势样本腕口均未测到空隙，最小轴向重叠估算约 3.2 cm。靠肘侧另测 21 圈，右臂 87% 至 92% 段有未命中方向，不能将腕口结果推广至整臂。骨轴偏离布面中心也会影响结果。拇指握拳净空记录见 `thumb_idle0.json`。
- [检查脚本](../../Tools/PriestessGuardSet/PlayerR1/) 中 `studio_host.ps1` 构建临时姿势求值模块，`native_host.ps1` 带入项目服装模块和着色器。`F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/PlayerR1/Review/NativeHost/` 的 Content、Plugins、Shaders 是活动目录联接，只用于加载。使用 `review.ps1` 的 Mesh、Detail、Eye 批次，`coverage.py`、`thumb.py` 按 UE 读回结果分析，`boards.ps1` 负责排版。临时测量数据在 `Work/PriestessGuardSet20261222/PlayerR1_Review/`。本次未覆写游戏资产。
