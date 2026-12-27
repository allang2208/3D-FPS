# 赤角飞蛾 · R6 战斗动作与攻击特效

[审片与临时文件归档](combat-release-20261227.md) · [保存与构建记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/r6.json) · [动作检查](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/Preview/measure.json)

五招按 60 Hz 制作，沿用 [R5](crimson-antler-moth-contact-r5-20261227.md) 的骨架、蒙皮与收尾动作。正式包为 `/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_*` 下的五条攻击动作。其余八个动画包与本轮备份散列一致。已核实 `Config/DefaultGame.ini` 的常驻烘焙目录包含该怪物。

| 动作 | 时间与接触点 | 变化 |
|---|---|---|
| 赤角重撞 | 0.45–0.54 秒，角尖第 28 帧最远 | 压身、短促顶撞、抬头回摆。普通目标的基础中心判距 170 cm |
| 翼爪横扫 | 0.38、0.78 秒，翼缘第 23、48 帧最远 | 左右翼交替发力，中间重新瞄准，判距 239、252 cm |
| 折翼俯冲 | 0.58–0.71 秒，前爪第 39 帧最远 | 拔高后下降约 92 cm，突进曲线空旷时 235.2 cm，判距 232 cm |
| 绯尘翼风 | 0.55、0.96 秒发出，每波推进 0.30 秒 | 半径 260 cm 眠雾在第一波抵达时生效，保留 2.8 秒 |
| 琥珀催眠礼赞 | 0.267–1.433 秒暴露弱点，声波用 0.50 秒推进 15.2 m | 蓄力中累计 120 点有效弱点伤害可击落。命中后仅受害玩家出现画面边缘反馈 |

[领主与精英战斗参数](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.h) · [服务端判定](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) · [特效绘制](../../Source/FPSGAME/Monsters/MothFilament.cpp) · [客户端组件](../../Source/FPSGAME/Monsters/MothFilament.h)

- 起手距离、伤害倍率、冷却、控制时长不变。近战按时间积分并受实体碰撞约束，判距保留大体积目标的包络修正。翼风和催眠改为服务器逐段扫过目标，每波每目标只命中一次。玩家在波抵达前离开可以避开。眠雾的伤害和减益都检查遮挡。
- 服务器复制动作序号、暂停年龄、波与雾的原点、方向、起时、范围和寿命。客户端按服务器时间重建，实际命中由服务端判断。独立的视野反馈只对本地受害玩家生效。客户端用发射时采样的遮挡距离裁切曲面，动态开关的掩体可能有短暂视觉差异。
- 服务端无视觉组件。客户端使用 `/Game/Monsters/CrimsonAntlerMoth/VFX/M_Moth_Filament_R6` 和按视角生成的几何代替旧两套定速 Niagara。已解除旧动画特效轨道，原 Niagara 包保留用于回退。场内不新增可碰撞投射物。

## 审片与检查

[隔离 UE 检查日志](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/audit.py-20261227-143324.log) 的 59 项断言全部通过。检查使用与正式模块同一批编译目标文件的独立链接副本，脚本报告成功后，隔离宿主卡在引擎退出阶段，已定向结束该进程。正式 Editor 模块后由共享构建成功链接。延迟与暂停使用单世界模拟接收状态，未做双机网络、实际玩家镜头、打包或性能验收。

预览由正式 UE 压缩动画、同一蒙皮网格和游戏绘制代码导出的几何生成。独立灯光与着色，采用无遮挡直线位移、固定目标和静音轨道。每种近战配半速副机位，两个技能配远景。每个视频前留 16 帧悬停。合辑解码为 1,679 帧、60 fps。

## 重建与回退

- [工具](../../Tools/Monsters/CrimsonAntlerMoth/CombatR6/) 以 `FPSGAME_MOTH_FLIGHT_BATCH=F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227` 为本轮目录。用 Blender 5.1 后台运行 `author.py`，只从 `Before/Master/Moth_RiggedAnim.blend` 取样。终版[可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Master/Moth_RiggedAnim.blend) 和五个同名 FBX 已放入原有源目录。用 `run.ps1` 导入，`run.ps1 -Audit` 独立检查。复用渲染器的 [motion.py](../../Tools/Monsters/CrimsonAntlerMoth/FlightReview/motion.py) 与 [stage.py](../../Tools/Monsters/CrimsonAntlerMoth/FlightReview/stage.py) 保留旧版默认行为。
- 复现预览时，设 `MOTH_REVIEW_WORK` 为工程 `Work/MothCombatR6`，`MOTH_REVIEW_OUT` 为上述审片目录。恢复批次 `Preview` 中的网格和 UE 姿势至工作目录，再执行后台检查导出顶点。使用 Python 3.11、ModernGL、SciPy、NumPy、OpenCV、Pillow 和 imageio-ffmpeg 运行 `check.py`、`render.py all`、`verify.py`，将 `review.html` 与输出放在一起。
- [修改前清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/Before/manifest.json) · [安装清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/installed.json) · [临时文件记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227/retired.json)。回退只恢复上述五个攻击包、对应 FBX 与母版。对照 Before 与 Installed 合并还原飞蛾源码和两个预览脚本，撤下本版专用材质与 MothFilament 组件，重编 FPSGAMEEditor。避免覆盖并行修改。
