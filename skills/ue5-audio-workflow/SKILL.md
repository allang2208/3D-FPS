---
name: ue5-audio-workflow
description: FPSGAME 音频制作与 Colab Ultra 自动生成入口。用于游戏 SFX、视频同步 Foley、环境循环、BGM 与中英文 NPC 语音的远端生成、48kHz/24-bit 母带化及 UE5 后台导入。
---

# FPSGAME 音频工作流

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**同一武器的满层和处决音。** 同一权威事件只选一个声音，处决优先。广播与状态副本按射手和事件编号去重。房主、客机射手与旁观者各走一条播放路径。淘汰独立试听时先核对混音是否还引用该声源。见[双持网络声音](../../Docs/Publication/G18Pulse18_20261230/Integration.md#网络事件与声音)。

**多段怪物攻击**　用动作序号和服务器起时去重，短音按延迟定位，循环按姿态时钟恢复。分清独立母带、共用声部和仍供重制的历史输入。[钟尾棘蟒与魔偶实例](../ue5-monster-workflow/references/hedge-serpent-combat-closeout.md)。

**短促武器反馈。** 保留用户选定的干声源与许可。需要在密集开火中听清的快门、棘轮等提示，用同一枪声、间隔和电平做前后对照。结合有效时窗、母带峰值和 SoundWave / 播放端两级倍率调整，注意复位细节及左右声道同步限峰。锁定和普通进度可分并发组，按实际升层播放，续时不重复。参考[精密快门 J](../../Tools/Weapons/PitViperPenumbra_20261229/README.md)。

### 可切换模式的枪声

用户选定候选后从试听 WAV 制作第一人称和空间版本。若试听版已有定稿混音，直接保留其瞬态和音高。远端由同一次开火事件解析空间声。消音、末发、双持和晚到事件分别处理，参见[手炮声音分流](../ue5-weapon-workflow/references/ferro-mode-and-assembly.md#声音分流)。

[弹射触发音的选样与联机播放](references/ricochet-trigger.md) 记录 ASH-12 双传说制作中可复用的处理方式。

共用流程读取仓库发布快照：[ue5-audio-workflow](../_shared/ue5-audio-workflow/SKILL.md)，不要叠加重复镜像。 为什么：共用流程只维护单一来源，避免工程入口与个人维护源漂移。

## 本工程工具与默认边界

- **Colab 服务端与 Notebook**：[colab_audio_worker.ipynb](../../Tools/AudioPipeline/colab_audio_worker.ipynb)（源码 [colab_audio_server.py](../../Tools/AudioPipeline/colab_audio_server.py)，构建器 [build_notebook.py](../../Tools/AudioPipeline/build_notebook.py)）。
- **本地调用与母带/导入链**：[colab_audio_client.py](../../Tools/AudioPipeline/colab_audio_client.py)（默认走代理 `127.0.0.1:7897` + Google Drive `FPSGAME_AudioBridge` 自动发现/队列兜底）、[master_audio.py](../../Tools/AudioPipeline/master_audio.py)、[import_audio_ue.py](../../Tools/AudioPipeline/import_audio_ue.py)、[run_ue_import.ps1](../../Tools/AudioPipeline/run_ue_import.ps1)。
- **领域专项音频规则**：
  - 近战与副手盾牌战斗音频（拟音母带、多人子系统、距离早筛与零双播多播）：[melee-shield-combat-audio.md](references/melee-shield-combat-audio.md)
  - 全界面按钮与栏位交互音效：[ui-audio-feedback.md](../ue5-ui-umg-slate/references/ui-audio-feedback.md)
  - 枪械开火/消音/换弹：[weapon-audio.md](../ue5-weapon-workflow/references/weapon-audio.md)
  - 怪物状态音与循环：[monster-audio.md](../ue5-monster-workflow/references/monster-audio.md)
  - 天气雷声起音与混音：[cloud-lightning-audio.md](../ue5-weather-workflow/references/cloud-lightning-audio.md)
  - 建筑水声与喷泉循环：[fountain-water-audio.md](../ue5-pcg-building/references/fountain-water-audio.md)
- 遵循工程默认规则：后台制作、母带与 `UnrealEditor-Cmd.exe` 无头导入，不主动启动 UE 编辑器、不自动试听或验收；凭证仅留本机用户缓存或环境变量，严禁入库。

采集命中、采尽碎裂或机枪塔远端枪声，按需读取[采集与机枪塔播放时序](references/harvest-turret-playback.md)。
