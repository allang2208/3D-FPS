# .50 Desert Eagle · FPSGAME Game R1

从[制作目录与功能索引](../../Docs/Production/README.md)进入。2026-12-17。游戏物品 `ue_desert_eagle`，弹药组 `ammo_50ae`。项目和制作路径依 [WORKFLOW §4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)。

## 来源和恢复

Game R1 已保存 107 个 UE 包，其中单持 14 条、双持左右各 14 条动作。FPSGAMEEditor Win64 Development 构建成功。首次 FBX 导入提示绑定姿势不完整，导入器记录了重建成功。未启动游戏，握姿、手指接触、节奏和联机表现仍待实机验收。

- [DE-50X × V9 定稿 R12](../DE50X_Thumb_R12_20261217/README.md) 仍为七段动作母版。使用用户提供的本地 Workshop 3529260905，Modern Warfare 2022 SWEPs - Pistols，`gmpublisher.gma` 内的 `v_decho.mdl` 及该版动作、声音制作源。原包作者、声源及再发行许可沿用原包记录，本轮没有获得或核实额外发行授权。保留在项目内部。
- [Game_R1 导出及回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Game_R1/) 下的 Export 存放 FBX、4K 贴图、声音、接触时间、图标和工作台模型。[UE 资产](../../Content/Weapons/DesertEagle/R12/) 映射到 `/Game/Weapons/DesertEagle/R12`。物品图标在 `/Game/ColdSteelData/Icons/ue_desert_eagle`。制作中间文件按工程根定位到 `Work/DesertEagle_Game_20261217`。
- [运行路径](../../Source/FPSGAME/Weapons/DesertEagleAssets.h) 和 [相机采样](../../Source/FPSGAME/Weapons/DesertEagleCamera.inl) 配合角色状态、枪匠、双持、角色全身和联机手枪事务。枪店标价 4250。可由装配台配方 `assemble_desert_eagle` 制作，标准弹药配方 `craft_ammo_50ae` 每批 28 发。起始军械库发放入口包含一把和 70 发备用弹，未改写任何玩家存档。
- [数据目录](../../Content/ColdSteelData/) 涉及 items、ammo_types、ammo-crafting-recipes、combat-weapon-formulas、gunsmith、gun-assembly 和 modular_outfits。catalog.json 记录了变更键、哈希和变更前副本路径。回退时按键处理，不能用旧整表覆盖之后的并行改动。

## 动作约定

| 动作 | 基础时长 | 游戏状态 |
|---|---:|---|
| 拔枪 | 1.233 秒 | 有弹与后锁分支，允许开火、瞄准提前接管 |
| 待机、瞄准 | 25.667 秒循环 | 共用呼吸相位，通过照门和准星标定瞄准 |
| 检视 | 5.100 秒 | 中断时清理未播放的声音，短暂保留上一帧手势 |
| 开火、末发 | 0.700 / 0.217 秒 | 半自动，开火间隔独立。末发后锁后才能转入空仓换弹 |
| 普通换弹 | 2.167 秒 | 双弹匣，222/180 秒入位。末段手臂混合回待机，弹匣保持在位 |
| 空仓换弹 | 2.267 秒 | 186/180 秒入位，196/180 秒可续接，219/180 秒结束复进 |

单持使用标准 Manny 层级和 V9 表面，64 个共用形态键近似母版逐帧手部变形。镜头按母版以 60 Hz 采样，随装备、检视及换弹时钟播放，尊重镜头强度设置。开火使用项目弹道与后坐反馈。冲刺、近战沿用工程手枪位移，双持和左手副武器采用工程独立单手动作并适配 DE-50X。第三人称由工程全身动作驱动，按沙鹰接触时刻调整。枪匠提供标准和竞赛扳机，未套用其他手枪的外形配件。

## 重建

可从归档 Export 直接用 import.ps1 后台导入。若不在默认制作根，指定 FPS_DE50X_ART_ROOT 到 DesertEagleArt20261216。导入回执放在工程 Work 子目录。catalog.py 将数据按键插入正式目录，遇到同名异值时停下。build.ps1 构建 FPSGAMEEditor，不启动编辑器。

从头制作需 R12 及上游工作缓存、项目 PitViper2011Integration20261002 手枪工程、Blender 5.1 和 R12 的 Python 环境。在本工具目录依序运行 Blender sources.py，Python correctives.py、poses.py、meshdata.py、camera.py、audio.py，Blender fbx.py、assembly.py、icon.py。archive.py 把源数据、脚本和已有回执复制到 Game_R1。UE 接入使用项目批次互斥，保存回执见 ue_import.json，编译记录见 build_receipt.json。命令行导入和编译不覆盖实机动画、听感或联机验收。
