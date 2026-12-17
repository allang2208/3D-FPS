# COD 快速投掷物系统（XM-108 / M-440 / M-84X）制作源与恢复说明

## 1. 仓库内可复现脚本与契约（随 Git 发布）
- `SourceAssets/Weapons/Throwables/`：
  - `source_mdl_parser.py`：Source MDL v49 骨骼与 `STUDIO_DELTA` 自动层解析器
  - `author_throwable_animations.py`：V13 11 条 120fps 1P 投掷动作重定向（零扭曲 + 原版微抖）
  - `author_frag_handheld_locomotion.py`：V14/V15/V16 5 条未拔销手持待机/行走/冲刺/收放与拉栓精修
  - `import_throwable_animations_ue5.py`：UE 5.8 无头 16 条 120fps 动画导入器
  - `throwable_motion_contract.json`：动作时钟与手雷握持挂点契约
  - `render_throwable_preview.py` / `compose_throwable_review.py`：Blender 预览与审片拼图脚本
- `Tools/Weapons/Throwables/`：30 份完整可复现脚本（XM-108 / M-440 / M-84X Blender 建模、PBR 合成、3-LOD FBX 导出、VFX/48kHz 音频合成、1×2 图标渲染、UE 5.8 无头导入、D3D12 验机与收尾资产优化 `optimize_throwables_closeout_ue5.py`）。

## 2. 本机保留二进制与密集样本（不随公开 Git 推送）
- **密集 120fps 动作样本（D 盘，`.gitignore` 忽略）**：`SourceAssets/Weapons/Throwables/Clips/A_Throw_*.json`（16 条，约 91 MiB）。
- **正式 UE 5.8 资产（F 盘 `Content`，`DefaultGame.ini` 已登记 `/Game/Weapons/Throwables` AlwaysCook）**：
  - `/Game/Weapons/Throwables/Animations/`（16 条 120fps `AnimSequence`）
  - `/Game/Weapons/Throwables/{XM108Frag,M440Incendiary,M84XStun}/`（15 份 Non-Nanite 网格，6 份 3-LOD 屏占比 `[1.0, 0.34, 0.14]` + 9 张无损收敛 `2K/2K/1K` PBR 贴图 + 6 份材质/实例）
  - `/Game/Weapons/Throwables/VFX/`（6 份特效网格 + 6 张 1K 贴图 + 9 份 SM6 材质）
  - `/Game/Weapons/Throwables/Audio/`（9 条 48kHz/24-bit 单声道 WAV）
  - 1×2 标准透明图标（`Content/ColdSteelData/Icons/ue_{xm108_frag,m440_incendiary,m84x_stun}_grenade.png`）
- **F 盘可编辑主工程与回执**：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/{XM108Frag,M440Incendiary,M84XStun}/`（`.blend` 主工程、`FBX/`、`Textures/`、`VFX/`、`Audio/`、`Reference/`）
  - `F:/FPSGAMEData/ArtProduction/Throwables/{CODQuickThrow_V1,XM108Frag_UE5_20261216,M440Incendiary_UE5_20261216,M84XStun_UE5_20261216,CloseoutAudit_20261217}/*receipt*.json`
- **退役归档（同盘 `trash/ThrowablesSystemCloseout_20261217/`，809 份 / 481.76 MiB，`sha256_mismatches=0`）**：
  - 逐文件 SHA-256 清单留存于 `F:/FPSGAMEData/ArtProduction/StorageLayout/ThrowablesSystemCloseout_20261217/cleanup-manifest.json`，摘要见 `Docs/Publication/ThrowablesSystemCloseout_20261217/cleanup-summary.json`。
