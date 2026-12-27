# 骨骼 FBX 根骨 `_001` 防坑、共面穿模根治、三狙水平后托与左轮后坐力校准工程契约

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，制作脚本从工程根或已配置的制作源根解析相对路径。

---

## 1. UE 5.8 骨骼 FBX 重导根骨 `_001` 防坑与共面 Z-Fighting 根治（Pit Viper 2011 × 7 实证）

1. **Blender 重导 UE 5.8 骨骼 FBX 的根骨 `_001` 陷阱与硬门禁**：
   - **成因**：从 UE 5.8 导出 `SkeletalMesh` FBX 再导入 Blender 时，Blender 会自动生成 `EMPTY(SK_Name, scale=0.01) → ARMATURE(SK_Name.001, scale=100) → MESH` 包装层级。若直接导出 FBX，会凭空写出 `SK_Name_001` 根骨，UE 5.8 加载立即报警 `Skeleton is missing bones that SkeletalMesh needs: SK_*_001` 并污染 `*_Skeleton.uasset`。
   - **Blender 端强制解包序列**：记录完整世界矩阵（`mw = obj.matrix_world.copy()`）→ 解除 `ARMATURE` 与包装 `EMPTY` 的父子关系并恢复 `mw` → 删除包装 `EMPTY` → 先将 `MESH` 改名为 `<orig_root>_Mesh` 释放原名 → 将 `arm.name` 与 `arm.data.name` 严格恢复为 `orig_root` 后再导出 FBX。
   - **UE 5.8 导入端与冷启双门禁**：导入脚本硬断言 `bad001 == []`、`root_bone == orig_root`、MorphTarget/骨骼/材质槽/`MI_BareSkinV10` 索引零丢失且全部关联 `*_Skeleton.uasset` 字节零修改；完成后必须在独立新进程 `-NullRHI` 冷重载回读确认零缺骨警告。
2. **蒙皮枪身共面穿模（Z-Fighting）V2 标准修复法**：
   - **禁止沿面法线 `-gn` 盲推**：跨边框顶点沿面法线内推会在握把框边线撕出锯齿缺口与尖刺残片。
   - **标准流程（严格全覆盖删面 + 纯 X 轴侧向收束）**：以 `BVHTree` 相对外罩壳（如 `Grip frame`）距离/投影判定内壳（如 `Chassis`）：仅删除 **3 个顶点全部被外罩覆盖** 的内层隐藏面；对跨缝边顶点仅施以 **纯 X 轴向内收束 `-1.05 mm`（Y/Z 零位移）**，100% 保护上机匣、外露钢螺钉、海狸尾金属框与主簧座，零锯齿、零缝隙、零 MorphTarget 偏移，并在 LOD0/LOD1/LOD2 验证零穿出。

## 2. 零拼缝流线后握把座与三狙水平顶脊后托 CAD 标准（`BPG-18M` / `SSS-26M` / `M24 玄脊`）

- **流线零拼缝接口（M16A2 × 3、LMG × 3、M24 先进底盘）**：严禁在喇叭裙或异形机匣下叠加阶梯转接块或残留平直拼接线；必须切除原旧裙边并放样连续 $C^2$ 弧面过渡直抵 `20.8 × 33.6 mm` UGR-2 平面安装座；握把侧板防滑筋纹角度必须严格沿握把人体工学倾角走势排布，禁止按世界水平 X 轴硬切。
- **多狙统一水平顶脊与超短曲面颈过渡（`SSS-26M` & `M24 CarbonSpine`）**：
  - M24（原生/先进）、SVD、SVCh 三枪安装狙击骨架托必须保证**单条水平顶脊**（杜绝后段下垂或阶梯起伏），颈部衔接长度压至 **`14–20 mm`** 并以弧面平滑抱合机匣尾座，严禁 `40 mm` 细长转接管或生硬直角边；托腮板压低并全弧倒角（`Z_top = +30.6 mm`），四套变体共享单份 4K 战损硬质阳极 PBR（`MI_SSS26M_Weathered` 继承 `M_UGR2_Guard_Master`，原生支持 `WeaponWetness` 且零额外显存）。
  - 修复历史高模下垂弯曲（如 `SM_M24_CarbonSpine_Advanced` 原 `-4.06°` 尾垂）时，在颈部施加限定区间 $C^2$ 柔顺过渡 + 刚体水平校平（`+4.104°`），并同步对自定义拆分法线做精确 `(J⁻¹)ᵀ` 逆转置变换，保证前部机匣与 UGR-2 座 `0.00 mm` 零漂移且零着色黑缝。

## 3. 共享动画轨按 `Definition` 分流的左轮后坐力校准与 MW19 R8 原味拍枪红线

- **共享开火动画的逐枪后坐力校准（`RevolverSingleRecoil.inl` + `GunplayRecoilMotion`）**：当多把武器共享同一条开火 `AnimSequence`（如 `ue_dan_wesson715` 与 `ue_rsh12` 共用 `A_DW715_fire` / `A_DW715_fire_ads` / `A_Dual_DW715_l_fire`）时，`GunplayRecoil::FTrack` 必须携带可选 `Definition` 字段且 `FindTrack(Clip, Definition)` 必须**先匹配 `(Definition + Path)` 再回退 `Path`-only**，按各枪真实基线参数（`DW715: 155/125/1.0`、`RSH12: 225/140/0.4271`）计算 `Gain = sqrt(Handling.RecoilScale / Reference.RecoilScale)`，确保单持右手、单持左手双手、孤立左手与双持装减后坐力改造件后枪口上跳与相机后坐同步收敛；孤立左手手枪（`IsLoneLeftHandRig()`）须走正常 ADS 相机系数而非双持腰射权重。
- **MW19 R8 空仓拍枪还原红线**：原生 MW19 R8 骨骼空仓换弹（`M4A1_V9_ActionLibrary.blend`）已含完整展掌正面侧拍与原生 `M4A1MW19Camera.inl` 镜震，禁止在 C++ 再叠加合成拍枪偏移与 `85%` 镜震衰减（`SupportsMW19BoltSlap = false`）；重构大弹鼓空仓动画时仅拉直弹鼓插匣段，拍枪段（`f103..f215`）须相对原始 R8 源保持 `0.000000 cm` 逐帧还原。

## 4. 双形态图标、非 JSON 配件预载与 1P 复用渲染隔离

- **双形态图标成对落盘**：`M4GunsmithLayout.cpp` 在工匠改枪台读 `AttachmentIcons20260913/FramedFirearms/<key>.png`，在独立调试改枪台（`IsStandaloneWorkbench()==true`）读根目录 `AttachmentIcons20260913/<key>.png`；新建或翻新枪械改造件图标必须**同时产出无框 `1024²` 透明 PNG 与有框 `1254²` 铆钉圆框 PNG**。
- **非 JSON 字符串配件异步预载与 `AlwaysCook`**：未写入 `gunsmith.json`、仅靠 C++ 拼接的骨架/碳纤后托与默认独立握把（`SM_SniperSkeleton_{SVD,SVCH}`、`SM_M24_ReceiverStock_{Native,Advanced}`、`SM_M24_CarbonSpine_{Native,Advanced}`、`SM_M24_PistolGrip_Default`）必须全数纳入 `WeaponOwnershipPreloadSubsystem` 的 `!IsRunningDedicatedServer()` 分支消除 4K 首切卡顿；仅靠运行时字符串加载的骨骼枪身目录（如 `/Game/Weapons/LMG201/Cover10`）须核验已列入 `DefaultGame.ini` `DirectoriesToAlwaysCook`。
- **1P 复用配件幂等渲染锁**：`SniperSkeletonStock::Configure` / `ConfigureM24Grip` 与 `PistolGripSurface::Configure` 复用既有子件时必须幂等重锁 `NoCollision / CastShadow=false / bReceivesDecals=false / VisibleInRayTracing=false / AffectDistanceFieldLighting=false / AffectDynamicIndirectLighting=false / CullDistance=4500 cm` 与 `SetOwnerNoSee(Host->bOwnerNoSee)`（注意 `PistolGripSurface::Configure` 保留 `SetVisibility(true)` 以兼容双持 `CopyLeftAttachments` 离线 Rig 拷贝）。
