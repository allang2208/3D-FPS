# 液压重锤 V9 调整方案与制作记录

本轮按 [Concept F](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Reference/ConceptF_ValkyrieHeavyIndustry.jpg) 保留原配色与主要轮廓。V8 取帧和手部蒙皮点仅作为调整依据。设计余量不能代替新版本的实机测量。

## 参照与取舍

| 项目现有依据 | V9 采用的做法 |
|---|---|
| [WS1.1 制作规范](../../Docs/Weapons/weapon-surface-contract-20261001.md) 和 SVD Refine03 | 用干净的深灰缎面作基础。钢、黄铜与非金属按材质分区，细纹写入法线和粗糙度，底色只保留小范围边缘变化。 |
| [寂静猎手近景](F:/FPSGAMEData/trash/HK416LegendaryCloseout20261215/ArtReviews/HK416SilentHunter_20261214/D3D12_Raw/05_ue_macro_handguard.png) | 用窄亮边衬出暗面，保留拉丝方向，外壳仍是本款暖灰金属。 |
| [晨曦裁决近景](F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/D3D12_Raw/04_ue_macro_handguard_crystal.png) | 借鉴内外双层收边、斜面分界和灯窗暗衬。保留原来的金属配色和六段状态。 |
| [CAD 硬表面工艺](../../skills/ue5-weapon-cad-relief-workflow/SKILL.md) | 使用解析曲面、实体浅菱纹、切面与圆形外圈过渡、真实凹槽和分组 AO。 |

## 两个接触问题

- **前环脱开**。V8 重穿峰值的前端空隙约 1.44 mm。V9 延长游戏网格被包住的部分，在末端补入暗色细圈、金属收边和遮盖。按 V8 原有位移和 V9 局部几何计算，峰值时设计叠合约 2.46 mm。保留待机节奏、全部位移权重、六层增益和回弹时间。
- **左手穿插**。依据 [V8 蒙皮数据](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V8_Idle_20261215/UEMotion/V8Direct/) 和在用的基础动画，给第一人称 [液压拇指姿势层](../../Source/FPSGAME/Weapons/HK416HydraulicThumbNode.h) 增加局部旋转。按拇指两处骨点与原握姿的距离控制权重。离手时退出，保留其余四指、手腕、原动作资产、手臂和服装绑定。状态灯移到侧板上方。第三人称独立身体动画未调整。

## 金属与硬表面

- 4K 共用图集中独立区分 11 种表面。暖灰缎面、暗钢、黄铜、抛光细边和亮杆采用各自的干燥粗糙度，基值分别为 0.412、0.438、0.362、0.305 和 0.232。微珠颗粒、方向性拉丝、凹处消光和磨亮边缘分别叠加。未加满版划痕。
- 2K 烧蓝部分保留蓝紫至暖金的色序。贴图流送及 4K 三张、2K 四张的数量不变。暗色密封面、灯窗和聚合物不采用整片金属响应。湿润度连接现有 `WeaponWetness` 参数，内芯发光保持独立。
- 保留原角色材质的 UV、刻印和法线。后握把使用与原始开发配方一致的 `Lower_Body` 纹理组，弹匣读 `Accs_1003`，后托读 `Stock`。原版 HK416 和其他外观的共享母材质未修改。

## 按版本重建

D 盘脚本在 [Tools/HK416HeavyHydraulic_20261214](../../Tools/HK416HeavyHydraulic_20261214/)。下列顺序先生成基础图集，再写入运动分区。请保留 [V8 回退包](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/BeforeV9/) 和公共 V5 源文件。

1. Blender 5.1 后台执行 `step1b_build_heavy_hydraulic_blender.py -- --phase=build --v9`。
2. 外部 Python 执行 `step1a_generate_pbr_textures.py --v9`。
3. Blender 以 `-- --phase=finish --v9` 执行 step1b，随后执行 `step8_idle_blender.py -- --v9`。完成后使用 [V9 Editable](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/Blend/HK416_HeavyHydraulic_V9_Editable.blend)，Atlas 文件是制作中间版。
4. 后台编译 `FPSGAMEEditor`，用 UE Python commandlet 执行 [step11_import_v9.py](../../Tools/HK416HeavyHydraulic_20261214/step11_import_v9.py)。只替换同名的五个外观分区，继承现役裸臂和骨架。step2 与 step9 的默认入口仍为历史批次。
5. 用 step4 和 `--compose` 生产改枪台两图，用 `ColdSteelWeaponIconCatalog` 离屏生产专属目录图，最后运行 step7 入库。图标使用静止姿态。
6. [批次目录](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/) 下分开保存 Blend、Exports、Bake、Textures、IconsRaw 与回执。旧版工具和涉及的共享代码快照在 BeforeV9。回退时只合并对应修改并移除 V9 姿势层引用，保留无关并行工作。本批 NAS 快照尚未登记。
