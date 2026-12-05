---
name: ue5-motion-workflow
description: FPSGAME 3D 动作制作与 Colab Ultra 自动生成入口。用于人形 NPC 与类人怪纯文字生成 3D 骨骼动作（HY-Motion 1.0）、可选视频动捕（FlowHMR）、本地 Blender 5.1 60fps 重定向/锁脚/惯性精修及 UE 5.8 后台导入。
---

# FPSGAME 3D 动作工作流

**第一条（FPSGAME）　文件落盘与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 `Content/` 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

共用流程读取仓库发布快照：[ue5-motion-workflow](../_shared/ue5-motion-workflow/SKILL.md)，不要叠加重复镜像。

## 本工程工具与默认边界

- **Colab 服务端与 Notebook**：[colab_motion_worker.ipynb](../../Tools/MotionPipeline/colab_motion_worker.ipynb)（源码 [colab_motion_server.py](../../Tools/MotionPipeline/colab_motion_server.py)，构建器 [build_notebook.py](../../Tools/MotionPipeline/build_notebook.py)），桌面快捷方式 `FPSGAME Colab 动作工坊.url`。
- **本地调用、Blender 60fps 精修与 UE5 导入链**：[colab_motion_client.py](../../Tools/MotionPipeline/colab_motion_client.py)（默认走代理 `127.0.0.1:7897` + Google Drive `FPSGAME_MotionBridge` 自动发现/队列兜底）、[retarget_polish_blender.py](../../Tools/MotionPipeline/retarget_polish_blender.py)、[run_blender_polish.ps1](../../Tools/MotionPipeline/run_blender_polish.ps1)、[import_motion_ue.py](../../Tools/MotionPipeline/import_motion_ue.py)、[run_ue_import.ps1](../../Tools/MotionPipeline/run_ue_import.ps1)。
- **商铺礼仪 NPC 去僵硬 60fps 精修与 C++ 双骨 IK 踩步衔接**：见 [商铺女店员/礼仪 NPC 零僵硬 60fps 动作与 C++ 真踩步衔接规范](references/shopkeeper-organic-idle-walk-and-ik-pivot.md)（防广袖折腕套贴袖、统一地平面/骨盆高度、通过相循环起点、单次礼仪触发与 Two-Bone IK 踩步转身）。
- 遵循工程默认规则：后台生成、Blender 5.1 无头精修与 `UnrealEditor-Cmd.exe` 无头导入，不主动启动 UE 编辑器、不自动 PIE 验收；凭证仅留本机用户缓存或环境变量，严禁入库。
