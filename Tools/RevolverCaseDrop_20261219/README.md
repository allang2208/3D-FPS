# 715、RSh-12 弹壳物理与落地声 · Game R4

[制作目录](../../Docs/Production/README.md) · [原包与裁切记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RevolverCaseDrop_20261219/Audio/source.json) · [正式音效](../../Content/Weapons/DanWesson715/CaseImpactR4/) · [发布回执](F:/FPSGAMEData/ArtProduction/RevolverCaseDrop_20261219/GameR4/published.json)

## 声音范围

用户选择只在空弹壳实际碰到地面时播放材质声。单持及双持均停用逐发退壳和速装器的定时退壳录音，保留开轮、合轮、装入新弹与原有装填器操作声。旧资产留存，方便恢复。

- 本机 Workshop 3529260905 的 Basilisk 有 reload_1、reload_2 和 reload_5 的 bulletout 退弹片段。本批不播放这些片段。
- 实际落地声来自本机 2459720887 的 sound/viper/shared/casings。原包没有两枪各自的精确口径标签。轻组使用 9mm 录音，重组使用 .308 录音。每组涵盖水泥、金属、玻璃、实木、空心木、泥土、草地、地毯、湿泥、沙地和水面，每类四个变化。单声道 48 kHz / 24-bit WAV 独立保存，游戏使用空间衰减。
- 声音由 Chaos 阻挡碰撞产生的首次向上接触触发。接触后再读取物理材质、组件及 Actor 标签、建造单元、碰撞面材质与名称。未标识的地形回退泥土，未识别的硬面使用水泥。没有阻挡碰撞的纯视觉表面不触发。弹壳直接撞墙、二次滚动和完整子弹都不额外触发空壳声。密集接触有声音数量上限。

## 运动与视角

- 使用 /Game/Weapons/DualRevolverReload20261022 中已从对应型号和手别拆出的单孔 Case 与 Live 道具。715 为六孔，RSh-12 为五孔。仅生成当前弹巢内应退出的道具，逐发补装保留未使用的子弹。空仓按原有抽出动作末端交接，原有卡槽的库存事务时间保持不变。
- 单持从实际装填动作采样，双持分别使用各手的动作时钟。世界视角双持由原生稳定弹巢驱动，抑制重复第一人称事件。联网沿用武器实例、手别、事件序号和道具白名单。客户端独立模拟落地，无额外游戏弹药或伤害。
- 弹壳与弹匣一样采用独立的瞬时物理 Actor、按模型边界生成的碰撞体、连续碰撞检测、重力、弹性及摩擦。继承人物速度和各孔方向，加入轻微散布和翻滚。忽略玩家、武器、其他弹壳与拾取判定。每个持有者最多 48 个、每世界最多 192 个，6 秒后回收。

## 文件与恢复

脚本在 Tools/RevolverCaseDrop_20261219，过程文件在 Work/RevolverCaseDrop_20261219。正式声音位于 /Game/Weapons/DanWesson715/CaseImpactR4，工程 Content 对应 F:/FPSGAMEData/Content。恢复副本与作者源在 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RevolverCaseDrop_20261219，独立导入宿主、保存和构建记录在 F:/FPSGAMEData/ArtProduction/RevolverCaseDrop_20261219/GameR4。NAS 待备份。

使用本机授权的 FPS_GMOD_4000 原件，制作顺序为 audio.py、stage.ps1、publish.py、build.ps1、archive.py。恢复代码按 GameR4.patch 的实际修改合并，保留并行工作。未运行游戏、联机或听感验收。
