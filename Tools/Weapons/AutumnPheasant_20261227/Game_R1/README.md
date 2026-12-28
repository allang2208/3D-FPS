# 725双管散弹枪 · 秋林飞雉 · Game_R1

在 FPSGAME 中物品键为 `ue_725`，独立存档实例使用 `overUnderPaired` 保存 V 键模式。保留 R6 双孔机匣、水滴形顶杆、亮银浮雕、烤蓝与胡桃木。动画源为 Motion_R4 的 32 条动作，另派生两个只有一发备弹的动作。快速近战只用 A / B。725 可在村庄枪店购买，或在学会图纸后由枪械装配台制作。初始武器清单不发放 725 或其附赠弹药，既有存档的武器与弹药保持不变。

## Balance_R2 获取与伤害

- 村庄枪店售价 2200。沿用普通制作图纸 `craft_plan_assemble_725`。制作需要 8 个同种自选金属锭与 1 盒装配组件，免精密机件。金属品质和装配评分沿用工作台规则。旧工件按实付材料记录退款，`legacy_inputs` 只保留历史迁移用途。
- 每发基础射程 50 米。鹿弹和箭型弹由 `OverUnder725::ResolveProjectileCount` 统一指定为 12 颗。双管齐射消耗两发，发射 24 颗。独头弹仍为每发 1 颗。保留弹种与装备原有倍率，包括箭型弹伤害 90%、独头弹伤害 75% 和射程翻倍。
- 令 L 为强化等级，按 `CoreCombatFormula::Weapon` 计算并取整。整发攻击为 `264 + 26.4L + 体质 × (5.28 + 2.64L) + 精神 × (13.2 + 3.96L)`。各系数为 M870 同项的 3 倍，按 12 颗均分后每颗约为 M870 的 2 倍。无加成时单颗鹿弹为 22。
- 数据更新入口为 [balance_r2.py](balance_r2.py)，先有 Game_R1 表项，再运行它更新 5 张正式表。首次迁移快照保存在 `Work/AutumnPheasant_20261227/Game_R1/Balance_R2/Before/`。恢复旧平衡时只取对应记录，避免覆盖后续变更。编译使用 `build.ps1 -LogPrefix balance_r2`。

## 版本与恢复

- 制作根目录为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227`，可通过 FPS_ART_WEAPONS 改变 Weapons 上级配置。R6 和 Motion_R4 保留原版。Game_R1 下的 Source 含可编辑合并网格、FBX、4K 贴图、音频、三种图标、装配台件、骨架和动画清单。Tracks 保存可直接重建所有序列的 60 Hz 轨道，MotionInput 保存转换前的骨骼矩阵和骨名映射。
- 制作脚本在 `Tools/Weapons/AutumnPheasant_20261227/Game_R1/`。工作目录为 `Work/AutumnPheasant_20261227/Game_R1/`。从已发布版本恢复时复制 Source 和 Tracks 到同名工作目录，重做骨骼转换时把 MotionInput 内容放到相邻的 R6 工作目录。仅在独立、空缺的目标目录恢复，保留其他已发布版本。
- 从母版重制时依次运行后台 Blender 5.1 的 mesh.py -- icon、mesh.py -- export、assembly.py 和 reload_icons.py。普通 Python 的 prepare.py 读取本地 GMod 素材、R6 贴图与图标渲染源。UE 5.8 通过 author.ps1 -Stage ue_mesh 保存武器及专用资源，用 tracks.py 依据导入后参考姿势计算轨道和相机表，再以 -Stage ue_anim 保存动画。catalog.py 将图标发布到原始图目录，-Stage ue_assembly 制作装配台与装填图标资源，最后再运行 catalog.py 登记装配图纸。脚本对已登记的键只作保留，修改已有版本需另行迁移。
- 内容根目录为 `/Game/Weapons/OverUnder725`，默认网格为 SK_725_Manny。枪身材质使用 Walnut、Bluing、Chase 三个贴图组，ORM 和 DirectX 法线由 R6 提供。Chase 的游戏高度通道按纹理压缩用途转换为 8 位，16 位母图保留在 R6。三个裸臂槽位沿用 Manny 服装配置，弹壳四槽在界面和世界静态展示中剔除。
- 物品、装配、改造、伤害和服装在 Content/ColdSteelData 下的 items.json、gun-assembly.json、gunsmith.json、combat-weapon-formulas.json、modular_outfits.json 登记。背包使用 Icons/ue_725.png 和当前配方的运行时预览。改造图标由 AttachmentIcons20260913/FramedFirearms 提供。保留既有 12 号鹿弹、箭型弹和独头弹定义。
- 规则入口为 Source/FPSGAME/Weapons/OverUnder725Assets.h。共享逐发库存结算和服务器回执，跳过管式循环、泵动、管式装填器、开火抛壳。装填倍率由枪匠及角色属性统一结算，空仓只剩一发走单发时钟。双联快速装填是装填动作选项，无常驻外观附件。单发与齐射都遵守单击扳机，双发模式只在两发齐备时翻倍弹丸数和整次基础伤害，聚合射击保留独立的附魔规则。
- 使用 Tools/UI/validate_modification_copy_standard.py 完成表格文案门禁。build.ps1 仅构建 FPSGAMEEditor Win64 Development。publish.ps1 保留制作输入与回执。后台编译和资源落盘均不代表实机或联机验收。
