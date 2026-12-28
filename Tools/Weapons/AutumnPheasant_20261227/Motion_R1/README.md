# 秋林飞雉 · 第一人称动作 R1

[Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R1/AutumnPheasant_Motion.blend) · [动作目录与逐帧审片](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R1/Review.html) · [全片](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R1/AP_All_60.mp4) · [换弹双机位半速](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R1/AP_Loading_05x.mp4) · [枪械模型 R4](../R4/README.md)

## 查看与编辑

- Blender 5.1 的 1 至 3399 帧以 60 fps 排列。默认停在持枪待机。按时间线标记选动作，使用空格播放。文本编辑器里的“00 • 动作帧表”列出每一段的起止帧。
- 每段是独立的七槽 Action。手臂、R4 机械骨、POV 相机、两枚新弹和两枚旧壳各自占一个槽，通过 NLA 时间线一起播放。要改整段时，各对象的条带应同步移动。四段换弹的动作标记另有抛壳和落位时间。母版嵌入材质所需贴图与 48 kHz 机械声轨。镜头和动作可独立调整。
- 审片页依赖相邻的两条视频，移动时一并保留 Review 目录。原速 56.65 秒，半速 22.20 秒。影片以 Blender 重开后的逐帧变换和网格进行 GPU 播放，按每个点主要四组权重取样，采用简化的实时材质。Cycles 三张关键帧直接在 Blender 母版中渲染，便于对照。半速片右侧附加的观察机位不参与第一人称动画。
- 时间线为分段审片，收枪与再次拔枪在画外切段。以原厂无镜外观为准，未制作瞄具附件动作、动态手套衣袖、第三人称、UE 资产或游戏逻辑。双管齐射使用新做的叠加后坐与现有响枪声。未制作额外闪光或命中效果。

## 取材及修正

R4 的枪械外观与活动骨，项目 M4 裸臂 V10，本机 MW22 Shotguns 3582884045 的 `mg_iw9_charlie725` 动作参考。采用项目 MW22 的 R6 骨骼求解器和 V9 坐标校准，按目标臂长和手掌参考绑定修正抓握。采用默认握持分支与对应移动附加层。以基础动画采样时长为准，待机取自然呼吸段，举枪、快速装填、冲刺、双管后坐及弹壳交接单独适配。新弹按两个独立输入轨道，旧壳从事件帧切换到本地抛物运动。检查范围为离线动画，未导入 UE。

`Grip.json` 统计四段握弹窗口每帧最深的左手与弹体近似包络交叠，校正后各段均值约 0.30–0.47 毫米，峰值约 1.64–3.12 毫米。它反映选定手部表面、弹体简化包络与软组织接触的估算，不能视为全身全帧零穿插。M4 原生腕肘形态保留，未模拟引擎动态修正。其他数据见 Timeline、Foley、Scene、Playback 与 Media 清单。

## 恢复版本

脚本在 `Tools/Weapons/AutumnPheasant_20261227/Motion_R1`。工作文件在 `Work/AutumnPheasant_20261227/Motion_R1`。R4 与其他枪械的源文件不改写。制作需要同一份本机输入和 R3/R4 一致的 Python、Blender 环境。

1. 使用 Python 3.11 运行 `decode.py`、`takes.py`。先用 Blender 后台运行 `build.py -- draft`，用 `Draft.blend` 运行 `evaluate.py` 得到手部采样。
2. Python 运行 `contact.py` 和 `mix.py`，再用 Blender 运行 `build.py -- release`。重新制作时从新鲜的 takes 开始，勿对已校正轨道重复应用 contact。
3. 重开动作母版，用 `evaluate.py` 回读变换，`stills.py` 渲染静帧。Python 运行 `film.py`、`film.py slow` 和 `deliver.py` 生成审片页和交付包。发布脚本只写新的 Motion_R1 目录。
