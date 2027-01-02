# 六款篝火熟食的徒手进食

`CF-GRIP-R01` 覆盖烤鸡腿、烤羊肋排、烤香肠、大份烤羊排、烤小肉块和烤大肉排。按 [配方](../../../../../Content/ColdSteelData/campfire-recipes.json) 的 `motionProfile` 读取 [当前握持与动作](../../../../../Content/ColdSteelData/potion_use_motion.json)。本项不制作面包模型，不重做餐盘或汤勺。

## 复取

从 FPSGAME 根目录使用 Python 3.11、NumPy 和 SciPy。以两个未用过的名称分别生成，第二轮必须从正式清单开始。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/GRIP/rebuild.py'
python -I -B -X utf8 $tool trial FreshTrial
python -I -B -X utf8 $tool official FreshRead
~~~

[制作清单](inputs.json) 锁定运行输入、历史标定、骨架与原求解器。每轮在 `Work/RoastGrip-01a2cd38/<批次>` 内使用各自的私有副本。子进程限制文件取用，不接入 UE、历史恢复卷或旧工作目录。旧制作脚本仅在副本上运行，不触及共享配置。遇到新版输入先核定修订。静态 [依赖清单和角色转换关系](references.json) 区分实际生产输入与成品对照。此任务不包含重新执行 Kaitlin 重定向、导入、保存或视觉及网络测试。

## 第一人称与挂点

在 `Frames/index.json` 查分支、姿势类型、标记和挂点。每款 `Frames/<物品 ID>.npz` 有独立的可编辑时间轴和持物曲线。以 `numpy.load(..., allow_pickle=False)` 读取。每秒 60 次采样，额外保留原始关键帧及全部关键时刻，共 1,555 个采样点。厘米坐标和 xyzw 四元数记录目标变换。曲线是离线计算的握持目标，未叠加运行时镜头、姿态 IK 结果、速度加成或网络延迟。

- 按 FPotionUseMotion 求值原始 Hermite 轨迹，再按咬点重建单调曲线、接触后落手和手指闭合。五款单手食物按原算法抑制咬后前推。大羊排保留双视角修订的下落轨迹，双拇指局部旋转沿用 V8。支撑手从食物变换与右手挂点回算。比较器逐帧核对咬点和手掌接触点，不把代数闭合误差当作手部穿模实测。
- `*_spread_flex_deg` 为各手指三段的外展与弯曲角，`*_local_xyzw` 为按闭合度应用的拇指局部旋转差。单手分支的 `body_bite_offset_cm` 是相对接触时刻的第三人称目标位移。专用双手分支按原生标记混合，不叠加单手位移。

| 熟食 | 总时长 | 结算接触 | 咬食结束 | 道具离手 | 第三人称 |
|---|---:|---:|---:|---:|---|
| 烤鸡腿、烤羊肋排、烤大肉排 | 4.80 | 3.72 | 3.80 | 4.50 | EatBread |
| 烤香肠、烤小肉块 | 2.40 | 1.86 | 1.90 | 2.25 | EatBread |
| 大份烤羊排 | 6.00 | 4.65 | 4.75 | 5.625 | EatLargeLamb |

以上按正常速度换算，单位秒。原生单手片段长 2.4 秒，Contact 与 Release 在 1.86 和 1.90 秒。两条动作的 Release 都标记咬食结束，与第一人称配置中控制道具可见窗口的 release 含义不同。

## 第三人称

- `SourceAssets/ThirdPersonFoodNative20261010/authored.json` 由原生单臂求解器从饮用供体、骨架、原握持标定重新求解 EatBread，145 帧、342 根骨骼。只在本批私有脚本中选取单手供体，以 `FoodGrip20261003` 的 `runtime_family` 还原该片段制作时的握点。当前 V9 第一人称面包参数不能回填到旧 IK 求解阶段。保留上臂修复。未运行独立法棍分支。
- `SourceAssets/LambTwoView20261017/authored_body.json` 由原生双臂求解器从腕部标定、实际骨架和 6 秒轨迹重建 EatLargeLamb，361 帧、342 根骨骼。后续工具只比较当前定稿，不写入资产。
- 每轮对照 `evidence.json` 中的 506 帧 Jason 原生局部变换、原生握点及求解记录。读取 Jason 和 Kaitlin 的四个正式动画包，核对序列长度、NativeConsumeArm、NativeTwoHandConsume 的适用范围、接触及释放标记。运行时取用关系见 [角色配置](../../../../../Content/ColdSteelData/player_body.json) 与 [角色动作映射](../../../../../Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp)。
