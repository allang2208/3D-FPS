# 液压重锤 V10 制作方案

## 第一人称可动件

V9 的银杆和亮环共用位移，侧排还会受手部遮挡。V10 保留原侧排，给顶部窗口加两只带金色亮环的滑块，左右错相。导轨座和中央面板静止。顶部只使用现有活塞槽和图集，新增的滑块与固定座不占新材质槽。

| 液压稳压层数 | 腰射待机行程（厘米） | 基础往复频率（次/秒） | 普通触发峰值（厘米） |
|---|---:|---:|---:|
| 0 | 1.750 | 1.00 | 2.40 |
| 1 | 2.025 | 1.19 | 2.65 |
| 2 | 2.300 | 1.38 | 2.90 |
| 3 | 2.575 | 1.57 | 3.15 |
| 4 | 2.850 | 1.76 | 3.40 |
| 5 | 3.125 | 1.95 | 3.65 |
| 6 | 3.400 | 2.14 | 3.90 |

数值指游戏滑块动画。开镜保留 86% 的待机幅度，重穿模式额外增加 0.25 次/秒。单次触发覆盖待机权重，停止触发 约 0.16 至 0.20 秒后恢复待机，避免两个峰值相加。重穿峰值由 3.15 厘米随层数提高到 4.25 厘米。

活塞槽的顶点色 G 代表上下排，B 是亮环。A 的八分位编码依次为 0 滑块、1 银杆、2 滚花段、4 前环、6 固定座、8 黄铜套筒。位移倍率分别为 1、0.39、0.06、−0.075、0、0.40。前环反向小幅收放，银杆在壳内保留覆盖。

## 退出瞄准

- 在 [镜头](../../Source/FPSGAME/FPSGAMECharacterCamera.cpp)、[位姿](../../Source/FPSGAME/FPSGAMECharacterActionPose.cpp) 与 [动画代理](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) 中统一外观进度。仅 HK416 同时采样瞄准与腰射动作，沿用同一个动作时钟、握把和弹匣变体。切换时不重放开火动作，不改开镜耗时或输入规则。
- [退镜诊断](../../Source/FPSGAME/Weapons/HK416HydraulicMotionAudit.inl) 通过 `WeaponEquipCameraAudit -HydraulicMotion -ADSPathOnly` 运行，使用隔离角色和临时配置。记录镜头与视模的相对坐标，不替换玩家存档。普通退镜、开火后退镜、中途反向三组分别记录。
- 旧版中开火动作覆盖了退出瞄准后的基础姿势。退出开始后第 22 帧，正常退镜的视模根骨横坐标为 12.737 厘米，开火后退镜为 7.009 厘米。第 55 帧开火动作的权重仍为 1。这是模型相对镜头的位置差，不表示帧率测量。

### 定向诊断结果

[修正前](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/ADS/ADSBefore.csv) · [修正后](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/ADS/ADSAfter.csv) · [LPVO](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/ADS/ADSOptic.csv)

UE 离屏隔离角色按 120 Hz 更新。取退镜进度首次回零的第 22 帧，比较开火后松开和未开火松开时根骨相对镜头的横向位置差。默认配置从 5.728 cm 缩小到 0.050 cm，LPVO 修正后为 0.045 cm。两套配置的三种操作均能到达腰射终点。该数据不代表帧率、所有瞄具或联机测试。

## G 键重穿

- 白金内芯、金黄螺旋流和橙黄外旋流共用一个网格和一个材质。圆周 UV 控制两层缠绕，材质里的随机相位和年龄决定明暗、流速与散开。世界空间起点在触发时锁定，残留 2 秒，外扩与消散再用 0.42 秒。旧轨迹不参与后续伤害。
- 第一、第三人称沿用同一套表现资源和原有事件，收到较晚的事件沿用其实际年龄。16 个循环复用位置，装备时按帧预热。局部亮光只在起始阶段短闪，开镜降低眩光。
- 命中用项目现役近战命中确认音 `S_Player_MonsterHit`。服务端确认后本人听二维提示，其他玩家听命中位置的空间音。同一瞬间的多次命中合并提示，保留击杀和训练靶反馈。伤害、射速、持续时间、冷却和原有层数规则保持不变。

## 重建与回退

1. [Blender 制作脚本](../../Tools/HK416HeavyHydraulic_20261214/step12_v10_motion.py) 读取 V9 编辑源，向 [V10 制作批次](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/) 写入可编辑模型、三层特效网格与 FBX。
2. [无界面导入入口](../../Tools/HK416HeavyHydraulic_20261214/step13_v10_import.py) 调用同目录 step2 的合并函数。角色网格只更新活塞分区，保持 V9 的外壳、裸臂、既有图集和原骨架。使用 `FPSGAMEEditor Win64 Development` 构建。
3. 正式目录沿用 `/Game/Weapons/HK416/HeavyHydraulic_20261214/`，新增 `SM_HK416_HH_MoltenWake` 和 `Materials/M_HK416_HH_MoltenWake`。旧光束包保留。角色组件、快捷栏、技能说明与成对模型版本同步。
4. [BeforeV10](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/BeforeV10/) 保留旧模型、材质、配方及源码数据快照。回退时仅合并本功能相关片段，保护共享文件中的并行工作。NAS 版本待登记。


## 保存状态

共享编辑器目标已编译，正式图标已更新。导入进程在报告保存成功后，于 Python 插件退出时异常。独立 D3D12 进程重新载入 V10，确认模型版本、材质绑定和两套着色器统计可读。[重新加载回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/reload_after_shutdown.json) · [模型回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/ue_import_receipt.json) · [特效回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/wake_receipt.json) · [图标回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/ui_receipt.json)。后续已把临时 Python 对象的生命周期限制在导入函数中，未再次覆盖正式包验证退出过程。未另行实机验收熔岩观感、音效和多人同步。
