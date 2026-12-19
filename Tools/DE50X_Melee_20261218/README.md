# .50 Desert Eagle · 单持快速近战 · 2026-12-18

1. 从[制作目录与功能索引](../../Docs/Production/README.md)进入沙鹰项目，按[存储规则 4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)区分制作源和正式资源。制作版本为 [DE50X_Melee_20261218](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DE50X_Melee_20261218/)，工作目录为 `Work/DE50X_Melee_20261218`。
2. 读取用户提供的本地 GMA，Workshop 3529260905，武器类 `mg_iw9_decho`，模型 `models/zeron/v_decho.mdl`。记录 111 至 113 为挥空 01 至 03，114 至 116 为对应命中。实际来源和 SHA-256、父骨、事件和脚本映射见 `source.json`。不执行 Lua，不改写本地原包。
3. 目标是项目已有 DE50、V9 手模及 R13 单持骨架。游戏资源目录为 `/Game/Weapons/DesertEagle/QuickMelee_20261218/Single/Animations`，命名为 `A_DE50_melee_{miss|hit}_{01|02|03}[_empty]`。6 个源动作各生成有弹、空仓两种版本。空仓从原项目后锁待机姿势取得套筒与挂机杆状态。双持、独立左手和原有 R3 近战转枪保持原有入口，原单持近战保留为资源缺失时的回退。
4. 30 Hz 原始动作有 40 个采样点，时长 1.30 秒。Lua 挥空与命中的 Length 字段分别为 0.6 和 0.3。游戏按骨骼序列完整时钟播放，以免截断回收。源第 8 帧从零计数，最大前伸时为 0.267 秒。按 180 Hz 重定向，120 Hz 导出，接触点对应第 32 帧。相机骨的相对运动烘入视模，游戏保留现有镜头与近战反馈。
5. 右手采用 R12 持枪接触，左手离枪时跟随源腕掌和指骨，按 V9 骨长和肘部极向量求解。接触前的两种结果共用同一条挥击，接触后两个源帧内接回对应命中轨，避免命中时从第一帧重播。回位接当前有弹或空仓握姿。
6. 复用现有快速近战组件成功动作序号循环选择。角色在取样视模前推进技能时钟，动作加速作用一次。命中、挥空共享体力、冷却和伤害逻辑。客户端本地命中活目标时可先切换表现，伤害和奖励沿用原权威规则。沿用项目现有命中音效及挥空静音设置，不额外叠加 GMod 音效。

## 制作和恢复

Python 3.11 依次运行 `ingest.py` 与 `retarget.py`，Blender 5.1 后台执行 `export.py`。母版位于 `Motion/Export/Single/DE50_Melee_V9.blend`。在独立工程运行 `stage.ps1`，再用 `publish.ps1` 增量发布。按 `runtime_files.txt` 按需合并源码，使用 `when_free.ps1` 构建 FPSGAMEEditor，最后 `archive.py` 归档。本次没有启动游戏或执行验收，实机反馈由用户确认。
