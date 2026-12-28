# M1911「死眼赏金Deadeye Bounty」无损分件 CAD 减面、19.20° 共轴弹匣、双持共享计数条与专属消音音频工程契约

> 沉淀自 `2026-12-27 ~ 2026-12-28` 七项 M1911 专项交付与收尾审计（`M1911DeadeyeBounty` / `M1911GripUpgradeV3` / `M1911MagAndWindow` / `M1911DeadeyeHUD` / `M1911DeadeyeGrip` / `M1911DeadeyeOpt` v3.1 / `M1911SupFireMW19`）。

---

## 1. Blender 5.1 无损 UV 零撕裂分件 CAD 拓扑减面（`M1911DeadeyeOpt` v3.1 范式）

适用于贴图已定稿烘焙、需要在**不重烘 4K 贴图、零 UV 撕裂、零法线翻转与零 ADS 掠射炫光**前提下大幅压缩面数的硬表面传说武器与高模独立握把（实测枪身 4 槽 `113,949 → 56,239` tris `-50.6%`，独立握把 `27,012 → 7,346` tris `-72.8%`，UE 5.8 D3D12 像素保真 `PSNR 39.77–49.59 dB`、`MAD 0.03–0.43/255`）：

1. **优先清除夹紧倒角产生的微米级零宽狭条（`2–5 µm`）**：CAD `BEVEL(clamp_overlap=True)` 常在局部残留上万条宽度仅 `2–5 µm` 的退化微边。先按材质/分件执行 `bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=5e-6)`，可在 `0.000 mm` 几何偏差与 `0` 破洞下直接削去 `50–65%` 冗余三角面。
2. **禁止裸跑 `DECIMATE(COLLAPSE)` 跨 UV 缝减面**：Blender 5.1 的 `DECIMATE(COLLAPSE)` 即使设 `delimit={'UV','SHARP','SEAM'}` 仍会跨 UV 岛折叠顶点引发贴图撕裂。标准零撕裂流程为：
   - 仅提取非流形边、开放边、材质边界及 UV 缝边（同边两侧环 UV 差 `> 1e-4`）；
   - 调用 `bmesh.ops.split_edges(bm, edges=seam_edges)` 物理切开缝线；
   - **必须紧接着调用 `bm.verts.index_update()`**（`split_edges` 会把新顶点的 `v.index` 置为 `-1`，遗漏将导致顶点组写入静默错位或漏锁）；
   - 将全部缝线与边界顶点写入 `PIN_B` 顶点组，以 `invert_vertex_group=True`、`vertex_group_factor=1000.0` 执行纯内部 `COLLAPSE`（绝不触碰边界与 UV 缝）；
   - 减面后执行极小公差焊回 `remove_doubles(dist=1e-7)` 恢复水密拓扑。
3. **同向法线 `0.15 mm` 内缩偏移 BVH 重心传递（根治 ADS 顶面炫光与法线翻转）**：
   - 将高模自定义拆分法线传回减面网格时，若直接用面心查询 `BVHTree.find_nearest`，长条平面（如套筒顶面）边缘极易抓到相邻 `45°` 微米倒角的法线，导致第一人称 ADS 掠射角出现带状高亮炫光；
   - 必须将查询点沿目标几何面法线向内偏移 **`0.15 mm`**（`q = face_center - face_normal * 0.00015`），并在重心插值中强制筛选 `dot(n_src, n_dst) >= 0.84` 的同向源面；最终以 `inverted_loop_normals(dot < 0) == 0` 自动断言。
4. **特殊 UV 编码通道硬断言**：凡使用自定义 UV 通道驱动着色器分段点亮（如死眼赏金 7 发弹底进度灯 `UV.x = (k + 0.5) / 7.0`），合并导出前必须对每个逻辑段校验 `pip_uvx` 完整命中（`7/7`），严禁被减面或自动 UV 打包破坏。

---

## 2. 手枪握把轴共轴弹匣对齐与圆弧覆面透弹视窗

1. **以实机骨架握把走向为唯一弹匣插拔轴**：修改手枪弹匣或传说枪身时，必须先量测现役 UE 骨架的真实握把轴角（如 M1911 握把实际倾角 `19.20°`，而旧厂弹匣骨倾角为 `11.35°`，导致扩匣/聚合物弹匣插出底端产生 `7.85°` 错位夹角）。静态扩匣/透明聚合物弹匣（`SM_M1911_Ext`、`SM_M1911_Polymer_{Standard,Long}`）与全部单/双持 6 套骨架内嵌弹匣网格须统一共轴至 `19.20°`，确保换弹插入与底盖姿态无折角穿模。
2. **圆弧覆面透弹视窗替代穿透切窗**：手枪握把外侧需要透视内部弹匣余弹时，严禁直接挖穿握把侧壁暴露空腔；应构建紧贴握把外曲面的**圆弧形覆面透明视窗**（独立透明材质如 `M_SB2_WitnessGlass`），使原厂/聚合物透明弹匣的余弹数与刻度直接贴窗可读，同时兼容双侧握把防滑纹轮廓。

---

## 3. 双持共享传说计数条、单 DrawCall GPU HUD 与远端异步音效预载

适用于「暴击叠层 + 末发触发特殊决算 + 屏幕准星下方精致计数栏 + 双持共用进度条」类传说手枪机制（以 `UM1911DeadeyeBountyComponent` + `ColdSteelDeadeyeHUD` 为参考）：

1. **双持合并单一共享进度条防冲突契约**：
   - 双持两把同款传说手枪时，在组件内将左右手武器实例 ID 按字典序规范化为 `(TrackedInstanceA, TrackedInstanceB)`（`A <= B`），切槽/左右手顺序互换不触发误重置；仅在真正切离该传说枪或卸下装备时清零；
   - 穿透/多命中或双持左右手交错速射时，**严禁用单个 `LastProcessedFireSeq` 去重**（左右手交错开火序号交替会导致漏计或误去重）；必须维护固定容量的单调环形去重缓冲区（如 `8` 槽 `RecentFireSeqs`），按 `(HandId, FireSeq)` 精确去重。
2. **单 DrawCall `MD_UI` GPU 计数栏与零分配热路径**：
   - 准星下方雕花计数栏（如巴洛克金雕徽匣 + 7 发 `.45 ACP` 弹底）使用单个 `MD_UI` GPU 材质（`M_N9DE_DeadeyeHUD`，4 张精简纹理 + `ActiveCount / ArmedState / FinaleFlash` 标量）替代多节点 Slate 叠图，单 DrawCall 渲染；客户端缓存弱指针 `MID` + `1e-3` 脏检，空闲态 `0 ms` Tick。
3. **远端 `SimulatedProxy` `OnRep_State()` 异步预载末发音效**：
   - 若末发决算音效（如加兰德 A/D 随机清鸣 `SW_N9DE_FinalePing_{A,D}_3D`）仅在本地装备时异步预载，远端代理首次听到队友第 7 发时会落入 `LoadSynchronous()` 触发游戏线程尖峰；必须在 `OnRep_State()` 发现远端首次收到活跃传说态时立即触发异步 `LoadFinaleAudio()`（同时守卫 `!IsRunningDedicatedServer()`）。

---

## 4. 单把武器专属消音器开火声的 1P / 3P / 专服隔离路由

需要为某一把手枪（如 M1911）独立替换消音器开火声，而不影响共用 `/Game/Weapons/Audio/S_Pistol_Suppressed` 的其余手枪（Pit Viper / G18 / 沙鹰 / RSh-12）时，必须完整落齐 4 处链路：

1. **按 `Definition` 分流与 1P Stereo → 3P Mono 映射**：在 `PistolAudioAssets.h` 提供 `SuppressedFor(Definition)` 返回专属 1P 立体声 `SW_M1911_SupFire`（其余手枪保持默认 `S_Pistol_Suppressed`），并在 `LongGunAudio.cpp::WorldPath()` 注册 1P → 3P 单声道世界资产 `SW_M1911_SupFire_World`（配独立 `ATT_M1911_SupFire_3D` 与 `CON_M1911_SupFire`）。
2. **`FPSPlayerBodyGunEffects.cpp` 信道竞态重试与专服 `-NullRHI` 双路兜底**：
   - 在 `PresentGunEvent` 装备/开火消息竞态重试中同步识别专属消音路径（与 `S_Pistol_Suppressed` 并列），防止远端客机丢第一枪消音；
   - 在 **Single 与 Dual 两处 `DescribeGun`** 中均对 `-NullRHI` 专用服补充软路径解析兜底（专服不加载 `USoundWave` 实例但必须把有效软路径写入复制表现包），避免专服联机下远端听不到专属消音。
3. **专用服预载与常驻加载短路**：`FPSGAMECharacterInitialization.cpp` 与 `WeaponOwnershipPreloadSubsystem.cpp` 中加载/预载 `SW_M1911_SupFire` / `SW_M1911_SupFire_World` 必须以 `!IsRunningDedicatedServer()` 守卫，专服零音频内存占用。
