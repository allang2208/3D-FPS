# 725 秋林飞雉 · 护木导轨与左手抓握

恢复版本为 `AutumnPheasant_20261227/Foregrips_R1`。沿用原厂 725 的胡桃木护木、长短管、可换枪托与原有照明座，原厂状态不留空座。选择 `underbarrel` 的握把后，带导轨的完整握把和贴合护木的金属底座一起出现。装配将整个组件挂在活动骨骼 `tag_guard_attach`，随双管折开，独立于瞄具和战术挂件。此为游戏专用外观资产。

## 实装映射

| 改造项 | 模型来源 | 手型参考 |
| --- | --- | --- |
| 垂直握把 | VGR90S | vertical |
| 战术垂直握把 | SVF4K | vertical |
| 45°侧倾握把 | KAG45M | canted |
| 棱镜阻手器 | PRX7H | prism |
| 人体工学握把 | HRX8M | angled |

原厂护木保留原版动作。五款使用 Super90 已认可的模型、4K 材质、数值和通用图标，战术垂直握把沿用共享设计图。为 725 独立制作贴合底座和四个手型参考动画。待机、瞄准、开火、检查、切换、近战与装填使用原动作时钟。手型按护木局部空间接触程度加权，离枪时保留原装填和战术冲刺左手动作。第三人称的持枪配方使用适配后的 725 参考。

## 复作与恢复

- 通过 `ue.ps1 -Stage source_pose` 从原项目的 Super90 和 725 提取基础姿势。用 Blender 后台运行 `fit_inputs.py` 提取制作源，`models.py` 把弧形底座与五种自带轨道的握把合并。原始绑定数据和坐标均以同项目母版为准。各款 PBR 绑定在 UE 发布阶段复用正式材质。Blender 中的导入槽名用于定向赋材质。
- `retarget.py` 用 Python 3.11、NumPy 与 SciPy 迁移肩、肘、手腕、扭转骨和 19 根手指骨骼，保留 725 原有右手与枪械通道。两种垂直型使用同一组手指曲线。参考姿势与实际动画由 `Weapons/GripPoseLayer.cpp` 混合。
- Blender 后台运行 `forend_icon.py`，然后用 PowerShell 7 运行 `frame.ps1`，复用 Icons_R2 提取的标准边框。通过 `ue.ps1 -Stage publish_assets` 发布 5 款四级 LOD 网格、4 段参考姿势及 2 张原厂护木 Texture2D。使用项目统一队列的 `Build-Editor.ps1` 编译 FPSGAMEEditor。
- `install_catalog.py` 仅更新 `Content/ColdSteelData/gunsmith.json` 的 `ue_725`。之后用 `Tools/UI/validate_modification_copy_standard.py` 执行文案门禁。最后 `archive.ps1` 归档制作输入与回执。回退仅提取原表的 725 行，保留其他武器的并发变更。
- UE 路径为 `/Game/Weapons/OverUnder725/Foregrips`，图标在 `/Game/ColdSteelData/AttachmentIcons20260913` 与 `FramedFirearms`。Content 实盘为 `F:/FPSGAMEData/Content`。制作源在 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Foregrips_R1`，工作目录为 `Work/AutumnPheasant_20261227/Foregrips_R1`。
- 本次按后台规则接入。第一人称手掌接触、动态换弹、战术冲刺及多人画面尚未实机验收。
