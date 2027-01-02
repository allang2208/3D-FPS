# 餐勺与双手进食 · CK-EAT-R01

在 FPSGAME 工程根运行，每次使用全新的工作目录名。使用 Python 3.11、NumPy 2.4.6、SciPy 1.17.1、Pillow 12.3.0、Blender 5.1.2。运行前按 [输入指纹](inputs.json) 和 [共用供体与重定向关系](references.json) 恢复所需文件。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/EAT/rebuild.py'
python -B -I -X utf8 $script trial EatRecipe02
python -B -I -X utf8 $script official EatReadback02
~~~

- 两轮各自在 `Work/CookEat-01a2cd38/<批次>` 建立独立空目录。只传入肩、肘基准和实际骨架、手部皮肤外壳、已认可饮用供体的参考帧与原脚本。正式配置的两段进食动作、正式 `authored.json` 以及餐勺导出件只由生产结束后的比较器读取。工作副本禁止外部素材回退、联网和子进程。Python 路径跟踪包含尝试查找本地字节码的请求，未预置缓存。
- 第一人称由 [拟合脚本](../../../../CookingWorkbench/fit_bowl_spoon_hands.py) 从 `BarePalmV7/M4_original.json` 与 `barearms_skin_hull.json` 重算双手、五指与各阶段轨迹。新动作仅包含于私有工作目录，不能将该局部 JSON 覆盖正式的 `potion_use_motion.json`。当前 V7 碗、浅盘各 16 条左手键、19 条右手键，握物比例分别为 0.72 和 1。保留 `SourceAssets/ThirdPersonBowlSpoon20261209/bowl_spoon_1p_profile.json` 作为早期握持记录，不从它还原当前正式姿势。
- 第三人称用刚生成的 `fitted_hands_shared.json`、`ThirdPersonWizardDrink20261010` 的骨架和饮用供体启动 [原生动作制作](../../../../CookingWorkbench/author_bowl_spoon_eat_3p.py)。Jason 的 `Consume.EatBowlSpoon` 为 60 fps，232 帧、342 根骨骼、3.85 秒。左手挂碗盘，右手挂勺，挂点与左右手局部姿态均与定稿对比。Kaitlin 以 `RTG_Jason_Kaitlin` 及原安装回执确认重定向目标，按 Jason 包名指纹核对正式路径。两人均在保存包的标记属性中读取 SequenceLength、Contact 2.68 秒、Release 3.64 秒以及起始的 NativeConsumeArm、NativeTwoHandConsume。核对器仅适用于本工程 UE 5.8 的现存包布局。
- [可复建的餐勺](../../../../CookingWorkbench/author_eating_spoon.py) 从参数网格与 PBR 算法重新生成 6,848、2,070、744 三角面的三个 LOD 和三张贴图。定稿对照在 `F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish`。正式网格为 `/Game/Building/CookingWorkbench20261207/Props/SM_EatingSpoon`，勺口局部点为 (10.2, 0, 0.05) cm。FBX 对照排除导出路径、内部对象 ID 和文件时间，逐值比较所有数组、单位、连接、材质及握点。
- 四道现役菜中，西红柿炒鸡蛋、西红柿小炒肉、水晶粉饺使用浅盘，蔬菜肉汤与旧 `dish_hunter_pot_stew` 共用汤碗。当前第一人称两段动作仅左手 `digits` 不同，仍共享 2.62 秒的仰碗时间与吞咽音频分支。第三人称均取同一原生动作和碗沿对嘴权重。该现状已记录，未改动表现或玩法。
- `evidence.json` 保存视角、包路径、时序、数组和输出指纹。未启动 UE、重跑 Kaitlin 重定向、修改共享配置、渲染或实机验收。后续若要重新发布，请走项目 V4.2 队列与玩家配置合并流程，不直接执行历史写入脚本。
