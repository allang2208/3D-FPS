# M4A1、HK416、M16A2 人体工学握把检视交接

[制作索引](../../../../Docs/Production/README.md) · [运行时手臂处理](../../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl) · [装配基准](../../../../Source/FPSGAME/Weapons/ResonanceData.inl) · [采样入口](../../../../Source/FPSGAME/Weapons/MW19InspectGripAudit.inl) · [本机恢复目录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/M4FamilyInspect_20261229/)

## 范围

仅处理第一人称检视期间的 `angled_foregrip`（HRX-8M）。按实际挂载网格、武器和检视片段选路，使用每个枪身对应的握点。

| 武器 | 枪身，按采样顺序 | 片段 |
|---|---|---|
| M4A1 | 原厂、霜穹秘仪、能量加速 | `A_M4A1_MW19_inspect` |
| HK416 | 原厂、寂静猎手、液压重锤 | `A_HK416_MW19_inspect` |
| M16A2 | 原厂、晨曦裁决、星陨仪轨 | `A_M16_OT_angled_inspect`、`A_M16_DV_angled_inspect`、`A_M16_AO_angled_inspect` |

M4A1 和 HK416 的原片从护木起手，离已装握把的腕点约 10–11 厘米。原通用松手路线先横移，随后按距离切换到下撤中的原片手位，造成折返。M16A2 三条握把原片在第 12–16 帧还有一次较急的翻腕。旧路径在回握时也会切换。

## 处理

按原片时间乘 60 取帧号，独立于显示帧率。第 1–7.5 帧就地松指，第 3.75–20 帧在手臂组件空间沿连续曲线撤手，腕部转向原片下方的姿态。两端与当帧手位渐变，中段保留原片。M4A1、HK416 第 252–266 帧回握，M16A2 第 245.5–264 帧回握。第 262–271 帧合指。沿用双臂骨长和原有支撑求解，不缩放模型。QBZ-191 沿用原有帧窗、下撤和回握偏移。

没有改动枪械属性、握把安装参数、换弹、存档、联机协议、动画包和模型。新增采样分支仅由命令行参数启用。

## 复查方式

在需要复查时，从正式工程根使用 `Tools/Build/Invoke-UEHeavy.ps1` 走队列。命令行参数为 `-run=WeaponEquipCameraAudit -BoltSlapQA -InspectGrip -NoRender -SampleHz=120 -Out=<本次工作目录绝对路径> -NullRHI -unattended -nop4 -NoLiveCoding -nosound -nosplash -NoSteam -NoAutoSDK -NoAssetRegistryCacheWrite`。需要 9 条 `INSPECT_GRIP` 均为 `active=1`，逐项匹配枪身、可见握把、实际动作、武器状态和定义。使用 [measure.py](measure.py) 读取 `inspect.csv`，参数依次为当前采样目录和可选的同频率修复前目录，依赖 NumPy 和 SciPy。输出 `summary.json`。比较的是隔离世界中的角色实际姿态，不含画面、碰撞或联机验收。

## 复查数据

UE 角色按 120 Hz 采样，取相隔 1/60 秒的全部样本对，统计相对枪身的腕点位移峰值。每行取该枪三种枪身中最大值，单位为厘米。下撤取第 0–25 帧，回握取第 242–277 帧。

| 枪械 | 下撤修复前 | 下撤修复后 | 回握修复前 | 回握修复后 |
|---|---:|---:|---:|---:|
| M4A1 | 16.29 | 5.07 | 12.75 | 3.19 |
| HK416 | 17.68 | 5.08 | 12.57 | 3.19 |
| M16A2 | 12.49 | 5.23 | 5.64 | 3.43 |

九套枪身均命中指定装配与检视片段。主采样的枪身位置、方向、片段时钟和第 27–240 帧的手腕位置及方向与修改前一致。检视时长均为 5.1333 秒。另以 30 Hz 运行相同装配并单独统计，每步是 1/30 秒，不能直接对比上表。

## 恢复

正式源码在 D:/FPS3D/FPSGAME/Source/FPSGAME/Weapons。现有工程资产沿用 `/Game/Weapons` 下的动画和握把，Content 联接至 F:/FPSGAMEData/Content。原片参考在 F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Input。上方本机恢复目录按 Before 和 Final 留存变更前后实现，Traces 留存采样与摘要。恢复至本次修改前的 QBZ-191 版本时，按 rollback.patch 仅回退本次手臂处理差异，再走工程队列编译 FPSGAMEEditor。保留共享文件中其他功能的修改。
