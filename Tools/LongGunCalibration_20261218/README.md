# Gunplay 长枪动态标定　2026-12-18

[制作索引](../../Docs/Production/README.md) · [手枪适配层](../GunplayCalibration_20261218/README.md) · [标定数据](../../Work/LongGunCalibration_20261218/calibration.json) · [源资产清单](../../Work/LongGunCalibration_20261218/inputs.json)

## 分枪型标定

使用无界面 UE 制作宿主，按每把枪实际使用的网格重定向并读取压缩后的 WPN_root，采样率约 120 Hz。下表为原生开火片段在标定窗口内沿组件 Y 轴相对首帧的最大后移，单位为厘米。零值表示该片段只驱动机构或手臂，枪根冲击由程序补足。表中的值不包含程序补偿、相机弹簧或配件，不代表弹道上跳角度。

| 枪型 | 腰射 | ADS | 处理方式 |
| --- | ---: | ---: | --- |
| M4A1 | 1.273 | 1.320 | MW19 腰射、瞄准、末发分别采样 |
| HK416 | 1.273 | 1.320 | 本枪网格和三套 MW19 轨迹，保留液压组件 |
| QBZ191 | 1.275 | 1.320 | 使用当前 MW19 路径，停用旧 QBZ 补偿脉冲 |
| AKM | 0 | 0 | 复用轴向参考与腰射转角，瞄准只后移 |
| A762 | 0 | 0 | 本枪独立参数，沿用参考脉冲 |
| M16A2 | 1.934 | 2.323 | 原生双轨，按实测曲线补差 |
| ASH-12 | 1.934 | 2.323 | 独立重型武器增益，沿用原片动作 |
| PKM | 0.519 | 0.259 | 按腰射和瞄准分别扣除供弹片段已有的冲击 |
| M249 | 0.597 | 0.597 | 共用开火片段，扣除本枪实测位移，保留弹链和侧匣时钟 |
| LMG201 | 0 | 0 | 独立于短供弹片段的参考曲线，兼容布袋与弹匣 |
| Super90 | 5.280 | 5.280 | 普通与末发分开，向原动作交接截止 350 ms，早于末发检视 |
| M870 | 0.921 | 0.921 | 只取开头 150 ms，泵动行程保留 |
| Saiga-12K | 0 | 0 | 与 AKM 共用素材，按 Saiga 的身份和装备参数处理 |
| SVD | 0 | 0 | 复用 SVD 原有 300 ms 回程，ADS 轴向保留原有比例 |
| SVCh | 0 | 0 | SVD 共用片段在 SVCh 枪身独立采样，保留本枪瞄具 |
| M24 | 5.051 | 5.051 | 开头 300 ms 保留原生轴向，只补缺少的转角，拉栓和脚架层单独处理 |

M24、Super90、M870、M249 共用各自的腰射与瞄准开火片段，表中两列原片位移相同。32 组按宿主读取的开火轨迹在有效窗口内保留 1,786 个采样，含三把 MW19 步枪和 Super90 的独立末发。其他握把及弹鼓沿用逻辑动作的标定，装配后的握点由原有姿势层处理。

## 运行机制

- [开火入口](../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)沿用装备后的 FWeaponHandling、架设、握把、负载和已有连射倍率。只在枪型与当前逻辑开火包匹配时接管枪模冲击。该次旧 ClipWave 通道及重复的枪身弹簧冲击关闭，未注册动作回到原路径。控制后坐、镜头、子弹、伤害、射速和原厂参数没有改动。
- [共享动作层](../../Source/FPSGAME/Weapons/GunplayRecoilMotion.cpp)复用手枪的冲击增益和回程映射。共用动作按来源武器建立参考，实际增益取自当前开火枪。MW19 参考 M4A1，M16A2 和 ASH-12 参考 M16A2，静态 AK 系参考 AKM，机枪参考 PKM，SVD 和 SVCh 参考 SVD，M870、Super90 和 M24 各用本枪基准。每把枪的位移和角度仍取本枪采样。
- [动作选择](../../Source/FPSGAME/FPSGAMECharacterActionPose.cpp)按同一发的时间采样两条动作，切换 ADS 时只改变权重，不重启供弹、抛壳或枪机。原片时钟与视觉回正分开。下一发只接前一发尚未结束的返回运动，在冲击峰前淡出。
- [动画图](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp)以枪根为旋转中心，对持握组实施刚体修正。枪身差值放在脚架稳定层之前，上一发回摆与短片段的独立回正放在动作混合之后。混合瞄准姿势时复用握点约束和前臂扭转分配。
- [高倍镜处理](../../Source/FPSGAME/Weapons/FPSVisualRecoil.h)抽出原目距限幅和回稳滤波，校准路径和旧路径每帧只让一处消费滤波状态。保留原镜头稳定系数和阻尼。

## 制作与恢复

[准备依赖](dependencies.py) → [独立宿主](stage.ps1)调用[动画采样](capture.py) → [生成标定表](calibrate.py) → [正式构建](when_free.ps1) → [归档](archive.py)。

正式动画资产只读，工程内使用 [LongGunCalibration.inl](../../Source/FPSGAME/Weapons/LongGunCalibration.inl)。工作目录为 [Work/LongGunCalibration_20261218](../../Work/LongGunCalibration_20261218/)，独立宿主在 F:/FPSGAMEData/ArtProduction/LongGunCalibration_20261218/Stage。 [正式构建回执](../../Work/LongGunCalibration_20261218/build_receipt.json) · [恢复版本](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LongGunCalibration_20261218/Files.json)。

恢复时按 Before 与 Release 的对应差异还原本批源码，并同步处理新生成的标定表，保留并行工作。重建 FPSGAMEEditor 即可，无需重新导入枪身、骨架或动画。未启动游戏或进行实机、联机验收。
