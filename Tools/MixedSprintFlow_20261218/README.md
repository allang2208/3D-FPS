# 主手手枪配副手装备 · 冲刺交接与左手举斧

[制作索引](../../Docs/Production/README.md) · [原有握姿与动作](../MixedPistol_20261218/README.md) · [主手斧动作源](../../SourceAssets/HatchetSprint20261103/README.md)

## 冲刺进出

[角色](../../Source/FPSGAME/FPSGAMECharacter.cpp)在相机更新前统一推进[混搭冲刺](../../Source/FPSGAME/Weapons/PistolTacticalSprint.cpp)。混搭的手臂交接用带速度的临界阻尼过渡。弯刀、匕首、单手斧和书臂按同一个进度释放和恢复支撑。持盾、持火把保留各自的姿势及独立动作，主手使用按秒采样的普通冲刺循环。单持、双枪及主副手反向组合沿用原有分支。

1911 与 Pit Viper 配刀、斧或书继续采样原有三段动作。短按在起步前段反向收回，稳定冲刺退出时继续推进原摆臂采样，衔接退出段。提前再起跑可反向经过交接区。退出尾部提前淡入实时待机和走动。保留开火、ADS、换弹和施法的优先权。沙鹰等没有三段素材的手枪继续用本枪循环，按相同副手权重过渡。[书本支撑](../../Source/FPSGAME/Weapons/Spellbook/SpellbookPistolSupport.cpp)沿用 V5 贴合与现有握点。

## 斧头

[镜像配方](mirror_axe.py)读取项目原有 [HatchetDualSprintReady](../../SourceAssets/HatchetSprint20261103/Clips/HatchetDualSprintReady.json)。由 Kukri20261020 与 DualKukriIdle20261025 的骨架数据重建主手斧的局部姿态，再在镜像空间取肩、肘和斧柄，保持刃口朝前。[曲线](../../Source/FPSGAME/Weapons/Kukri/PistolAxeRun.inl)保留 120 Hz 的 80 个不同采样点，循环约 0.67 秒。

[左臂层](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriComponent.cpp)先从腕下撤向左侧，再抬斧。由副手原装挂点反算腕位，肩、肘、腕按原生骨长解算，五指保留 PistolHatchetCarry 的本地旋转。退出沿相同路径反向收回。模型、骨架、蒙皮、劈砍时点和伤害规则未改动。

## 恢复

[构建入口](when_free.ps1) · [构建回执](../../Work/MixedSprintFlow_20261218/build_receipt.json) · [版本和恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/MixedSprintFlow_20261218/Files.json)

工作文件在 D:/FPS3D/FPSGAME/Work/MixedSprintFlow_20261218。按 Before 和 Release 的差异恢复对应文件，保留并行改动。新增的 PistolAxeRun.inl 与调用一起恢复。重建 FPSGAMEEditor 即可，无需重新导入网格或动作包。未启动游戏或进行实机验收。
