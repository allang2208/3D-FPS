# Gunplay 动态标定和双手独立装填

[制作索引](../../Docs/Production/README.md) · [手枪参数与反向混搭](../ReversePistol_20261218/README.md) · [双枪换弹下沉](../DualReloadLower_20261218/README.md)

## 本批使用范围

首批启用 1911、Pit Viper 和沙漠之鹰。每把枪的单持、双枪两侧、主手手枪配其他装备、副手手枪配其他武器均通过本手的动画实例取值。手枪之间同型、混搭和主副手互换共用这一逻辑。保留 6/8、9/11 的实例选择、原武器参数表、射击间隔、控制上跳、镜头弹簧、瞄准方式和弹药逻辑。

| 武器 | 主手源 | 主手空置时的左手 | 左右独立手 | 合计 |
| --- | --- | --- | --- | ---: |
| 1911 | R5 腰射和 ADS，各分普通及末发 | R3 左主握普通及末发 | R3 各两条 | 10 |
| Pit Viper | R3 腰射和 ADS，各分普通及末发 | R3 左主握普通及末发 | R3 各两条 | 10 |
| 沙漠之鹰 | R12 普通及末发，ADS 共用原片和瞄具标定 | 复用独立左手 | R3 各两条 | 6 |

[标定脚本](calibrate.py)按正式动作来源将局部轨道重建为枪根的组件空间位移与旋转，扣除相应待机或瞄准基准，转为 UE 厘米及弧度。以发射后前 100 毫秒内的综合位移和旋转确定冲击峰，保留共 26 条动作、571 个采样。[原始曲线统计](../../Work/GunplayCalibration_20261218/calibration.json)为作者数据，不表示实机上跳角度。[生成表](../../Source/FPSGAME/Weapons/PistolRecoilCalibration.inl)与代码一起构建，不要求重导入动画资产。

## 仅替换差值

- [开火入口](../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)从实际开火武器读取装备后的处理参数和动作速率。沿用 [FWeaponHandling](../../Source/FPSGAME/Weapons/WeaponHandling.cpp) 计算后坐及回稳。命中标定时，枪模不再叠加原有程序推力、翻转与抖动。镜头冲击与控制方向仍按原公式计算。
- [动作适配层](../../Source/FPSGAME/Weapons/GunplayRecoilMotion.cpp)以动作来源建立视觉基准。1911 和 Viper 使用同一套夜鹰动作的 1911 参考值，各自保留本枪骨架轨道。沙鹰以自己的原厂动作标定。视觉幅度取有效后坐与来源后坐之比的平方根，原厂 Viper 约为 0.859，1911 和沙鹰为 1。此比例不写回物品或弹道数值。
- 峰值前保持原片节奏。峰值后以当前与来源回稳时间之比重映射回程，首尾锁定原片时点。末段交回原姿势，空仓挂机、弹壳、击锤与套筒无需重新计时。
- [动画图](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp)在当前枪根上应用目标减去原片的位移和相对旋转，整组手臂和枪械保持局部接触。各手单独缓存前一发的回程。新一发在前一发结束前触发时，按射击时间继续采样原来的回摆，并在下一冲击峰前淡出。前一发的机械动作不再冻结叠到下一发。
- 其他武器维持原有路径。新增标定时应根据动画实际来源扩展注册表及开火入口，保留枪型独立的握点与射击模式。

## 双枪同时换弹

[独立装填](../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp)取消 75% 和 80% 的跨手等待。按下换弹，两手各自满足换弹条件时同帧启动，不要求另一手先装好。空仓、普通、弹种切换与自动补装均不再相互等待。每只手仍需完成自己的占手动作，按原装填速度独立回位。弹匣式保留画面下方交接，转轮手枪保留本身的装填方式。备弹共用时以实际插入时可用量扣除，既有客户端和服务器的实例请求、打断及回执机制保留。

## 版本

[构建入口](when_free.ps1) · [工作文件](../../Work/GunplayCalibration_20261218/) · [版本与恢复文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/GunplayCalibration_20261218/Files.json)

恢复时按 Before 和 Release 对应位置的差异处理，并保留其他批次的并行修改。新增的 GunplayRecoilMotion.h、GunplayRecoilMotion.cpp 和 PistolRecoilCalibration.inl 及其调用需同步恢复。输入目录保留本批动作和骨架数据，reference.json 保留原厂标定基准。无需修改枪匠配置或重新导入枪械。未进行实机和联机验收。
