---
name: ue5-motion-workflow
description: UE5 游戏 3D 动作全流程工作流。提供双路线按需选用：① 本机 RTX 3080 Ti TensorRT FP16 NVIDIA MotionBricks（零 Colab/免审批/毫秒级全状态机与精确时间轴战斗动作生成，零评测 BVH 商用合规）；② Colab Ultra GPU HY-Motion 1.0 / 隔离版 Kimodo v1.2 纯文字生成与可选 FlowHMR 视频动捕。均经本地 Blender 5.1 完成 60fps 重定向、2-Bone IK 锁脚、480Hz 过阻尼次级物理与无缝循环精修，最后经 UE 5.8 后台无头导入。
---

# UE5 3D 动作生成、60fps 精修与后台导入工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 在包含 `FPSGAME.uproject` 的当前工作副本，先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产、批次输出和工作目录。工程 `Content/` 动作资产使用 `/Game/...` 包名引用；制作脚本从工程根或已配置的制作源根拼接相对路径；候选 `.npz`/`.bvh`/`.fbx`/预览与精修母带落入 `SourceAssets/<功能>/<批次>/`，导入回执落入 `F:/FPSGAMEData/ArtProduction/<功能>/<批次>/`，交付时在同一功能条目登记来源、正式包、回执与恢复状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

## 边界与原则

**已有坐卧动作的家具适配。** 先找同一角色最近获认可的进场、循环、离场版本及自然手部修订。用实际游戏导出物的缩放和接触面采样做对齐，分开处理座面、床板和毯面。保留支撑掌的接触时段，放松非承重手指，避免左右手全程同步绷直。动作根保留地面基准，区分原始脚部补偿与新分支已烘入的修正。男女骨架分别输出，并同步检查动作键、眼部轨道、时长、消费代码和 Cook 路径。JSON 软路径涉及的目录需要单独核对。

若用户要求录像，按实际视点瞄准并记录命中组件、实例及动作阶段。俯视时第一人称镜头会前移，胶囊中心外加固定眼高可能射过凳面。录像预算包含进出时长、对齐、循环停留和起身站定余量，按录制帧率换算，避免沿用较短动作的固定帧数。见[T8 适配配方](../../../Tools/WorldGeneration/HedgeMaze/CanopyRest/RestR5/README.md)。

- **零参考视频为默认路线**：日常人形 NPC 与类人怪动作默认走 Colab **HY-Motion 1.0 纯文字直出 3D 骨骼**（`hymotion_1b` / `hymotion_lite`），无需用户找参考视频；常规移动可补充免费光学动捕库；仅在用户提供指定参考视频时调用可选 `flowhmr` 通道。
- **选型权归用户**：Colab 阶段默认产出 **4 个种子候选** + `PREVIEW_<prefix>_sheet.png` 关键帧对比表 + `PREVIEW_<prefix>.gif` 同步动态预览 + `<prefix>_preview.html` 交互式 3D 预览 + 客观运动指标（位移、滑步速度 cm/s、接地占比、Jerk 平滑度）。**客观指标不代替视觉验收**，正式重定向和 UE5 导入以用户选定编号为准。
- **遵守工程安全与默认规则**：默认后台生成、Blender 5.1 无头精修、`UnrealEditor-Cmd.exe -nullrhi` 后台导入与保存；不主动启动 UE 编辑器 GUI，不声称已做 PIE 实机验收。
- **凭证绝不入库**：`MOTION_WORKER_TOKEN`、`HF_TOKEN` 与临时隧道 URL 仅存 Google Drive `FPSGAME_MotionBridge/config/token.txt`、Colab Secrets 或本机 `%LOCALAPPDATA%/FPSGAME/colab_motion.json`，严禁写入仓库、脚本或日志。
- **非人形怪边界**：HY-Motion 1.0 与 SMPL-H 仅面向**人形角色与类人怪**（14 名村镇 NPC、女巫、人形丧尸等）。四足/多肢/蠕虫类非人形怪仍使用本地 Blender 骨架脚本 + 60fps 烘焙 + 二阶动力学跟随。

## 引擎路由表（Colab GPU：HY-Motion 与 隔离版 Kimodo 双工坊）

| 动作需求 | 首选 `--engine` | 备用 / 补充 | 默认输出 | 适用要点 |
|---|---|---|---|---|
| **T4（15–16 GB）主力 / 日常 NPC / 循环走跑 / 需精准起止姿或 2D 路径约束的战斗** | `kimodo_soma` | `kimodo_soma_ardy` | 30fps 标准化 SMPL-H `.npz` + 原生 SOMA-77 `*_soma77.npz` + `.bvh` + `.html` | NVIDIA `Kimodo-SOMA-RP-v1.2`（可商用），独立工坊 `colab_kimodo_worker.ipynb`（`transformers==5.1.0` 隔离）；T4 自动 4-bit NF4 满血运行（~8 GB），单段 `0.5–10s`，支持多提示词与 `--constraints-json` |
| 奇幻/风格化战斗、施法、类人怪扑击/受击/倒地（A100/H100） | `hymotion_1b` | `hymotion_lite` | 30fps SMPL-H `.npz` + `.bvh` + `.html`（可选 `.fbx`） | 1.0B Flow-Matching DiT，推荐 A100/H100；英文物理动作描述 `< 60` 词，时长 `1–12s` |
| L4 24GB 显存或 HY 路线大批量探索 | `hymotion_lite` | `kimodo_soma` | 同上 | 0.46B 轻量化版本，T4 自动启用 Qwen3-8B NF4 |
| 指定参考视频 1:1 复刻（可选） | `flowhmr` | — | 同上 | 需在 HY 工坊 Cell 2 勾选 `INSTALL_FLOWHMR=True` 并传 `--ref-video` |
| **本机毫秒级全状态机 / 强打击感战斗招式 / 快速多变体迭代（免 Colab、免审批、商用合规）** | `motionbricks_local`（`run_motionbricks.ps1` + [本地管线规范](references/motionbricks-local-pipeline.md)） | `kimodo_soma` / `hymotion_1b` | 30fps 标准化 SMPL-H `.npz` + `.bvh` + 骨架表/GIF | 外置安装于 `E:/Tools/motionbricks`（RTX 3080 Ti TensorRT FP16 `2.2 ms / 11,839 FPS`），严禁使用 NVIDIA 评测 BVH，改用统一 `IDLE_BASE` 解析阶段关键帧驱动全态/战斗生成，接 Blender 5.1 60fps `TIME_KNOTS` + 2-Bone IK 锁脚 + 480Hz 过阻尼挂件物理与 UE 5.8 导入（仅限双足人形/类人怪，手指在 Blender 精修层叠加） |

详细连接架构、提示词写法与排障见 [Colab 动作管线参考](references/colab-motion-pipeline.md)；本机 MotionBricks 全状态机与战斗动作实战闭环（含商用合规红线、`TIME_KNOTS` 命中帧锁死、480Hz 重物物理、双足 IK 接地与死亡 Chaos 布料防浮空铁律）见 [本机 MotionBricks FP16 动作管线参考](references/motionbricks-local-pipeline.md)。

## 四步标准执行流程

### 1. 检查 Colab 动作工坊在线状态
- 用户双击桌面快捷方式 **`FPSGAME Colab 动作工坊`**，在 Colab 选择 A100 / H100（或 L4 配 `hymotion_lite`）并点击「全部运行」：
  ```powershell
  python Tools/MotionPipeline/colab_motion_client.py health
  ```
- 客户端自动走本地代理 `127.0.0.1:7897` 并从 Google Drive `FPSGAME_MotionBridge/session.json` 同步最新隧道；隧道波动时自动回退 Drive `inbox/outbox` 队列。

### 2. 纯文字生成多候选并落盘溯源与预览
- 默认生成 4 个候选落入 `SourceAssets/<Feature>/<Batch>/Candidates/`，自动输出对比图、GIF 与 `provenance.json`：
  ```powershell
  python Tools/MotionPipeline/colab_motion_client.py generate `
    --engine hymotion_1b `
    --prompt "A calm woman stands upright, gently clasps her hands near her chest, nods warmly with a slight welcoming bow, then relaxes her arms." `
    --duration 4.0 --num-variants 4 --seed 101 --prefix chapel_nun_greet `
    --out-dir SourceAssets/<Feature>/<Batch>
  ```
- 将 `PREVIEW_<prefix>_sheet.png`、`PREVIEW_<prefix>.gif`、`*_preview.html` 与指标表发给用户选定编号。

### 3. 本地 Blender 5.1 60fps 重定向与动作提质
- 用户选定候选后，使用 `Tools/MotionPipeline/run_blender_polish.ps1` 完成 **30→60fps SLERP 重采样 + 高斯去抖 + 2-Bone IK 自动锁脚 + 二阶弹簧惯性 + 可选无缝循环 + UE5 骨架 FBX 导出**：
  ```powershell
  powershell -File Tools/MotionPipeline/run_blender_polish.ps1 `
    -InputNpz SourceAssets/<Feature>/<Batch>/Candidates/chapel_nun_greet_v02.npz `
    -TargetRig SourceAssets/ChapelNun/<RigBlend>.blend `
    -OutputFbx SourceAssets/<Feature>/<Batch>/Masters/A_ChapelNun_Greet.fbx `
    -Fps 60 -RootMode in_place -FootLock -SecondaryMotion
  ```
- 若是循环待机/行走/奔跑，追加 `-Loop -LoopBlendFrames 12`；若是位移突进/闪避攻击，改为 `-RootMode root_motion`。详细参数与 UE5 运行时流畅度配置见 [Blender 精修与 UE5 导入参考](references/ue5-motion-polish-and-import.md)。

### 4. UE 5.8 后台导入与功能登记
- 编写导入清单 JSON 并经互斥保护脚本调用 `UnrealEditor-Cmd.exe -nullrhi`：
  ```powershell
  powershell -File Tools/MotionPipeline/run_ue_import.ps1 `
    -SpecPath SourceAssets/<Feature>/<Batch>/import_spec.json `
    -ReceiptPath F:/FPSGAMEData/ArtProduction/<Feature>/<Batch>/motion_import_receipt.json
  ```
- 导入完成后，在 `Docs/Production/README.md` 对应功能条目登记制作源、正式 `/Game/...` 包路径、回执与恢复版本，未选候选移入 `trash/<task>/` 并保留隔离外 SHA-256 清单，如实注明 `runtime_tested=false`。
