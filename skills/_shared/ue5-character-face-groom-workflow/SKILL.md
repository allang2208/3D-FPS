---
name: ue5-character-face-groom-workflow
description: FPSGAME UE 5.8 角色捏脸、MetaHuman 模块化头模形变、零插件依赖 Groom 毛发绑定、发色/瞳色/全身肤色校准、NPC 工人换头无缝衔接与 D3D12 无头肖像验收标准。新建或维护男女捏脸预设、头模 MorphTarget、Groom 绑定或 NPC 头部替换时使用。
---

# FPSGAME UE 5.8 角色捏脸、Groom 毛发与 NPC 换头标准工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

> 代码地图、资产包名、校准色值与离线脚本索引见 [code-assets-and-calibration.md](references/code-assets-and-calibration.md)；3D 实时捏脸工作台与肖像 UI 渲染规范见 [face-customizer-3d-studio.md](../../ue5-ui-umg-slate/references/face-customizer-3d-studio.md)。

---

## 1. 零插件依赖 MetaHuman 模块化头模 MorphTarget 规范

1. **制作宿主与发布隔离（强制 `MH_DEP = 0`）**
   - 离线提取与烘焙必须在独立 `AuthorHost` 中完成（通过目录联接挂载只读 MetaHuman 源）；正式发布到 `/Game/Characters/ModularOutfit20260924/<Feature>/` 的所有头模、材质、贴图、Groom 与 Binding 资产**严禁残留 `/MetaHumanCharacter/` 或 `/MetaHumanCoreTech/` 依赖**，发布回执必须核验 `MH_DEP = 0` 与 `F:`/`D:` SHA-256 `STALE = 0`。
   - 新增发布目录必须登记到 `Config/DefaultGame.ini` 的 `DirectoriesToAlwaysCook`，且写 `Content/ColdSteelData/player_body.json` 必须遵守 `Docs/Workflow/player-body-config-publication.md` 按字段写入。
2. **40 通道 `MFC_*` 形变安全底线**
   - 所有滑条统一使用整数 `[-100, +100]`（运行时映射至 `[-1.0, +1.0]`），采用 `Partition-of-Unity` 区域权值平滑混合。
   - **三处零形变锁死区**：颈部接缝环（Neck Seam）、耳根环（Ear Root）与头皮发际边缘（Scalp Rim）delta 强制归零，确保无论怎么捏脸，脖颈与衣领不裂孔、发套与头皮不脱节。
   - **刚体平移件**：眼球与牙齿只做整体刚体跟随平移，禁止非均匀剪切拉伸导致眼白穿帮或咬合错位。
   - 同步烘焙 LOD0 与 LOD1 顶点切片 Morph，离线必须通过翻转三角面门禁（`flipped_tris == 0`）。
3. **预设目录解耦防全量重编（关键工程红线）**
   - 预设脸数据表（如 `FPSFaceCatalog::GetPreset` / `GetFemalePreset`）**必须放在 `.cpp`（`FPSFaceCustomizationApply.cpp`）中实现**，头文件（`FPSFaceCustomizationTypes.h`）仅保留 `FPSGAME_API` 声明。严禁把调参表内联在被全工程包含的头文件中，否则每次微调五官都会触发 ~1000 个编译单元级联重编。

---

## 2. 零插件依赖 Groom 毛发与 Binding 规范

1. **UV / 拓扑绑定锚定**
   - 烘焙 `UGroomBindingAsset` 时，必须把 `SourceSkeletalMesh` 指向与原 MetaHuman 拓扑及 UV 完全一致的 `TransferRef_Legacy01/02`，`TargetSkeletalMesh` 指向发布的 `SKM_<Name>_head_Customizable`，防止毛囊 UV 漂移或额头/鬓角整体错位。
2. **UE 5.8 形变头模必设运行时属性**
   - `enable_global_interpolation = False`：禁用全局插值，根治头骨 Morph 形变时整顶假发漂移、悬空或与头皮剥离。
   - `enable_simulation = False`：捏脸与日常角色默认关闭昂贵物理模拟，避免 3D 预览窗格发丝抖动与多人场景 CPU 开销。
   - 宿主头模开启 `SkinCacheUsage = Enabled`；运行时更新 Morph 后显式触发 `RefreshBoneTransforms()` 与 `MarkRenderDynamicDataDirty()`，确保 Strands 立即贴合新轮廓。
   - Groom 组件设 `bUseAttachParentBound = true`，防止镜头特写或大仰角转头时发束被错误视锥剔除。
   - 装备联动：佩戴封闭头盔时直接隐藏胡须与头皮发束，不卸载已绑定的 `UGroomBindingAsset`。

---

## 3. 发色、瞳色与全身肤色跨部件校准

1. **`M_hair_v4` 指数黑色素曲线与冷银去黄**
   - MetaHuman `M_hair_v4` 的 `Melanin` 响应呈强烈非线性指数分布，需在 D3D12 实拍下定标自然档位（如黑 `0.99` / 深棕 `0.82` / 栗棕 `0.68` / 金灰 `0.48` / 红棕 `0.60` / 银灰 `0.32`），并将 `hairDye.A = 0` 避免塑料染色感。
   - 冷银/灰白发色（`bIsCoolSilver`）必须对眉毛与胡须额外施加 `Desat = 0.85`，防止浅色发丝在暖光下偏黄脏。
2. **瞳色贴图原色陷阱（严禁跨性别盲套 LUT）**
   - 女性 Kaitlin 的 `M_eye_eyeball_unified` 底图本身偏蓝而非中性灰；**绝不可直接复用男性中性底图的虹膜色表**，必须按头模基底单独标定 `FemaleEyeColors[8]` 并在真实 D3D12 光照下核验深褐/琥珀/黑曜石等暖色档不泛青。
3. **头—身—服装—1P 手臂全链路肤色同步**
   - 每次切换肤色必须同步写入 `Basecolor Global Value`、`Basecolor Global Saturation` 与 `Multiply Post-Bake` 到四处：头部网格、3P 裸体身体、3P 模块化服装裸露皮肤（`UFPSModularOutfitComponent::SetFaceSkinTone`）及 1P 裸手/前臂（`FPSPlayerFirstPersonBody.cpp`），杜绝领口与手腕色差断层。

---

## 4. 预设五官审美调优纪律

1. **先出单滑条方向图谱，再批量写预设**
   - 每次针对新头模批量制作预设前，先用离线脚本出一次单滑条 `-100 / 0 / +100` 方向图谱，确认每个 `MFC_*` 通道的正负几何方向（例如 Kaitlin 上 `EyeSpacing` 负值为眼距收拢、`EyeTilt` 负值为外眼角微扬；凭经验猜测正负号极易批量翻车）。
2. **女性 Kaitlin 黄金比例基线（用户验收基准）**
   - 眼距收拢至 `-44..-48`、外眼角倾斜 `-16..-38`、收窄颌骨与下巴过渡，并保持秀气小唇（`MouthWidth -32..-44`、`LipThickness -30..-44`），避免欧美写实底模在亚洲审美下显得眼距过宽、唇部厚重。

---

## 5. NPC 工人（采石场 / 伐木场）换头无缝衔接规范

1. **零缝隙骨架与遮罩对齐**
   - 替换旧 NPC 头部时，通过 `CopyPoseFromMesh` 并对齐 `pelvis` 骨系参考实现 `0.000 mm` 空间重合。
   - 使用原机身材质 **Slot 5（`NeckSeam` 遮罩）** 隐去旧原生头颈，不破坏原 NPC 身体网格资产。
2. **专用零影响衣领防穿模 Morph（`MFC_WorkerCollarTuck`）**
   - 当工人高领工装与可自定义头模后颈/锁骨轻微穿模时，严禁改动玩家共用的颈部基础拓扑；应单独烘焙专用通道 `MFC_WorkerCollarTuck`（玩家始终 `0.0`，工人设为 `1.0`），兼顾玩家零回归与 NPC 零穿模。
3. **专用服与性能红线**
   - `NM_DedicatedServer` 下完全跳过 Groom/MID/Morph 构建；NPC 工人 Groom 关闭 `bVisibleInRayTracing`（剔出光追 BLAS 降低 GPU 成本）；进入休眠/休息状态时同步暂停刷新与隐藏非必要组件。

---

## 6. UE 5.8 无头 D3D12 批处理加速与验收门禁

- 运行无头资产构建或肖像批量渲染命令时，必须附带隔离与防锁标志，避免抢占并行会话的 DDC、Zen、AssetRegistry 与 MCP 端口：
  ```text
  -Multiprocess -NoAssetRegistryCacheWrite -LocalDataCachePath=<isolated_ddc> -ZenDataPath=<isolated_zen> -ini:Engine:[/Script/Engine.RendererSettings]:r.VirtualTextures=False -ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False -ini:Engine:[/Script/UnrealMCP.UnrealMCPSettings]:bAutoStartServer=False
  ```
- 交付收尾核验清单：`MH_DEP = 0`、`STALE = 0`（`F:`/`D:` 资产 SHA-256 一致）、`CPP_STALE = 0`（`UnrealEditor-FPSGAME.dll` 晚于所有 C++ 修改）、`Config/DefaultGame.ini` 含必焙目录、一次性渲染图与探针脚本全部归档 `trash/` 并保留外部 SHA-256 清单。
- **外围/室内模块化 Groom NPC 网络与视距预算（2026-12-04，天文台助理沉淀）**：
  - 远离出生村的室内/据点常驻 Groom NPC（如 `AMountainObservatoryAssistant`）禁止设 `bAlwaysRelevant = true`，应改用 `bAlwaysRelevant = false` + `SetNetCullDistanceSquared(FMath::Square(16000.f))`（`160 m`），避免玩家仍在村庄时提前加载 7 路 HairStrands Groom 与 50k 网格。
  - 按可见性分层收紧 `LDMaxDrawDistance`：`BodyMesh = 100 m`（自动 LOD0–3）、`HeadMesh = 45 m`（仅近景保持 Forced LOD0 40 路形变）、`Groom = 35 m`（山路外部不可见室内脸部时不光栅化 HairStrands）。
  - `NM_DedicatedServer` 下所有纯表现 NPC（含 Groom 助理与非 Groom 科学家 `AMountainObservatoryScientist`）必须清空网格引用、隐藏并 `SetComponentTickEnabled(false)`；服务端科研/待机动画 `ForceNetUpdate()` 须按玩家距离（`≤140 m`）门禁，无人近场时零网络广播。
