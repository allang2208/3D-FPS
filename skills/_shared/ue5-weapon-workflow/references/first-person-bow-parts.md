# 第一人称弓：部件表与相机空间组件

## 观峰变倍镜的镜口与清晰度

3–6 倍观峰镜以持弓者的镜片投影确定镜口，拉满和放箭沿用同一镜口。镜内倍率与第一人称镜体占屏尺寸分别控制；周边沿用玩家视野。该镜型使用单独镜片材质在运动模糊之后合成，按视口设置捕获分辨率，关闭捕获的时域历史、景深和运动模糊。退出 ADS 时恢复相机和部件原有可见性。旁观端用世界玻璃和同步倍率环，画面渲染目标由持弓玩家本地持有。

## 弓系详细浮窗标准（用户确定，2026-10-28）

- 所有弓的武器详细浮窗删除“完美节拍”说明，不在其它详情段落补回；节拍判定、下一箭加速、技能与改造效果继续按实际玩法执行。 原因：说明文案的删除不代表玩法机制停用，不能借整理详情改变实际节拍和加速行为。
- 弓的「特殊性质」按[装备浮窗标准第 12 节](../../../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)展示本弓已标蓝的独有特质。各弓分别读目录，不硬编码固定条数、射程或暴击数值。无声射击可保留在独立悬停亮点，不强制加入固定详情。
- 删除通用“腰射扩散 · ADS 精准”与独立的一箭击杀警报说明，不将它们挪到背景介绍或其它浮窗段落。
- 此规则约束武器浮窗展示，不删除实际无声／击杀警报机制，不隐藏配件自己的独立特殊效果，不调整任何战斗数值。
- 实施入口：`Source/FPSGAME/UI/ColdSteelItemTooltipData.cpp` 的弓分支，以及 `Content/ColdSteelData/bow-gunsmith.json` 的武器 `traits`。新增弓遵循同样结构，专属被动按该武器真实配置填写。

## 高地长弓与传说弓弦的复用约定（2026-10-28）

- 新弓沿用五槽 ID 和实例存档，通用效果通过 `part_overrides` 绑定本弓几何，不能直接把猎弓的弓体、握把或箭台装到新弓。无瞄具的原装选项与拆除选项去重，旧 ID 经 Normalize 迁移。 原因：旧数据仍由现有消费者读取，稳定身份和迁移顺序用于保留已有进度。
- 伤害倍率区分基础公式、完整箭矢伤害和纯物理伤害；暴击伤害写“+N%”，内部额外暴击系数仍加法结算。拉弓速度统一参与普通箭与穿心箭时钟；持续拉弓耗体取实际每秒消耗，不恢复已经退出的“满弓稳定时长”。
- 传说弓弦临时层数由所属 Pawn 的复制组件提供，绑定武器实例与装备 Epoch；到期使用服务器时钟，换装、死亡、换 Pawn 清理。库存只保存配件 ID，不保存战斗层数。训练靶独立于怪物组件判定；山鸣普通满弓箭每箭最多一层，弦影箭不递归攒层。
- 客机拉弓/释放用 GUID 配对权威确认；服务器固定本次满弓时长，射击回执显式纠正预测结果。拒绝射击不能凭空消费此前真正获得的节拍奖励；过期回执不能影响下一次动作。弦影使用原箭物理和暴击收据，碰撞位置/法线复制须覆盖近距离命中；专服不创建粒子或 HUD。 原因：客户端表现与服务器结算可能重复经过入口，权威路径必须保持一次有效事务。
- 阿尔卑斯轮廓使用已选的细节纹理与材质按比例点亮，不退回粗线段拼接。导入后需实际保存材质；NullRHI 不能证明 D3D12/SM6 自定义节点编译成功。历史材质修复案例与真实联机验收分开记录。
- 当前疾律数值为被动节拍窗口 +100%、每层拉弓速度 +20%、最多 5 层、持续 6 秒；满层物理伤害 +20%、腰射扩散 −50%，成功射出手动箭即可触发节拍并刷新。此为本款配置示例，新增弓弦仍从真实目录和组件读取。

制作链、源码增量、当前数值和未完成的真实双端验收范围见工程 `Docs/Publication/HighlandBow20261028/README.md`。发布时保留有效旧版本供体；版本号旧不等于废案。

> 2026-09-27 更新：下文 ContactV9 是历史起点。当前已接入 ElasticV15 绑骨弓臂、WoodBracketV19 木圆环瞄具、GripContactV22 缠带、LocomotionV23 移动动作、五槽改造、专用音效和箭回收。`arrow` 表示弦上箭，`arrow_rest` 表示实体箭台；弹种可覆盖箭网格。当前箭种/数值合同见 [弓箭种、数值与回收](bow-arrow-ammunition.md)。最新箭种与浮窗源码尚待原生构建，不能把历史构建记录当作这一版验收。


当前暗纹猎弓为 ContactV9 视模和八段动作，表现版本 14；ArmsV4 提供共享骨架／装备，运行弓体为独立候选 `WoodLongbow20260925/SM_DarkBow_WoodLongbow`（Sadra 木质长弓，已拆烘焙弦，源 4K PBR）。`RiserForm20260925`、`RiserDetail20260925` 与 ArmsV2 原拆分弓体留作回退。弦口已按新外形重测。库存迁移会覆盖官方旧弓体，不会覆盖玩家自制换件。已保存，仍待用户游戏确认。
绑定、握把掌向、指腹接触和掌面修补读 [弓手型与弦接触](../../ue5-fps-arms-animation/references/bow-hand-string-contact.md)。本案例全过程、失败原因及恢复范围见工程 `Docs/Weapons/dark-bow-publication-v9-20260925.md`；历史版本号不作为当前选择依据。

## 什么时候用这条路线

- 武器**不是枪**（没有弹匣／装弹／机瞄状态机），又要吃库存实例、改造件与镜头叠加：弓、采集工具、盾、法杖同一族。
- 判断依据：需要 AnimBP／蒙太奇的枪械动画合同（`pistols.md` / `melee.md`）用不上，而手上表现又必须由物品 Data 驱动。
  这时用**相机空间组件 + 手动动画采样**，全部工作可在后台完成（不需要开编辑器建蓝图）。 原因：接触目标必须处于实际骨链与镜头约束内，无法到达的目标不能靠显示偏移补成自然姿态。

## 部件表结构（改造系统的接入口）

一个可替换部件 = `UBowPartComponent`：**一个挂点（它自己就是 `USceneComponent`）+ 一个网格来源 + N 条程序化细杆**。
实体网格与细杆都是它的子件，所以「弓的局部坐标」＝ `riser` 部件的坐标空间，换网格、换缩放都不会让锚点跑偏。

| 槽名 | 内容 | 细杆 | 归它管的键 |
| --- | --- | --- | --- |
| `riser` | 弓体实体网格 | 0 | `bow_location_cm` `bow_rotation_deg` `bow_grip_trim_cm` `bow_part_riser_scale`、`nock_upper_cm` `nock_lower_cm`（弓梢＝弦的端点，几何属于弓体） |
| `string` | 上／下弓梢→弦结点两段 | 2 | `brace_nock_cm` `draw_anchor_cm`、`bow_part_string_radius_cm` |
| `arrow_rest` | 弦结点到箭尖一段 | 1 | `arrow_rest_cm` `arrow_length_cm`、`bow_part_arrow_rest_radius_cm` |

**一个槽只允许一个网格来源**：`_rods == 0` 时网格挂在实体子件上；`_rods > 0` 时同一网格就是细杆素材；
为空才回落引擎圆柱占位。这条约束是拆分的全部意义——否则「烘焙进网格的弦」与「程序化的弦」会有两套真相，
拉开后必然双线。

- 弦上箭与飞行中的箭共用 `arrow_rest` 的网格：换箭台件时手上与空中的箭一起变，不需要第二处登记。
- 材质覆盖用**组件级** `SetMaterial(Index, Material)`，空槽名表示本部件的材质 0，覆盖同时应用到细杆。
  只有烘焙弦独占材质槽时才可隐藏整槽。本例旧弦与握把、端件共用材质，已在独立弓体副本中分离 124 个弦三角，保留原资产。
- 数据表新增槽时组件**就地补建**（挂在 `riser` 下），不必重建武器组件——加瞄具／稳定器只加键。

## 数据键与刷新合同

```
bow_part_slots = "riser,string,arrow_rest"          # 逗号分隔，为空用默认三件
bow_part_<槽名>_{mesh, material, hide_slot, rods, radius_cm, scale}
```

- 部件键优先，旧平铺键（`bow_mesh` / `arrow_mesh` / `string_radius_cm` / `bow_string_hidden_material`）只作**回落**，
  便于别的武器沿用旧写法；同一张表里不要把两套都填成不同值。
- 换件的三步：`PartSlots()` / `FindPart(槽)` / `PartMeshPath(槽)` 查询 → 改这件物品 Data 的 `bow_part_<槽>_mesh` →
  `RefreshEquipment(Profile)`。三个查询都是 `BlueprintPure`，UI 直接可用。**不提供 `ReplacePart` 这类 C++ 变更 API**，
  避免第二处事实源。
- 刷新走**表现签名**：`PresentationSignature()` 包含各槽 mesh/material/hide_slot、视模、动画前缀、箭镞、音效、箭种及旧平铺键。
  签名没变＝纯数值/参数改动，只重算数值与部件，**不重载资产、手上不闪帧**；变了才异步重载并重装。
- 仅用户明确要求检查时运行 `python Tools/Bow/check_bow_consistency.py`。它校验键集合、`"x,y,z"` 可解析、
  `/Game` 路径在 `Content/` 真的落盘、槽清单齐三件且每槽键完整、纯程序化槽不能既无 `_rods` 又无 `_mesh`、
  动画前缀对应的八段资产、箭种是否登记在 `ammo_types.json`。空 `hide_slot` 是合法的本槽材质覆盖，不应报错。 原因：制作授权不包含额外运行或验收，交付应保留未测试的实际状态。

## 程序化几何与占位

- 占位用引擎 `/Engine/BasicShapes/Cylinder`（轴向 +Z、长 100、半径 50）：拉伸时**粗细由 `_radius_cm` 决定、长度由端点决定**，
  两个自由度分开，别把半径也按长度缩放。
- 给了正式网格时按其 `GetBounds()` 自取轴（`BoxExtent.X > BoxExtent.Z` → 轴 +X）与作者长度，**不再拉伸粗细**。
- 只补偿长度轴上的中心；不对横向包围盒中心做平移，否则不对称尾羽会使箭杆脱离弦结点。
- 投射物 Actor 原点在箭尖，网格沿后方展开；弦上箭与飞行箭保持同一根长轴。
- 视模子件统一口径：`NoCollision` / 不影响导航 / 不投影 / `SetOnlyOwnerSee(true)` / 默认隐藏。 原因：视角和投影决定可见结构，方向未对齐的图无法作为同一对象的直接比较依据。
- 挂点组件必须**先注册父挂点再建子件**，否则子件注册时拿不到有效父变换。

## 参考动作与原生 Bow 骨架

片段长度只能提供节奏信息，不能代替参考动作制作。本例已提取 Sparrow 的手／肘轨迹：

- `reference_*_clip_seconds` 记录原始片段时长，`draw_seconds` 是作者选择的游戏时长。拉弓的手部间距归一为 17 点 `draw_curve`；骨长与接触由 V7 裸臂的两段 IK 约束，不拉伸手臂迁就第三人称姿态。
- 本例新建 `SK_Bow_BareArmsV7_Skeleton` 和八段 Idle／Ready／Equip／Nock／Draw／Hold／Release／Run；Sparrow 不作为运行时骨架。保留 V7 表面、权重分布与皮肤，衣袖／手套按 Bow 原生参考姿态派生。
- 弓体挂 `bow_grip`，弦触点挂 `bow_nock`，不能以手腕原点代替指端接触点。 原因：弓体与弦的接触点位于不同部件，手腕原点不能代表实际拉弦指端。
- 播放合同：只 `PlayAnimation` 一次 → `SetPlayRate(0)` → 每帧 `SetPosition(秒)`（循环段 `Fmod`，单向段 `Clamp`）→
  `TickAnimation(0, false)` → `RefreshBoneTransforms()`。**每帧重新起播会让手臂停在片段开头**（与采集工具同一口径）。
- 阶段映射：按阶段时间比例乘实际片段全长。Draw 动画内部已有参考拉距曲线，不能再次用 `DrawFraction` 重映射，否则曲线重复应用。
- 先手动采样、刷新手臂，再查询标记更新弓弦；Release 与 Recover 连续采样同一段，不在 Recover 重播开头。阶段过渡在局部骨段空间混合，保持骨长。 原因：手部接触、骨段长度和关节弯曲共同决定姿态，单独满足一个数值仍可能破坏人体轮廓。
- 放箭后弦独立回弹至弓档，右手继续随动；未搭箭 Idle、已搭箭 Ready、满拉 Hold 分开。
- 动画资源加载完成前不可进入射击。异步回调核对实例及表现签名，避免旧弓回调覆盖新装备。
- 制作完成不等于运行／视觉验收；当前 ContactV9 资产已保存，未运行游戏，由用户测试。

## UE 5.8 实测与导入要点

- **不要相信文件名里的尺寸**。FBX 常按作者单位导入（本案原始包 414 cm 高，不是标称的 148 cm）；
  先量包络再按最长轴归一，并把 `import_scale`、归一后 `size_cm`、`origin_cm`、材质槽写进 `ue_import_readback.json`。
- 米制 Blender 网格（约 1.4 m）用 FbxFactory 会塌成约 1k 三角的残片。导出前把顶点写成厘米再进 5.8；不要 embed 贴图。正式入口是 `WoodLongbow20260925/Export/SM_DarkBow_WoodLongbow_cm.fbx`。
- 换官方弓体时必须把上一版官方路径写进 `IsShippedDarkBowPartMesh`，并升高 `bow_presentation_revision`。迁移默认保留非空 `bow_part_*_mesh`，只放行原 `SK_DarkBow` 时，`RiserForm` 会被当成自制换件，目录已换、存档画面不变。
- 静态网格的**长度轴不一定是 X**：本例长轴 Z，实际烘焙弦 X≈-21.46、Y≈-0.935，箭朝局部 +X，静态回落 yaw 0。保留作者握把原点；不要仅凭包络极值推断弦侧。 原因：作者局部轴和握把原点决定弓弦位置，仅凭外包范围无法确定真实弦侧。
- 分件诊断用 `combine_meshes=False` 逐个 section 导出再量，能区分「网格真的没弦」还是「弦烘在网格里」；
  必要时用 Fab 商店缩略图判读（`read_image`），比猜材质槽名快。
- 烘焙弦可通过 GeometryScript 的网格连通性、顶点坐标和材质 ID 在后台分离；无须为此启动交互编辑器。已有编辑器时用批次互斥保存本任务资产。

### 5.8 headless Python 字段位置

- `import_uniform_scale` / `auto_generate_collision` / `build_nanite` 在 `FbxStaticMeshImportData` 上，**不在 `FbxImportUI`**。
- `AssetImportTask` 没有 `errors` 属性；导入结果靠导入后 `LoadObject` + 量包围盒自证。
- `USkeleton` 不再向 Python 暴露骨骼名查询；C++ 侧也拿不到 `GetRefSkeleton`，改用 `USkeletalMeshComponent::DoesSocketExist("hand_r")`。
- 每个探针段落单独 try/except 并把结果写盘：崩溃发生在测量与 `task.save=True` 之后时，资产仍是有效的，别因此重导。
- 后台跑法：`UnrealEditor-Cmd <uproject> -run=pythonscript -script=<绝对路径> -unattended -nop4 -nosplash -abslog=...`，
  外面套 `Tools/AssetPipeline/mcp_call_codex.ps1` 的批次互斥（本案封装成 `SourceAssets/<task>/Scripts/run_headless.ps1`，
  有 FPSGAME 的 UE 进程活着时它直接拒跑）。

### 5.8 C++ 编译陷阱（本轮全部踩过）

| 症状 | 真实原因 | 做法 |
| --- | --- | --- |
| `FString::CreateParseDelimiter` 未定义 | 5.8 已移除 | `Text.ParseIntoArray(Parts, TEXT(","), false)` |
| `FParse::ParseVector` 未定义、`LexFromString(FVector)` C2665 | 5.8 `String/LexFromString.h` 只管标量 | 自己写 `"x,y,z"` 解析函数 |
| `TAutoConsoleVariable<FVector>` 编译失败 | 只支持标量／字符串 | cvar 用 `FString`（`"0,0,0"`），运行时自己解析 |
| `USkeleton::GetRefSkeleton` 不可访问 | 不再公开 | `USkeletalMeshComponent::DoesSocketExist` |
| `GetSkeletalMesh()` 未定义 | 改名 | `GetSkeletalMeshAsset()` |
| `FRotator::ClampAxis()` 未定义 | 改名 | `Clamp()` |
| `FHitResult::GetBoneName()` 未定义 | 改成字段 | `Hit.BoneName` |
| C4458 遮蔽类成员 | 参数名撞上 `USceneComponent::bVisible` 等继承字段 | 参数用 `bInVisible` 前缀 |
| C2665 三元两侧类型不一致 | `TObjectPtr` 与裸指针混用 | 两侧都 `.Get()` |
| `TObjectPtr::Reset()` / `FName::Reset()` 未定义 | 无此方法 | 赋 `nullptr` / `NAME_None` |

## 交付边界

- Fab／第三方包：商用授权 ≠ 可再分发。原始 `.fbx` 与导入出的 `.uasset` 由 `.gitignore`（`/Content/*`、`*.fbx`、`*.log`）挡在仓库外，
  提交作者脚本、配置、文档和归档散列元数据。含网格／骨骼／密集姿态的 JSON 及导入回执仍留在本机，不能仅因扩展名是文本就公开。 原因：可复用制作方法与可分发原始素材是不同权利范围，公开代码不能代替素材授权。
- 开发期自动发放一把弓与 24 支箭使用同一库存事务；只有首次新建弓才发箭，不能每次箭袋空了自动补充。该钩子不是正式获取途径。
- 搭箭只预留表现，成功发射才扣箭；打断不能吞箭。旧实例仅迁移表现字段，保留强化／战斗数值与自定义部件，清除继承的枪械弹匣数值。 原因：旧实例已经保存了位置与身份，更新目录尺寸不能替代现有布局的迁移。
- 发射伤害、强化预览与 Tooltip 共用 DamageParts；箭种倍率／穿透在发射快照进入战斗系统。弓术攻速缩放拉满耗时，动画仍采样全段。
- 弓不进 `FPSGAMECharacterProfile.cpp` 的枪械 definition 白名单，枪械视模因此保持隐藏、弓自己出画。
- 弹道投射物沿用既有口径：分步推进（单步 ≤ 60 cm）+ 球形扫掠 `ECC_Visibility`，命中走 `ColdSteelSkills::ApplyHit` 唯一入口，
  再 `NotifyConfirmedWeaponHit` 出反馈；插地 8 s 并按 `Hit.BoneName` 挂到被击组件。
- 现有弹药 HUD 显示拉距、箭袋与搭箭状态；PickupPrompt 只留短时失败反馈。不要复制一套常驻调试状态行。 原因：弓的准备、持续和释放阶段有不同费用与动作身份，合并阶段会改变取消和消耗行为。
- 该系列尚无弓臂形变、专用音效／图标、箭拾回、独立改造 UI／第三人称动作；部件接口已存在不代表这些内容已完成。

### 弓配件兼容与开放式光学瞄具（2026-09-27）

- 共享改造类型不等于跨弓共享完整模型。传统弓弦复用倍率／纤维材质，但弦梢、结点、长度与三指接触跟随宿主；箭台按安装面、箭轴和尾羽扫掠适配。当前四款猎手弓体共用中心接口，复合弓与弩不自动兼容。`arrow_rest` 替换托架，`arrow` 仍由箭种解析。
- `nock_mult` 仅缩放独立搭箭；QuickNock/ChainNock 的 DrawEntrySeconds 独立，不把搭箭 −80% 宣传成所有连射间隔 −80%。满 ADS 已无随机扩散，稳定收益与腰射散布分开描述；速度显示统一“子弹速度”，数据键仍为 `speed_mult`。
- 当前两款单片玻璃 2×/4× 沿枪械二倍镜方式保留实体弓与周围视野，主相机按 `2*atan(tan(FOV_1x/2)/M)` 放大。倍率不决定全屏镜头模式，也不是仅镜片内放大的画中画。拆镜及普通瞄具复位为 1×；装备时缓存倍率，绘制时不解析 JSON 或加载资源。
- 透明镜片上用 UV 距离场、`fwidth` 与暗边保证细线可读性，中心点亮度单独控制。拖影修订使用覆盖区域的深度／速度输出和局部 Temporal Responsiveness；透明玻璃低于写入阈值，避免整片覆盖背景速度。保留 After DOF 与深度测试，不把全局 Responsive AA 当作 TSR 局部响应的替代。
- 当前作者源为 `SourceAssets/BowSingleLensOptics20260927/ReticleReadability/{Reticle.hlsl,materials.py}`，重新导入也调用同一配方；旧全屏绘制、卡通亮绿及过渡版本已退役。参数是本次制作值，材质保存不等于拖影效果已验收；本轮未游戏测试。

## 持弓时出现宽大块状阴影（2026-11-17）

高地长弓骨骼弓弦成功 `PoseString` 后会隐藏两根备用 Cylinder，并跳过细杆缩放。世界弓具不能仅按槽位开启 `CastShadow` / `bCastHiddenShadow`，否则默认 100 cm 高、50 cm 半径的隐藏圆柱仍投影。每个槽只管理直接渲染子件，阴影还需该网格 `IsVisible()`；`OwnerNoSee` 用于隐藏本人世界弓，不代表网格被槽位停用。保留正常人物、实体弓与弦的投影，不能通过禁用整把弓的阴影掩盖备用几何问题。用户当前 PIE 的只读状态已确认两根隐藏圆柱投影开启，修复和构建状态见工程 `Docs/Weapons/highland-bow-hidden-placeholder-shadow-20261117.md`；本轮未主动运行测试或渲染。

## 观峰镜、箭矢有效射程与光束弓弦

- 观峰调倍率时，视场采样、镜口投影与玻璃刻线分开计算。最低倍率用于捕获完整镜内画面，用最低倍率除以当前显示倍率缩放场景 UV。刻线始终使用镜面 UV。滚轮在持弓瞄准时交给弓组件，持续拉弓也能调倍率。灵敏度按可见镜面权重过渡，仅在本机应用一次光学倍率。
- 远端装备复制原材质与倍率环姿态。镜片使用模型原始玻璃，禁止把持有者的本地渲染目标写入装备描述。光束弦走有效的骨骼网格，换回原厂弦时从实际程序化绳段读取材质。切换弦时保留改造 ID 与武器实例的关联。
- 把有效射程作为直线飞行和满伤段的终点。服务器以真实命中距离调用枪械伤害衰减，在跨越射程的子步里只给剩余时间施加重力。弦影箭继承母箭的射速、重力、射程，按自己的命中距离衰减一次。客户端从复制的箭矢状态绘制箭尾荧光，命中收起；独立服务器跳过视觉组件的材质初始化。
- 山鸣的三层累计由服务器维护，光束弦保留原有选项 ID、三处弦锚与 V23 山脉 HUD。还原材料时同时核对 HUD 纹理、材质和参数 `ResonanceState`，以及骨架、光束材质槽和程序化原厂绳段。

同批可移植源码、资产哈希与历史联机覆盖见工程内 `Docs/Publication/BowSwordConversation20261122/Bow/README.md`。

## 通用弓弦、持续拉弓与极光表现

普通持续拉弓与箭雨蓄力从同一把已装备弓读取每秒耗体。握把、稳定杆和弓体的改造由同一个属性计算入口合成，技能侧调用该结果。通用弓弦沿用原存档 ID；改名和开放其他弓时，同时更新正式改造目录和能重建条目的作者配方。

积累条材质由本地持弓玩家在需要显示时异步取得。其他玩家仍需要飞行和命中特效；专用服务器只负责结算。极光光束与余迹复用实例池，单个组件一次提交连续的材质参数，数量下降时在同一批次清零上帧多出的实例。评估时分别记录游戏线程更新耗时和指定场景的整帧 GPU 耗时。

## 复合弓搭箭后进入 ADS 的光弦方向

边境复合弓装光柱弓弦和倍率镜时，弦结的厘米坐标随可见弓体挂点变换。导入的 `bow_grip` 标记可能含 100 倍缩放；使用标记估算拉距时只取平移与旋转。把已是厘米的坐标再次乘该缩放，会把搭箭后的弦结移到相机后方。

需要复查时，以相机空间检查弦结是否在眼前、投影是否介于上下弓梢之间。第一人称的两段发光弦止于金属端套与中心缠线，端点应与各自接头比较。旁观者走 `FPSPlayerBodyBow.cpp` 的骨骼弦表现，可按正在显示的材质段和蒙皮顶点判断，单看备用圆柱的可见性会误报丢弦。
