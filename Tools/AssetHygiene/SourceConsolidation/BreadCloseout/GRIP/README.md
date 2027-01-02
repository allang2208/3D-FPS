# BRD-GRIP-R01　普通面包与法棍的第一人称握姿

正式取用 [输入清单](sources.json) 和 [复建脚本](rebuild.py)。从 FPSGAME 根目录用 Python 3.11、NumPy、SciPy、Pillow 与 Blender 5.1 执行，每轮使用新批次名。只写本次工作副本。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/BreadCloseout/GRIP/rebuild.py'
python -I -B -X utf8 $entry trial ExampleTrial
python -I -B -X utf8 $entry official ExampleReadback
~~~

## 取用顺序

1. [原握姿入口](../../../../../SourceAssets/FoodGrip20261003/author_grips.py)只生成普通面包 V7 中间候选。直接在 Blender 后台运行时，结果位于 `Work/FoodGripCandidates/Bread-*/bread.json`。旧的全量写入已移除。其结果尚未经过 V9 手掌修正，不要直接写回共享表。
2. 法棍使用 [完整手掌拟合](../../../../../SourceAssets/Consume20261006/fit_baguette.py) 与 UE 保存的法棍几何。复建程序仅在副本重定向求解器的工程根。保留 [优化初值](solver-seed.json) 中的手掌起点及指节角度，原始依据为 `baguette-previous.json`。旧手型不用于最终发布。新拟合在 2,515 个手部蒙皮点和独立指腹样本上求解。
3. 使用 `runtime_family` 将两款食物的接触点转到物件中心。再由 [V9 求解器](../../../../CampfireUpgrade/fit_eating_grips.py) 对照实际蒙皮与保存的食物表面修正普通面包。法棍已符合其保持条件。缺失的 V9 临时安装包无需恢复。[离线步骤](v9.py)利用 V8 快照和 V9 定稿几何、权重配方重制所需顶点编号、位置及稀疏权重，工作副本不会发布到武器或人物资产。
4. `Work/BreadGrip-01a2cd38/<批次>/profiles.json` 是 V9 之前的作者参数，`trajectories.json` 是最终两项的取用数据。逐项比较 [运行表](../../../../../Content/ColdSteelData/potion_use_motion.json) 和 [物品时长](../../../../../Content/ColdSteelData/items.json)。普通面包 2.40 秒，在 1.86 秒接触。法棍 2.70 秒，在 2.12 秒接触。两款各 14 个关键帧。原有 `publish_food_motion.py`、`configure_food.py` 和 `publish_consume20261006.py` 涉及共享表或第三人称资料，勿单独执行或将历史中间数据覆盖当前表。修改动作时需先按修订范围核定，再定向更新对应定义。

## 复取边界

每轮 `evidence.json` 保存两项输入与工具指纹、旧入口运行前后同一共享副本的散列和修改时间、全部接触与事件参数、采样摘要。每秒采样 60 次并补入关键帧与事件，普通面包 152 个时刻，法棍 174 个时刻。各自的 NPZ 含厘米位置、xyzw 四元数、握点、咬点、掌心及闭合权重。

离线 V9 贴合算法测得普通面包穿入深度从 1.559 cm 降到 0.29 cm，仍有 7 个点超过 0.15 cm。法棍测得 0 cm。这里保留现役数据，不用这组离线结果替代游戏内 IK 或画面验收。未启动 UE，未写入共用 JSON、角色、装备或正式游戏包。另见 [篝火共同握姿入口](../../CampfireFoodCloseout/GRIP/README.md)。
