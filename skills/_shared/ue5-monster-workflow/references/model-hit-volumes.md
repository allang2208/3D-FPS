# 按模型校准命中体积

用于“打中模型却无伤害”、站立头部难命中、受击后模型与碰撞错位，以及共用骨架换模型。遵守本次授权；下面的采样和检查只在用户要求排查/测试时运行。 原因：采样和运行排查只服务明确故障范围，参考文档本身不授权自动执行。

## 先分清三条路径

- 按实际 F6/生产目录逐个列出角色类、有效 Mesh、组件 PhysicsAsset override、骨架、缩放、伤害入口和特殊器官。借用同一骨架不代表体型相同；原型必须单列，不能算入正常战斗通过数。
- 分开追踪可见表面 → 查询返回的 Actor/Component/Bone/Point → 身体或器官的生命结算。射线命中、播放血效、总血量下降是不同证据；器官免疫、折叠组织和死亡过滤保留各自合同。
- 活动角色与退役展示部件分开。FPSGAME 的 PalmFist 已退出实际招式选择，不能因其 NoCollision 就重新开放伤害。 原因：退役展示件不再参与实际招式，关闭碰撞并非需要恢复伤害的缺陷。

## 作者与恢复

- 按每只模型的蒙皮表面和实际姿态制作查询体；保留原模拟形体、约束、质量和布料碰撞来源。查询补充凸包使用独立命名、QueryOnly、零质量贡献，重复制作只替换自己命名的形体。 原因：伤害查询体与物理模拟体有不同用途，独立形体可补命中而不改变质量和布料输入。
- 头骨名不等于整个附着区域都是要害。真正头部用独立元数据/形体识别；巫婆头罩、盲祷者感知附肢按用户要求算普通伤害。网络发送前去掉普通附属组织的头部标记。
- Chaos 布料可能直接读取形体集合，不能假定 QueryOnly 就不会影响布料。有效布料碰撞资产须明确保留或独立绑定。 原因：QueryOnly 控制碰撞用途，不保证布料读取形体集合时忽略该对象。
- 多姿态补洞需要形体预算。骨骼局部网格分块合并时先按该骨最小 cell 索引平移再做二倍粗化；直接整除负索引会把跨原点数据永久分在不同八分区。
- 修改骨骼姿态后，查询体必须使用同一最终姿态。FPSGAME 在程序化受击及恢复帧提交 kinematic bone transforms，再触发骨骼完成事件；不要移动正在模拟的刚体。远端交战的权威角色不能仅在被本机摄像机看见时刷新活体碰撞。 原因：物理形状与可见网格用途不同，额外碰撞可能阻挡原有移动或交互查询。

## 肩口漏空的区分

先区分缺三角面、UV 分裂点权重不一致和抬臂时肩部权重内折。生活区女性 B 的同位置 UV 顶点存在不同权重，女性 A 有肩部过渡内折；生产修复在源位置焊接分组上处理权重，再保留各自 UV 角点与原拓扑。改变权重时同步反算绑定空间位置和法线，不能只补面掩盖裂缝。两者最终配方均为 `Tools/StaffLivingShoulder/repair_shoulders.py`。 原因：未改表面的着色与变形依赖现有面角属性，整体重建会扩大局部修改的影响。

## 命中结算与网络

- 显式阵营优先于生命周期标签：敌人生成的小皮肤手也有 `Summoned`，不能因此被玩家射线当友军跳过。
- 复杂凸包射线先求真实表面的第一命中，再尝试带膨胀的宽容回退。先膨胀所有叶片可能制造更早的擦边命中，反而使合法根冠接触点超出回执距离限制。
- 移动后的世界点不能直接用后来姿态解释。接触时刻、弱点遮挡和已失效器官规则见 [怪物延迟命中](../../ue5-save-load-replication/references/monster-delayed-hit.md)。 原因：碰撞查询的命中对象未必等于真正遮挡面，错误分类会阻断可达目标。

2026-10-18 案例：17 类人形配置，18 类非人形表面排查；16 个非人形模型引用的 15 个 PA 补洞。守寝者仅补碰撞，未增加 HP/伤害/死亡玩法。完整本机已有构建/保存回执；34 类隔离权威检查不等于真实双端联机或动态布料验收。源码、恢复前置与证据边界见工程 `Docs/Publication/FacilityMonsterHits20261019/README.md`。

## 浮空/异形骨骼怪紧凑枪械命中盒（`bTraceComplex=True` 必备项，2026-12-09）

- **导航胶囊与弹道命中解耦**：枪械 `FPSBallisticsComponent` 使用 `ECC_Visibility` 且 `bTraceComplex=true`。浮空或细长异形怪（如 `ABlueCrystalSeveredHand`）严禁保留宽大胶囊阻挡 `ECC_Visibility`（否则打周围空气即判命中），必须收紧导航胶囊并设 `GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore)`，由 `GetMesh()`（`CharacterMesh`、`ECC_Visibility=ECR_Block`，权威端 `AlwaysTickPoseAndRefreshBones`）承载精确骨骼命中。
- **程序化 `UPhysicsAsset` 必须启用 `CTF_UseSimpleAsComplex` 并重建物理网格**：在 C++ 构建 `USkeletalBodySetup` 胶囊时，缺少以下四项会导致 `bTraceComplex=true` 射线直接穿透失效：① `Body->CollisionTraceFlag = CTF_UseSimpleAsComplex`；② `Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics)`；③ 胶囊尺寸按 `ScaleInv = 1.f / BoneT.GetScale3D().GetAbsMax()` 归一化并调 `Body->InvalidatePhysicsData(); Body->CreatePhysicsMeshes();`；④ `InMesh->SetEnablePerPolyCollision(false)`。
- **死亡同步关网格碰撞**：改为网格承载 `ECC_Visibility` 后，`EnterDeath()`、`OnRep_State(Dead)` 与晚加入 `BeginPlay(Dead)` 必须同步执行 `GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision)`，否则死亡碎裂/消散期内残尸仍会挡子弹。参考实现：`ABlueCrystalSeveredHand::PrepareHandPhysics`。
