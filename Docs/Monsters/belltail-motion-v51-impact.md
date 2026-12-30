# 钟尾棘蟒 · V5.1 出手与声波材质

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

制作版本 `Motion_V51_Impact_20261230`。初版姿态与轨迹见 [V5 一期](belltail-motion-v5-phase1.md)、[二期](belltail-motion-v5-phase2.md)、[三期](belltail-motion-v5-phase3.md)。V5.1 继续用原 V5 的警戒、移动、转向和停止，六条攻击使用 `A_BT51_` 前缀。原动作包留作恢复。

## 出手改动

从 V3、V4 D 和 V5 原始采样的上牙中点计算局部空间每帧位移。原普通咬击的峰值约 72 cm，V5 的峰值约 43 cm。重砸后第一口从约 27 cm 降到约 17 cm。前伸过早，合牙前速度不足。新曲线保留 V5 头尾衔接，用旧版更深的折颈、末段快速伸展和短促的横向撕扯重做发力。下表为 60 Hz 源帧，以 0 起算。

| 动作 | 起手缩短 | 新时点 |
|---|---:|---|
| 普通撕咬 | 6 帧 | F17 锁向，F24–28 扫掠，F26 合牙，F30 起加速收势 |
| 扑咬 | 7 帧 | F14 锁向，F35 结束推进，F36–42 扫掠，F39 合牙，F51–53 后锤触地 |
| 甩尾横扫 | 3 帧 | F23 锁向，F35–47 横扫，F40 过中线，F60–62 落锤，仍为 1.22 倍速 |
| 重砸双咬 | 10 帧 | F54 锁向，F70–72 落锤，F89、129 追咬锁向，F96–103 与 F136–143 命中，F99、139 合牙 |
| 连续砸地 | 无 | 抬锤末段延后释放，最后几帧加速。F36 起每隔 90 帧触地，十拍反制时窗不变 |
| 声波咆哮 | 无 | 吸气时后收，转入前送更快，仍按 0.8 倍速在 F34、44、57、67 发射 |

[战斗判定](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp)、[接触轨迹](../../Source/FPSGAME/Monsters/BelltailV51Strikes.h)、[锤头与口部轨迹](../../Source/FPSGAME/Monsters/BelltailV51Resonance.h) 同步更新。保持原单次伤害和判定半径。缩短的前摇会减少玩家反应时间，完整攻击周期也相应缩短。[音效](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 沿用已选 R2 和 R1 母带，按删掉的起手时间定位，不改变音高。普通撕咬也使用随动作序号复制的服务器命中记录，客户端按动作经过时间播放和去重。主客机应使用相同的资源和代码版本。

## 吼叫材质

玩家运行时日志在 2026-12-30 04:13:14 UTC 记录 `PCD3D_SM6 / FLumenCardPS` 编译失败并回退默认材质。[波峰 Custom HLSL](../../Tools/Monsters/BelltailSerpent/V5/crest.hlsl) 原变量 `line` 与 HLSL 保留字冲突。改用 `coilRidge`，以视距计算细线宽度，降低白色高光，给卷流加上细丝明暗。沿用原网格、近口和受击材质。历史 V5 三期脚本再次制作时也会读修复后的 HLSL。

## 制作与恢复

- [D 盘编排](../../Tools/Monsters/BelltailSerpent/V5/attack_snap.py) 和 [Blender 导出](../../Tools/Monsters/BelltailSerpent/V5/impact.py)。Python 3.11 使用 `impact.py bake`，Blender 5.1 后台使用 `impact.py -- export`。F 盘保留[母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V51_Impact_20261230/Rig/Belltail_Impact_V51.blend)、[原始采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V51_Impact_20261230/Samples/)、[六条动画及帧表](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V51_Impact_20261230/FBX/Animations/) 与[导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V51_Impact_20261230/exports.json)。
- [动画导入](../../Tools/Monsters/BelltailSerpent/V5/import_impact.py) 只写空缺的六个新包。材质恢复（历史） 是独立的一次性原位修复，先保留旧包。两项均从项目 `Invoke-UEPython.ps1` 入口排队。UE 根 `/Game/Monsters/BelltailSerpent/`，对应 [D 盘逻辑入口](../../Content/Monsters/BelltailSerpent/) 和 [F 盘正式资产](F:/FPSGAMEData/Content/Monsters/BelltailSerpent/)。动画位置 `Animations/V5/`，波峰材质位置 `Shriek/V5/M_BT5_RoarCrest`。

## 交付记录

- [正式共享构建](../../Saved/BuildEditor/QueueV2/Results/0639342022392940039-bdde6500df9a4ea189055e3d482b1aae.json) 经 V4.2 实际链接并发布至 blue，18 步。早先的合批曾因工程输入变化未发布，另一次受 Rootseer 声明缺失影响。两次正式资产作业的 RuntimeBatch 均指向此 blue 版本。
- [材质修复批次](../../Saved/BuildEditor/QueueV2/Results/0639342012416903899-22fa169e15554ac09470733761bfaff4.json) · 旧材质与网格备份（历史） · [保存与槽位回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V51_Impact_20261230/crest.json)。槽 0 沿用 M_BT5_RoarCrest。节点重建时曾产生未连接输入警告。[保存后整组编译](../../Tools/Monsters/BelltailSerpent/V5/compile_roar.py) 从正式包构建波峰、近口气流、命中反馈三个材质的 SM6 着色器。编译日志（历史） 记录 0 个错误，10 条引擎控制台或 Python 接口重名警告，无材质回退警告。
- [动画导入批次](../../Saved/BuildEditor/QueueV2/Results/0639342013623799445-d104fb7960bb4fc8b679314dcf44c292.json) · [六条新动画保存回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V51_Impact_20261230/import.json)。未另行打开交互式编辑器、启动游戏、截图渲染或联机验收。本轮按用户要求只在本机隔离。
