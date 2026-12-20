# ASH-12 左臂与手腕 · Support R2

[项目索引](../../../Docs/Production/README.md) · [Game R1](../README.md) · [正式解算](../../../Source/FPSGAME/Weapons/ASH12SupportArm.cpp) · [接触表](../../../Source/FPSGAME/Weapons/ASH12SupportContacts.inl) · [检查摘要](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Support_R2/summary.json)

## 游戏接入

适用于第一人称原厂 OT、蚀日 EX、蔷薇线 RL。每款使用独立的无握把、斜握、垂直、战术垂直、侧倾和掌托数据。正式动画仍在 `/Game/Weapons/ASH12/Oden_R1`，本批只调整左臂在最终混合后的姿势，沿用原右手、枪身、镜头和弹匣时钟。

- R1 在局部骨骼之间插值，关键帧之间的左手会偏离护木，握把层再次修正后腕部角度变化更大。R2 在后置处理时按枪身坐标固定掌根与指骨，战术垂直有独立接触面。普通持枪与换弹保持左手支撑。
- 战术冲刺沿用 M4A1/HK416 的摆臂。离枪时手指先松开，再从配件外侧撤出，返回时逆向收指。检视保留抬手和离枪。近战六段动作按原时钟松指、避开挥击弧线并重新抓握。五指仅修改局部旋转，保留指节间距。
- 根据视角下边界从腕部反推肘和肩，保持骨段长度。锁骨、上臂与辅助骨共同移动，前臂辅助骨逐步分担旋转，链甲另留余量。无需裁掉肩膀或隐藏手臂。魔法、副手、用药和推门接管左手时让出姿势控制。
- [动画混合](../../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) 仅对 Oden 分支禁用旧的重复握把层。[最终姿势](../../../Source/FPSGAME/Skills/FPSCastingMeshComponent.cpp) 经 [肩部处理](../../../Source/FPSGAME/Weapons/FPSOutfitArmClearance.cpp) 写入武器主骨架，再供手套和衣袖跟随。运行时按骨架缓存索引，不加载制作数据或读取网格。

## 制作与检查

D 盘制作目录为本目录，中间文件在 `Work/ASH12_Oden_Game_20261218/SupportR2`。使用 R1 的骨架、后瞄基准、握点轨道和网格缓存。F 盘保存 [本版输入、分支源码及采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/Support_R2/) 与 [回执及恢复补丁](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Support_R2/)。

1. [提取网格](surfaces.py) 使用正式配件 FBX、两款传说的 Blender 源及安装后的避让形态。[读取手臂](read_skin.py) 在 UE 后台读取已保存的手臂、手套、常规衣袖和链甲蒙皮。距离使用厘米。
2. [拟合](fit.py)、[蒙皮修正](refine.py)、[斜握](wrap.py)、[手套余量](glove.py) 生成持枪姿势。[松指](peel.py) 与 [撤手方向](corridor.py) 用于离枪阶段。[输出接触表](write_contacts.py) 将各配置编为固定数据。恢复本次结果可直接使用归档的接触表，或取归档 Input 中的参数和 Game R1 的轨道重新生成。
3. 在开发模块构建后，[只读命令](offline.ps1) 的 sample 阶段调用 [UE 采样器](../../../Source/FPSGAME/Weapons/ASH12SupportStudy.cpp)，读取压缩动画和实际解算结果。每款取 49 段动作和 7 组 0.3 秒模拟混合，含部分备用动作。按 120 Hz 采样。主视角和加宽、前移、侧滚视角均计算肩口至视野下边界的有符号距离。该数值只反映指定姿态和镜头。
4. [肩口、腕部、骨长与握点](evaluate.py) 读取手臂和服装顶点，测量腕弯以及手腕相对末端前臂辅助骨的扭转。持续握持看 20 个骨点相对枪身的位置波动。独立检视与战术冲刺离枪段不计入持续握持。原版与新版肩口的计算角度分别使用 0.77、0.85 的垂直半视角正切，加宽为 1.08。
5. [持枪三角面](intersections.py) 对 [持握蒙皮](contact_mesh.py) 与护木和配件三角面做相交检测。[动作取样](dynamic.py) 与 [动态面检测](moving_bvh.py) 覆盖离枪、回握、部分模拟衔接及持续持枪的代表帧。另用 [松指曲线](unwrap_trace.py) 独立取样，每种配置按松手参数 0 至 16 厘米每隔 2 毫米取一点，分别检查裸手和手套。检查范围为后瞄前方 16 至 44 厘米的护木和配件接触区。无界面检查不覆盖所有帧间瞬态、全部服装、配件切换与实机镜头叠加，未运行 PIE 或联机。

## 2026-12-18 后台记录

[开发模块构建](../../../Saved/BuildEditor/build-20261218-225322.log) 完成，UE 采样命令完成。三个版本各 49 段与 7 组混合，每一配置 14,260 个时间点，每个视角合计 256,680 个姿态。标准与加宽视角下，所取肩口、衣袖及链甲点至画面下边界的最小外侧距离分别为 16.54 毫米和 20.12 毫米。持续握持的骨点在枪身空间最大漂移小于 0.001 毫米，仅反映跟随稳定性。常规待机、瞄准待机、射击、步行、慢跑、冲刺循环和普通及空仓换弹的最大腕弯为 20.89°。标准视角全样本最大为 24.71° 以内，加宽测试在蔷薇线斜握进入战术冲刺时达到 33.66°。

[逐配置结果](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Support_R2/) 分开保留 OT、EX、RL 指标与三角面记录。裸手和手套各检查 18 组持枪姿势、1,458 个独立松指样本、19,223 个动作与衔接样本，所查接触区均未检出相交。近战挥击的上臂变化仍然较快，尤其备用第二段挥空。这段的视觉连贯性仍需实机确认。本轮没有改变攻击和镜头的运动时钟。

## 恢复

回到 R1 时，依据归档的 integration.patch 逐处还原四个共享文件中的 R2 修改，保留并行修改。另行移出本版新增的 ASH12SupportArm.cpp、ASH12SupportArm.h、ASH12SupportContacts.inl 和 ASH12SupportStudy.cpp 并重新构建 FPSGAMEEditor。无需回退枪身或动画包。返回 R2 时使用归档 Source 和补丁恢复同一批次。NAS 待备份。
