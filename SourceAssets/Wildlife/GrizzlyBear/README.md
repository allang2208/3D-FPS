# 灰熊 R1 · 四足移动资产

> [2026-12-30 终版与恢复入口](../../../Docs/Publication/GrizzlyMelee20261230/README.md)。下文按制作时状态记录，已退役的制品和改前副本见清退清单。

后续使用 [R2 肩背、足部和步态工作流](R2.md)。本页保留 R1 来源与回退信息，R1 旧锁脚计算会使步行后跗翻转。

本批制作带绑定的写实灰熊、待机、步行与奔跑循环。作为独立角色资产保留，未修改动物种群、地图、战斗、掉落或联机存档。已按要求渲染 Blender 动作 GIF，未做游戏验收。

## R1 动作 GIF

待机，2.0 秒（历史记录） · 步行，1.0 秒（历史记录） · 奔跑，0.6 秒（历史记录） · [渲染脚本](../../../Tools/Wildlife/GrizzlyBear/render_gaits.py)

用已保存的 R1 高精度母版原速渲染，统一侧前方正交机位、地面和灯光。源动作 60 fps，每两帧取一帧，按 30 fps 编码为 960 × 640 循环 GIF，另存同帧率 600 × 400 版，跳过末尾重复闭合键。移动动画原地播放，未叠加世界位移。仅生成 Blender 动作预览，未修改母版或做游戏验收。

## 制作源与恢复

- [R1 制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/) · [来源与 SHA-256](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/sources.json) · [制作清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/authoring.json)
- 4K Blender 动画母版（历史记录） · 游戏版带动作 GLB（历史记录） · UE 导入源 FBX（历史记录） · 4K 贴图（历史记录）
- [静态高模](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/grizzly-bear/grizzly-bear.blend) · [原版动画工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/grizzly-bear-rigged/grizzly-bear-rigged.blend) · [原版 GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/grizzly-bear-rigged/grizzly-bear-rigged.glb)
- 还原时保留 Original 下的目录层级。以 R1 根目录为参数，先用 Python 3.11、NumPy 和 SciPy 执行 [prepare_gaits.py](../../../Tools/Wildlife/GrizzlyBear/prepare_gaits.py)，再用 Blender 5.1 后台运行 [author_bear.py](../../../Tools/Wildlife/GrizzlyBear/author_bear.py)。在保存的母版上运行 [export_glb.py](../../../Tools/Wildlife/GrizzlyBear/export_glb.py) 输出完整角色。Blender 脚本的路径参数放在双连字符之后。任何重做均使用新的制作批次，保护 R1 原件与现场修改。
- [下载分段暂存归档](F:/FPSGAMEData/ArtProduction/trash/GrizzlyBear_R1_20261228/) 只含下载片段和动作二进制暂存。可恢复版本为 F 盘 R1，未另做 NAS 备份。

## 网格和动作

取同一只熊的 799,998 三角面静态版和 300,000 三角面绑定版。静态版带 4K PBR，绑定版带 2K PBR 与 41 骨。保留约 2.40 米全长，按静态版绑定形体匹配朝向与尺寸，并将权重投射到去重后的 799,996 三角面母版。增加地面根骨，将原躯干的起伏与地面移动分离。游戏版为单材质，三级网格分别为 72,000、31,500、11,000 三角面。4K 通道为底色、金属度与粗糙度、切线法线。为贴图表现的毛皮，无单独 Groom。

| 动作 | 源时长 | 60 fps 循环帧 | R1 时长 | 设计速度 |
|---|---:|---|---:|---:|
| Idle | 2.000 s | 0–119 | 2.0 s | 0 |
| Walk | 0.667 s | 0–59 | 1.0 s | 120 cm/s |
| Run | 0.375 s | 0–35 | 0.6 s | 643.33 cm/s |

每段末尾另有一帧闭合键。源跑动 10 个采样中首尾不同，保留全部姿势参与周期插值。脚掌低位蒙皮点与后撤轨迹用于估算支撑区间，按支撑期修正三段骨链并保留摆动。速度是本版步幅与周期的设计值，未做游戏实测。原版吼叫和趴下留在原件，未进入本轮动作集。没有使用视频反推动作。

## 来源与使用范围

[Grab3D 灰熊](https://grab3d.com/models/animals/grizzly-bear/) · [原件许可](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/grizzly-bear-rigged/LICENSE.txt) · [带骨骼版清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/Original/grizzly-bear-rigged/manifest.json) · [Meshy 动作库条款](https://help.meshy.ai/en/articles/900000394-animation-library-motion-and-ai-identifiers-what-your-license-covers)

Grab3D 将其拥有权利的模型和贴图标作 CC0 1.0，披露 Meshy 辅助生成和 Blender 加工。绑定与预设动作来自 Meshy Auto Rigging 和 Animation Library。项目内将其与这只熊共同使用，保留来源标记，不单独发布骨架或可复用动作包，不转用到非 Meshy 角色。发布时保留 AI 辅助来源说明。

## UE 资产

[导入脚本](../../../Tools/Wildlife/GrizzlyBear/import_bear.py) 仅面向独立目录 `/Game/Monsters/Wildlife/GrizzlyBear/R1`。由 V3.5 入口调用，使用环境变量 `FPS_BEAR_BATCH` 指定制作源根目录。脚本只建立新资产，不覆盖已有版本。

R1 已通过 V3.5 批次 `0639340649197579651-e21abfac005144b7be3e8002aaef0a90` 保存 11 份 UE 资产。[队列结果](../../../Saved/BuildEditor/QueueV2/Results/0639340649197579651-e21abfac005144b7be3e8002aaef0a90.json) · [逐项保存记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R1/ue_saved.json)。模板采用四足动画类，Manual Speed 可选 0、120、643.33 cm/s。未配置野外生成和 AI。
