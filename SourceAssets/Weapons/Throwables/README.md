# COD 快速投掷物系统（XM-108 / M-440 / M-84X）制作源与恢复说明

## 2026-12-18 手雷握持修订 GripV17

三款在用手雷共用 `/Game/Weapons/Throwables/Animations/A_Throw_Frag_*` 的 10 条动画。按 `ThrowableTypes.h` 和 `FPSThrowableComponent.cpp` 选择弹体、握片、保险销及指环。直立投掷物、长矛的 6 条动作保持原版本。

| 动作 | 这次调整 |
|---|---|
| HeldIdle、CookIdle | 对 8 秒循环的右臂和腕部做环形平滑，保留初始握姿、缓慢呼吸和左手动作。 |
| HeldWalk、HeldSprint | 按 115、82 个采样间隔对齐两步循环。减小右腕起伏和额外回摆，运行时衔接步相、平滑速度变化与落地回弹。 |
| HeldDraw、HeldHolster、DrawPinPull、QuickThrow、Release、Cancel | 保留原始关键帧。镜头与双臂分开处理蓄力和回弹。提前取消时按拔销进度退回，手持模式不再完整播放放下再拿起的动作。 |

全部 10 条使用独立的 `BC_ThrowableArms`。100 倍导入根缩放会放大默认压缩的平移误差。压缩目标为 `SK_FrostSword_Arms`，ACL 误差阈值 `0.00001`，保留 120 Hz 采样。继续使用 `hand_r → WPN_root` 刚性握点。脱销对应动作 0.400 秒、拉栓状态 0.448 秒，速投和普通释放的出手时点分别为 0.833 秒和 0.300 秒。未改引信、扣弹、弹道和服务端判定。

### 制作与恢复

- D 盘沿用本目录下的 `Clips/`、`throwable_motion_contract.json`、[循环精修脚本](polish_grenade_loops.py)和[导入器](import_throwable_animations_ue5.py)。精修直接读取本次保留的旧版 120 Hz 骨骼样本，无需恢复历史 GMod 解包缓存。脚本依赖 NumPy、SciPy 和工程 `SourceAssets/Kukri20261020/Work/ue_sword_dump.json`。
- F 盘[本批目录](F:/FPSGAMEData/ArtProduction/Throwables/GripV17_20261218/)保存 [修改前清单](F:/FPSGAMEData/ArtProduction/Throwables/GripV17_20261218/before.json)、[UE 保存回执](F:/FPSGAMEData/ArtProduction/Throwables/GripV17_20261218/import_receipt.json)和[逐帧对比](F:/FPSGAMEData/ArtProduction/Throwables/GripV17_20261218/grip_comparison.json)。工程 `Content/` 联接到 `F:/FPSGAMEData/Content/`。正式包位于 `Weapons/Throwables/Animations/`。
- 在工程根运行 `python -B SourceAssets/Weapons/Throwables/polish_grenade_loops.py --input-clips F:/FPSGAMEData/ArtProduction/Throwables/GripV17_20261218/Before/SourceAssets/Weapons/Throwables/Clips` 可从原样本重制 4 条循环并登记 5 条手持动作。旧版整库导出脚本会覆盖这些曲线，重制时最后应用本步。导入时将 `THROW_ONLY_CLIPS` 设为 10 个 `A_Throw_Frag_*` 完整名称的逗号分隔列表，`THROW_RECEIPT_DIR` 指向新批次，沿用工程互斥和无界面导入。
- 回退依据为本批 `Before/` 中的相对路径，含原 10 条 JSON 和 10 个 UE 包、导入器、动作表及组件源码。回退时按差异合并源码，避免覆盖后续改动。旧包不引用新增的 `BC_ThrowableArms`。NAS 待备份。

离线读回每版 2,595 个采样点，按相同的掌内偏移重建右手握点，压缩与源姿态的最大位置差从 9.3414 mm 降到 0.0041 mm。该指标不包含玩家输入、镜头和状态混合。未进行游戏内或联机测试。

开发模块为 [UnrealEditor-FPSGAME.dll](../../../Binaries/Win64/UnrealEditor-FPSGAME.dll)，2026-12-18 19:45:05 落盘。首轮 [18 项编译和链接](../../../Saved/BuildEditor/build-20261218-193325.log)成功。补入取消衔接后，共用构建已生成新版组件和模块，[最后一次 FPSGAMEEditor 构建](../../../Saved/BuildEditor/build-20261218-193828.log)返回 `Target is up to date / Succeeded`。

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
