# 赤角飞蛾 · R4 飞行、击倒与死亡

延续 [首版发布记录](../Publication/CrimsonAntlerMothCloseout_20261226/README.md) 的 36 骨架、3 级 LOD、物理资产和战斗规则。此批只重写 13 条既有动画和播放逻辑。无需重新导入骨骼网格、骨架、物理资产、材质和 Niagara。

## 先前动作的问题

- 从原 Blender 母版取样可见，击倒和死亡的根骨末帧均为约 **–17.5、–5、–42.2 cm**，体态几乎相同。两段胸部侧向跨度分别约 8 cm 和 11 cm。受击后立即停止角色移动，再叠加向下的根骨曲线，很难从运动中看出哪一侧先失去升力。
- 悬停、前飞都包含四次翼拍，原导出各少一个循环闭合帧。独立计时会让抬翼和压翼互相抵消。原先倒地死亡也从悬停死亡的第一帧开始。

## 动作与控制

| 情形 | R4 处理 |
|---|---|
| 击倒 1.20 秒 | 受击后向侧后方偏转，一侧抢拍，另一侧拖曳。第 29 帧胸部触地，躯干有一次明显短弹及很小的余振，翼尖和腹部依次卸力。 |
| 倒地循环 1.60 秒 | 胸部保持承重，双翼、腿和触角分两次不等幅挣扎。与击倒尾帧和复飞起点共用承重姿势。默认倒地控制仍为 1.80 秒，延长控制沿用原规则。 |
| 复飞 1.40 秒 | 先收腿、以两侧翼根不同时发力，再抬胸离地。越过悬停高度后回落。 |
| 死亡 2.00 秒 | 单侧失速，侧倾并划弧，根骨横向跨度约 35.6 cm。第 36 帧身体触地，沿惯性滑停，翼膜依次落地，腿与触角余动衰减。倒地或复飞早期死亡从已着地的收尾进入，半空击杀按动作阶段选取接入点。 |
| 悬停、前飞、受击、眩晕和五种攻击 | 四节翼骨依次滞后。腹部、足端和触角有独立跟随。悬停与前飞共用翼拍相位，分别为 1.60 秒和 1.20 秒。攻击仍按原帧数与命中窗口运行。 |

[角色状态](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) 同步死亡入口时刻。击倒、复飞与死亡不额外降帧。死亡结束时即使离屏也先把骨架落到最终姿势，再冻结尸体。[原生动画节点](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAnimInstance.cpp) 从角色状态读取动作时间。首次进入接地区间在游戏线程采样地表，绕接触面调整斜坡姿态。死亡的短时速度延续只用于表现，最终偏移归零，不挪动碰撞胶囊。伤害、技能冷却、战利品与尸体保留时间不变。

## 制作与恢复

- [36 骨重制和动画导出脚本](../../Tools/Monsters/CrimsonAntlerMoth/step6_author_flight_response_blender.py) 在 Blender 5.1 操作保留的 V3 母版。机体下落按弧线重定时，逐帧用蒙皮权重求身体和两翼最低点，再按各翼接触高度调整翼根。保持骨长，在局部四元数空间平滑，按厘米导出。只改动动画 FBX。
- 正式制作源沿用 [母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Master/Moth_RiggedAnim.blend) 与 [FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/FBX_UE5_CM/)。重做时将批次 Author 下的母版与 13 个动作 FBX 同步到上述位置，再用 [后台导入入口](../../Tools/Monsters/CrimsonAntlerMoth/step7_import_flight_response.ps1) 保存到 `/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_*`。工程 Content 联接 F:/FPSGAMEData/Content。现有动作包名及引用不变。
- [制作批次](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/) · [源文件记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/sources.json) · [正式导入回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/installed.json) · [R4 前备份](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/Before/manifest.json)。恢复时对照清单，将 Before 中的母版、FBX、动画包配套恢复。共享源码与工具只回退本批差异。NAS 待备份。旧版审计和渲染不能作为本轮实机效果的依据。
- [合并编译记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/compiled.json) · [正式链接回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/linked.json)。2026-12-27，手脑 R10 与飞蛾 R4 的 8 个编译单元共同进入 FPSGAMEEditor Win64 Development 正式模块。最初链接被在用的 DLL 阻挡，文件解锁后已完成正式链接，未启动游戏或联机实测。
- [制作临时文件归档](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/retired.jsonl) 与 [隔离链接副本归档](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/retired-link.jsonl) 记录 94 个文件，按所属磁盘保存于 D 盘工程与 F:/FPSGAMEData 各自的 trash 目录。无永久删除，释放空间为零。

## R4 动态预览与逐帧观察

[审片与临时文件归档](combat-release-20261227.md)。

- [预览工具](../../Tools/Monsters/CrimsonAntlerMoth/FlightReview/) 以只读 commandlet 读取 UE 正式动画压缩姿势和参考姿势，用原始蒙皮网格与贴图在本地 OpenGL 场景着色。R4 复现平地静止起手、默认 1.8 秒倒地与状态过渡，V3 采用备份母版。主镜头和胶囊位置固定，每格 50 cm。没有附加击飞速度或镜头运动。未模拟战斗 AI、斜坡与网络同步。此轮没有修改游戏动画包或 C++。
- [骨骼、贴地与接缝数据](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/Preview/motion.json) 按 60 Hz 采样。击倒与死亡的胸部侧向跨度约 28.4 和 34.0 cm。击倒末帧到倒地循环首帧最大顶点位置差约 0.29 mm。倒地循环内胸部竖向起伏约 0.7 cm，翼尖关节相对起始位置最多偏移约 4 至 5 cm。远景下挣扎偏弱。死亡约第 33 至 36 帧位移偏直，左右翼仍存在明显不同的接地节奏。接地后胸部水平位置从第 36 帧到末帧变化约 7.5 cm。
- [成片签收](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/Preview/encoded.json) 含视频时基、帧数及文件散列。[临时帧回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/Preview/retired.jsonl) 对应 D 盘工程 `trash/CrimsonAntlerMothPreviewR4-20261227`，1,483 个制作帧与缓存文件已同盘归档。保留工程 `Work/CrimsonAntlerMothPreviewR4` 的离线姿势、几何数据和独立绘制依赖。
