---
name: ue5-motion-workflow
description: FPSGAME 3D 动作制作与多引擎生成入口（本机 MotionBricks FP16 毫秒级状态机/战斗动作 + Colab HY-Motion 1.0 / Kimodo v1.2 / FlowHMR）。统一接本地 Blender 5.1 60fps 重定向/锁脚/480Hz 挂件物理精修及 UE 5.8 后台无头导入。
---

# FPSGAME 3D 动作工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 `Content/` 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**多段怪物攻击**　修改出手速度时将蓄力、接触、回弹和收势分开处理，重采样实装片的牙尖与锤端，联动更新判定、音效和波前。[钟尾棘蟒与魔偶实例](../ue5-monster-workflow/references/hedge-serpent-combat-closeout.md)。

**分段变身和联机重播。** 锁定已选动作的原帧率、终点键和接触帧，按指尖、脚掌等真实位置发射特效。重新定时后同时调整握持、松手、材质切换和余波。多形态共用一条姿态时间轴。用服务器起始时刻区分各轮演出，考虑快速解除后重启时客机可能收不到中间状态。新一轮回收旧组件并隔离旧加载回调，晚加入按进度取帧，校时后保持同轮帧号单调。已经结束时直接装配终态，恢复各档显隐并释放临时数据。参见[午后变身](../../Plugins/AfternoonTraveler/Source/AfternoonTraveler/Private/AfternoonTide.cpp)。

共用流程读取仓库发布快照：[ue5-motion-workflow](../_shared/ue5-motion-workflow/SKILL.md)，不要叠加重复镜像。

## 本工程工具与默认边界

- **Colab 服务端与 Notebook（双工坊严格隔离）**：
  - HY-Motion 工坊：[colab_motion_worker.ipynb](../../Tools/MotionPipeline/colab_motion_worker.ipynb)（源码 [colab_motion_server.py](../../Tools/MotionPipeline/colab_motion_server.py)，构建器 [build_notebook.py](../../Tools/MotionPipeline/build_notebook.py)），桌面快捷方式 `FPSGAME Colab 动作工坊.url`。
  - Kimodo v1.2 隔离工坊（T4 满血 NF4 主力）：[colab_kimodo_worker.ipynb](../../Tools/MotionPipeline/colab_kimodo_worker.ipynb)（源码 [colab_kimodo_server.py](../../Tools/MotionPipeline/colab_kimodo_server.py)，构建器 [build_kimodo_notebook.py](../../Tools/MotionPipeline/build_kimodo_notebook.py)），桌面快捷方式 `FPSGAME Colab Kimodo 动作工坊.url`，独立 Drive 桥接 `FPSGAME_KimodoBridge`。
  - **本机 MotionBricks v0.2.0 SOMA 实时姿态补间与全状态机引擎（常驻备选主力路线）**（外置安装 `E:/Tools/motionbricks`，RTX 3080 Ti TensorRT 10.8 FP16 `2.2 ms / 11,839 FPS`，免 Colab / 免审批 / 零评测 BVH 商用合规）：启动器 [run_motionbricks.ps1](../../Tools/MotionPipeline/run_motionbricks.ps1)、SOMA→SMPL-H 22 导出桥接 [motionbricks_bridge.py](../../Tools/MotionPipeline/motionbricks_bridge.py)、完整固化实战规范 [motionbricks-local-pipeline.md](../_shared/ue5-motion-workflow/references/motionbricks-local-pipeline.md)（已于 `ChainWatcher` 全 8 态验证，含统一 `IDLE_BASE` 锚点、`TIME_KNOTS` 玩法时间轴锁死、480Hz 过阻尼重物物理、2-Bone IK 双足贴地与死亡布料安全门禁）。
- **本地调用、Blender 60fps 精修与 UE5 导入链**：[colab_motion_client.py](../../Tools/MotionPipeline/colab_motion_client.py)（默认走代理 `127.0.0.1:7897` + 双 Drive 桥接自动发现/队列兜底，`--engine kimodo_soma` 自动路由至 Kimodo 隔离工坊）、[retarget_polish_blender.py](../../Tools/MotionPipeline/retarget_polish_blender.py)、[run_blender_polish.ps1](../../Tools/MotionPipeline/run_blender_polish.ps1)、[import_motion_ue.py](../../Tools/MotionPipeline/import_motion_ue.py)、[run_ue_import.ps1](../../Tools/MotionPipeline/run_ue_import.ps1)。
- **商铺礼仪 NPC 去僵硬 60fps 精修与 C++ 双骨 IK 踩步衔接**：见 [商铺女店员/礼仪 NPC 零僵硬 60fps 动作与 C++ 真踩步衔接规范](references/shopkeeper-organic-idle-walk-and-ik-pivot.md)（防广袖折腕套贴袖、统一地平面/骨盆高度、通过相循环起点、单次礼仪触发与 Two-Bone IK 踩步转身）。
- 遵循工程默认规则：后台生成、Blender 5.1 无头精修与 `UnrealEditor-Cmd.exe` 无头导入，不主动启动 UE 编辑器、不自动 PIE 验收；凭证仅留本机用户缓存或环境变量，严禁入库。

制作天文台、伐木场、采石场和渔夫的动作时，先确定接触点、实际服装与工位。 见[员工动作与工位接触](references/outpost-worker-contact.md)。
