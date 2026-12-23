# AKM 火长矛 V4、全 3 枪身 Direct R3 战术件、4 后握把抓握与三挺机枪动画/音效工程契约

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，制作脚本从工程根或已配置的制作源根解析相对路径。

沉淀自 2026-12-21 至 2026-12-24 期间 **QJB-201 V3 重制与 MW19 动画/弹链/弹鼓推广、PKM 方案 B 左上臂避镜与原声替换、M249 弹箱消闪、3 机枪+3 霰弹枪动态图标、AKM 火长矛 V4 烬火磁轨炮×高速自转转子、AKM 全 3 枪身 Direct R3 战术件与全 4 后握把右手精确适配** 实战经验。

---

## 1. 镂空传说枪身精简宿主骨架与高速自转核心（`AKM Fire Lance V4`）
- **精简宿主骨架防穿模（`SK_AKM_FireLance_Base`）**：传说枪身外壳带镂空炉窗/能量槽时，严禁直接隐藏原厂枪体材质或靠遮罩硬盖；应保留原骨架全部 100 根骨骼与 6 槽精确材质名（`M_AKM_Soviet_PBR` 仅留 1 枚隐藏占位三角面，完整保留木托/木握把/弹匣/Manny 1P 手臂），彻底杜绝旧铁壳与枪机穿入中空炉窗。
- **新建宿主骨架双表必登**：凡引入新的精简宿主 `SkeletalMesh`（如 `SK_AKM_FireLance_Base`），必须同步登记：
  1. `Content/ColdSteelData/modular_outfits.json` 的 **`jason` 与 `kaitlin` 男女双表**（否则 1P 衣袖/手套无法自动适配该传说枪身）；
  2. `Source/FPSGAME/Characters/FPSBodyRifleStockContacts.h`（否则 3P 后托/握持接触位失配）；
  3. 同步核查 `PhantomRearGripVisual.cpp` 等后握把附件组件的 `OnlyOwnerSee` 与 1P 渲染标志同步。
- **独立高速自转核心组件（`UAKMFireLanceRotorComponent`）联机与专服铁律**：
  - 挂接旋转子件（`SM_AKM_FireLance_Rotor`）必须设 `Rotor->bUseAttachParentBound = false`（防止父骨包围盒误剔除）；
  - 必须具备 **三重专用服短路**：`IsRunningDedicatedServer() || (World && World->GetNetMode() == NM_DedicatedServer) || (GI && GI->IsDedicatedServerInstance())`（同时覆盖独立专服与 PIE Dedicated Server）；
  - 多人/PIE 客户端获取本地相机距离严禁写死 `UGameplayStatics::GetPlayerCameraManager(this, 0)`，必须遍历 `World->GetPlayerControllerIterator()` 仅读取 `PC->IsLocalController() && PC->PlayerCameraManager`；
  - 3P 端严格接入 `3000 cm` 剔除、`WasRecentlyRendered` 遮挡门禁、`1200 cm` 外 `0.033 s` / 休眠 `0.25 s` 降频及 `CoreHeat` MID 脏检查（`> 0.004f`），并由 `FPSPlayerBodyGunEffects`（远端开火 `NotifyShot()`）、`FPSPlayerBodyEquipment`（过滤客户端专有 `AKM.RedRidge.Rotor` + 切枪/晚进 `NotifyWorldWeaponChanged()`）与 `FPSCombatHealthComponent`（死亡停转）闭环。

## 2. UE 5.8 Interchange FBX 缩放崩坏绕行与 `UAnimSequence` 大小写坑
- **GeometryScript UE-cm `.bin` 直写替代 FBX 重导**：UE 5.8 Interchange 在部分定制静态配件 FBX 重导时会忽略 `convert_scene_unit=False`，导致网格被放大 100× 或退化塌缩为几十面（如 `SM_PhantomRearGrip`、`SM_AKM_StableAntiSlipRearGrip`）。遇此问题直接由 Blender 导出精确 UE 厘米单位原始顶/面/法线/UV `.bin`，在 UE 无头脚本中经 `GeometryScript` 直写 `UStaticMesh` + 原生 3-LOD 减面 + 严格包围盒与面数断言（见 `Tools/Weapons/AKMFireLanceR25_20261223/reimport_akm_reargrips_clean_ue.py`）。
- **UE 5.8 `UAnimSequence` 批量微调骨轨大小写陷阱**：`dmi.get_bone_track_names()` 返回的骨名大小写可能与目标字符串不匹配，直接精确比对会静默丢弃 `WPN_root` 导致整枪错位；必须先做小写索引映射并通过 `AnimationLibrary.get_bone_pose_for_frame` 回读原始姿态，再叠加 2-Bone IK 与离握自动衰减权重 `w ∈ [0, 1]`（确保 `draw_first/holster/melee/reload` 的离握段 0 污染）。
- **多枪身 Direct R3 战术件 3P 清单与原厂件隐槽防重影**：
  - 任意枪械接入多枪身 Direct R3（单/双槽）后，必须在 `FPSPlayerBodyEquipment.cpp` 将其定义 ID 纳入 `bFittedRail`（过滤隐藏 `underbarrel` 并按逻辑槽序确定性排序双装 `FL-01`），确保权威与客机 3P 清单顺序 100% 一致；
  - 3P 捕获原厂可拆段（如 `M_AKM_FactoryStock` / `M_AKM_FactoryRearGrip`）的匹配谓词必须覆盖 **Body 0 原厂枪身**（如 `AKMSoviet::Matches(Source)`），不可只匹配传说枪身，否则原厂枪身在 Listen Server / Client 3P 换装后托/握把时会出现原厂木件重影。
- **UE 5.8 D3D12 无头实拍防灰马赛克**：新建或刚重编的材质在离屏 D3D12 截屏时，首帧可能因着色器异步编译未就绪呈现灰色默认棋盘格；实拍脚本开拍前须插入 **≥ 12 帧着色器预热循环** 再抓图。

## 3. 轻机枪（QJB-201 / PKM / M249）三供弹动作、方案 B 避镜与弹箱消闪
- **QJB-201 4K PBR V3 与三供弹动画（`LMG201_MW19_GMod_20261222`）**：
  - 8 组独立 4K UV 套装（枪托/后握把/机匣/护木枪管/40 发弹匣/布弹药袋/机械瞄具与脚架/75 发弹鼓）+ 机械瞄具 ADS 精准对齐 + 右侧独立拉机柄分体构建；
  - 软弹链/弹药袋换弹与空仓换弹采用零扭腕 2-Bone IK（防止手肘/手腕“面条式”错误拉伸），战术冲刺直接复用已验证步枪/机枪方案；定稿的 75 发大弹鼓握姿与非空仓/空仓换弹轨迹通过 `retarget_drum_all_rifles.py` 跨步枪家族统一衔接。
- **方案 B 不改左手关键帧消除上臂入镜（`PKMArmOpeningControls.inl`）**：
  - 当机枪初次装备/换弹时出现左上臂短暂进入 1P 镜头视野、但左手抓握动作已经定稿不宜硬改关键帧时，采用方案 B：在 `FPSOutfitArmClearance` 运行时按动作时间窗平滑驱动锁骨/上臂避让曲线，在不破坏任何左手抓握接触点的前提下彻底消除上臂入镜穿镜。
- **M249 弹箱消闪、机枪统移速与 3 机枪+3 霰弹枪实时图标**：
  - 修复 M249 换弹过渡窗内弹药箱骨骼缩放/显隐跳变导致的模型闪动（`Tools/M249_MW19_Game_20261221/fix_m249_box_flicker_ue.py`）；
  - 全三挺机枪（QJB-201 / PKM / M249）装备移动减速统一标定为 `-15%`（同步 `skills.json` / 审计命令列 / UI 文案）；
  - 全部 3 挺机枪与 3 把霰弹枪统一纳入动态实时背包图标规则，改枪后自动刷新当前改造外观。
