# MineZombies — 矿工僵尸 / 提灯矿工僵尸 轻量源目录入口

遵循 [工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)，大体积可编辑制作源、贴图、Blend 工程与 FBX 全部存放在 F 盘，本目录仅留轻量清单与索引。

## 1. 外置制作源（F 盘）
- 制作源根目录：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/`
  - 概念三视图：`Concept/MinerZombie_Body_3View.jpg`、`Concept/MinerZombie_Head_3View.jpg`
  - Meshy 7.1 素体/高精特写头模/骨骼/原始动作：`MeshyBody/`、`MeshyHead/`、`MeshyRig/`、`MeshyAnims/`（仅存脱敏回执与模型，不含 API Key 或签名串）
  - Blender 5.1 二次开发主工程与 2K PBR 增强贴图：`BlenderMaster/MinerZombie_Master.blend`、`BlenderMaster/Textures/`
  - 拆分硬表面功能道具工程与贴图：`Props/MineProps_Master.blend`、`Props/Textures/`
  - 母带化 48kHz/24-bit 单声道音效与溯源：`Audio/Master48k/`、`Audio/provenance.json`
  - 导出 FBX（角色素体 + 5 件功能道具 + 10 条 60fps 动作）：`Exports/{Character,Props,Animations}/`
- 生产回执与日志：`F:/FPSGAMEData/ArtProduction/MineZombies/V1_20261202/`（`import_receipt.json`、`ue_import.log`）
- 渲染自检图：`F:/FPSGAMEData/ArtReviews/MineZombies/V1_20261202/`

## 2. 可复现脚本（D 盘）
- [Tools/Monsters/MineZombies/](../../Tools/Monsters/MineZombies/)：`run_meshy_miner_base.py`、`run_meshy_miner_anims.py`、`enhance_miner_textures.py`、`assemble_miner_master.py`、`make_prop_textures.py`、`author_mine_props.py`、`polish_miner_anims.py`、`import_mine_zombies_ue.py`、`prepare_miner_physics_ue.py`

## 3. UE 正式资产与原生类
- UE 资产根：`/Game/Monsters/MineZombies/`（实体位于 `F:/FPSGAMEData/Content/Monsters/MineZombies/`）
- 原生 C++ 类：`/Script/FPSGAME.MinerZombie`（`矿工僵尸`）、`/Script/FPSGAME.LanternMinerZombie`（`提灯矿工僵尸`）、`/Script/FPSGAME.LanternMinerProjectile`、`/Script/FPSGAME.LanternBurnZone`
- F6 开发者生成入口：`MinerZombie`（矿工僵尸）、`LanternMinerZombie`（提灯矿工僵尸）
