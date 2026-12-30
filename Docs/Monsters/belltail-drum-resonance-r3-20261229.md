# 钟尾棘蟒 · 十拍尾锤与巨钟反制 R3

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29 · DrumResonanceR3_20261229 · 树篱迷宫 T4 棘钟石碑广场

## 玩法

棘蟒只攻击战斗目标。取消主动寻钟、对位、蓄力、甩尾击钟、钟击群体减速及对应冷却。保留巨钟的场地生成、封门、钟摆、玩家敲击和团队反制。游动和攻击衔接已更新为 V5 与 V5.1，原击钟段退役。

进入树篱迷宫后，单机或主机输入 `fps.HedgeMaze.TeleportRoom T4`。房间尚未通关时，进入有效区域后由场景巨钟生成棘蟒。独立 F6 怪物仍可连续砸地，但不会产生没有对应钟体的提示。

- 铜色预告环在整段尾锤攻击中标出可用的场地钟。每次落锤前 0.25 秒到落锤后 0.25 秒之间为金色可反制窗口，右端不含。亮起时直击钟身或钟舌，击打石架无效。
- 成功后，钟体和环纹转青绿，点亮对应的连续命中标记。每拍全队只计一次，抵消当拍冲击波。漏拍后连续计数归零。连续成功三拍会打断连击并暴露喉部 6 秒。第三次提前敲击仍在落锤时进入破势，避免凭空取消已抬起的尾锤。
- 保留 [逐拍范围与判定](belltail-drum-stun-20261230.md)。10 拍、首拍 0.6 秒、拍距 1.5 秒、总时长 15 秒、最大半径 24 米。伤害、跳跃、遮挡、冷却、敲钟窗口与房间限制不变。只有服务器确认放出的波峰造成伤害，余辉、飞溅和印记不额外伤人。

## 表现与恢复

- [角色状态和预载](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) / [动作枚举和复制数据](../../Source/FPSGAME/Monsters/BelltailSerpentLord.h) 保留其他动作编号，预载跳过已撤下的四个编号。原 IdleToResonanceCharge、ResonanceCharge、ResonanceChargeToIdle、BellStrike_Whip 和 [对应音频](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) Gather、Resonate、Release、Whip 不再参与运行时选取和加载。原制作源及旧包留档，未物理删除。
- [巨钟绑定](../../Source/FPSGAME/Monsters/BelltailBell.cpp) / [场地逻辑](../../Source/FPSGAME/Dungeons/HedgeThornBellEncounter.cpp) / [尾锤时钟](../../Source/FPSGAME/Monsters/BelltailDrum.h) / [反制](../../Source/FPSGAME/Monsters/BelltailDrum.cpp) / [表现](../../Source/FPSGAME/Monsters/BelltailDrumFX.cpp)。尾锤高点蓄势、下落和余振在每拍接地前后分别作短时重定时，落点帧不变。反制记录同步带符号的早晚毫秒差，钟指针解析前使用复制中心作为定位后备。主客机需使用同一版程序。
- 特效组件在怪物资源就绪时创建，十拍循环复用。两盏无阴影局部灯分别跟随巨钟和锤头坐标，远处淡出。立式环、钟口环、铜质覆盖层、地面印记和波峰分开更新。中断、死亡和销毁时隐藏并解除本次覆盖层。场景钟原材质和碰撞不变，专服跳过特效。
- 还原时保留 [V4 生成脚本](../../Tools/Monsters/BelltailSerpent/V4/install_drum_r3.py)、同目录 install_shriek.py、[钟面](../../Tools/Monsters/BelltailSerpent/V4/drum_dial_r3.hlsl)、[铜钟](../../Tools/Monsters/BelltailSerpent/V4/drum_bronze_r3.hlsl)、[印记](../../Tools/Monsters/BelltailSerpent/V4/drum_seal_r3.hlsl)、[冲击波](../../Tools/Monsters/BelltailSerpent/V4/drum_wave_r3.hlsl) 与 [飞溅顶点位移](../../Tools/Monsters/BelltailSerpent/V4/drum_spray_r3.hlsl)。通过项目 UE Python 队列恢复空目标。原 V4 圆环网格和 R2 材质保留，新增包仅放在 [TailDrum](../../Content/Monsters/BelltailSerpent/TailDrum/) 内。

## 发布记录

[四个正式材质保存回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/DrumResonanceR3_20261229/materials.json) 对应 `/Game/Monsters/BelltailSerpent/TailDrum/M_Belltail_{BellDial,Bronze,Seal,Wave}R3`。[编辑器构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/DrumResonanceR3_20261229/build_final.json) 记录 V4.2 最后批次 `0639341308439750561-6f6f780d5ba14e909c43ab4f023dbc9a` 已发布到 blue。前一轮 `0639341304635444740-f3dcb573e0d14d1db656f4731f56becf` 编译了棘蟒与场景钟源码，链接后因工程输入变化未独立发布。共享批次 `0639341304693998853-ad07cecc6a48432d9aa2bdabfc246220` 重链并发布。最终批次仅写入目标元数据，未重复链接。未执行画面渲染、实机试玩或联机验收，本轮按用户要求只在本机隔离。
