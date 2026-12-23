# 瞄具直锁导轨、止鸣消音器与霰弹枪方案 B 升级工程契约（2026-12-23）

**第一条（FPSGAME）　文件位置与引用路径。** 新建或维护枪械瞄具、消音器与霰弹枪动作/配件前，先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)，正式资产走 `/Game/Weapons/<Topic>_YYYYMMDD/` 隔离目录，母本与烘焙入 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/`。

---

## 1. 瞄具去冗余衔接件、直锁 1913 导轨与手枪三道禁装门禁

- **去外挂垫块、夹具归零直锁**：新增或翻新通用瞄具（`PX-20` / `HX-10` / `TX-800R` / `EOTech 552` / `VX-16`）时，优先将瞄具底部的 1913-QD 燕尾夹具中心归零至 `X=0, Z=0.000 mm`、双侧 45° 内倾燕尾爪同时兼容 `19.28 mm` 与 `21.2 mm` 顶轨，直接拆除 `SM_M870_OpticSeat_*`、`SM_Saiga12K_OpticSeat_*`、`SM_M249_CommonRail` 及分体 `SM_RSH12_Rail_*` 等二次垫高块（仅物理刚需如 `M16A2` 提把倒 U 座、`ASH-12` 前准星避让薄靴、`Saiga-12K` 光滑机匣盖导轨座除外）。
- **过重/过大瞄具的手枪禁装三道防线**：禁用手枪/左轮装备重型瞄具（`thermal_scope` 禁全 6 手枪/左轮；`eoth_holographic` 禁 4 款无顶轨手枪仅留原生顶轨 `ue_rsh12`；`lpvo_1_6x` 禁全手枪/左轮含 `ue_rsh12`）时，必须在 `UGunsmithSystem` 全部 **3 处选项载入循环**（common 合并、LMG 合并、**武器直配 JSON 循环**）同步调用 `<Optic>Assets::SupportsWeapon(W.Id)`，确保 UI 隐藏、服务端 RPC 拒绝与 `Normalize()` 老存档自动清洗三端 fail-closed 一致。
- **物理光学窄边正圆目镜与防穿透**：
  - 高倍/变倍实镜目镜环使用 `≥72` 段正圆轮廓（禁 12–16 段低模折角），并采用 `0.5 mm` 实心水密后镜盘根除单面片背面剔除；全息/热成像窗口确保 `1.85–3.8 mm` 哑光窄边且镜内无任何内部结构探出视野。
  - 修改 `M_PhysicalScopeLens` 分划须同步更新 `Reticle.hlsl` 与 `ReticleInk.hlsl` 并无头重编确认 `0 error(s)`；重导多槽瞄具（如 PSO-1）须按 FBX 槽序确定性绑定材质，防止 PSO-1 模型或材质串槽污染其他瞄具。

## 2. Blender 5.1 → UE 5.8 高精度硬表面与 CAD 浮雕铁律

- **加权法线 + 三角化保切线**：CNC 硬表面件优先施加 `WEIGHTED_NORMAL(weight=100, keep_sharp=True)` 根除平面枕形平滑模糊；导出副本前加 `TRIANGULATE(keep_custom_normals=True)` 消除 N-gon 导致的 Blender FBX `use_tspace=True` 切线导出失败；UE 侧关闭 `recompute_normals` 并开启 `use_mikk_t_space`、`use_high_precision_tangent_basis`、`use_full_precision_u_vs`。
- **1:1 单位换算防 100× 缩放**：Blender `unit_settings.scale_length = 1.0`（米）下，FBX 以 `global_scale=1.0, apply_scale_options='FBX_SCALE_NONE'` 原生导出即精确映射为 `1.0 m → 100.0 UE cm`，**严禁再对顶点额外乘 100×**。
- **暗哑光表面统一 `TC_BC7`**：哑黑 DLC 钛、暗枪钢阳极氧化与 4K 激光蚀刻字符的 BaseColor 与线性 ORM 贴图统一采用 **`TC_BC7`**（替代 BC1/`TC_MASKS`），彻底消除 4×4 色块噪点与刻字糊边；法线走 `TC_NORMALMAP`（`sRGB=False, flip_green_channel=False`）。
- **枪口冠面防共面 Z-Fighting**：多爪/齿状枪口冠凸台前端面必须与主筒端面保持 `≥1.20 mm` 阶梯高度差，严禁同平面重合；内导流涡流片外径严格小于内圈金环内径，避免截断插穿。

## 3. 多狙击枪枪口适配：阶梯凸台包覆与共享 `WPN_root` 5° 滚转归零

- **先测三枪真实枪管轮廓 `r(x)` 再定尾领**：实测 `M24` 枪口自带 `15.76 mm × Ø30.51 mm` 阶梯凸台（后接 `Ø26.94 mm` 重枪管），`SVD` 裸管 `Ø16.24 mm`（前准星座距端面仅 `~10 mm`），`SVCh` 裸螺纹管 `Ø17.69 mm`（距折叠准星 `121 mm`）。通用狙击消音器（`SM_ZM762S`）采用 `-7.0 mm` 收口尾领（外径 `Ø32.0→36.4 mm`、内孔 `Ø15.6 mm` 零背缝），`M24Attachments.cpp` 后缩 `9.2 mm`（总包覆 `-16.2 mm`）即可零额外网格彻底包住 M24 凸台直抵重枪管（距 Palma 准星仍留 `50.1 mm`），同时在 SVD 前留出清晰净空。
- **SVD 与 SVCh 共享 `5.00°` 滚转骨架**：`SK_SVD_ModularStock` 与 `SK_SVCH_RealFoldingSights` 共享滚转 `5.00°` 的 `WPN_root`，有方向性装饰/刻字的枪口件（如 `ZM-762S`）在 `M4MuzzleVisual.cpp` 中必须对 **SVD 与 SVCh 两者均采用 `SVCHWeaponAssets::SightUp`** 归零至 `0.00°` 正立。

## 4. 霰弹枪方案 B 单手高位战术冲刺、MatchSaverZ 与物理快装管交接

- **方案 B 单手高位战术冲刺**：M870（`M870_MW19_20261222`）与 Super90（`Super90_MW22_20261222` 103 骨 `M4` Manny 换臂）统一采用单手高位战术冲刺 + 左手沿 $C^2$ 弧线离握摆臂（`FGripPoseLayer` `1.0 → 0.0` 进入、`0.0 → 1.0` 直接回握当前前握把，零裸护木绕道），彻底消除全 4 款前握把（含共振环握）冲刺腕部扭曲。
- **前握把细节全枪一致性**：垂直握把破面/法线修补（`VerticalGrips_20261220`）与阻手器（`prism`）右拇指收束包覆握姿（`PrismUniform_20261223`）定稿后须批量回写全部宿主枪械，避免跨枪手感与外观割裂。
- **MatchSaverZ 与物理快装管零显存复用**：Super90 空仓首弹在 `EmptyMatchSaverHideBegin` 隐藏静置 `12gauge_mounted` 槽并无缝交接 `WPN_Shell` 拨入抛壳窗；M870/Super90 共用 4K PBR 物理空管 `SM_M870_Speedloader_Dropped`（`+0 MB VRAM`），于 `f=74` 甩腕释放帧交接至纯客户端 `WeaponMagazineDrop::SpawnPhysicalMagazine`（独立 `UBoxComponent` `WorldStatic`-only 碰撞、视觉网格 `NoCollision` + 关 RT/DF/Decal + `LDMaxDrawDistance=4500 cm`，并受 `!IsRunningDedicatedServer() && GetNetMode()!=NM_DedicatedServer` 双守卫）。

## 5. 原生 `WeaponWetness` 湿态与专服/重导防退化

- **新建不透明武器/配件干材质直接内置 `WeaponWetness` 标量（`default=0.0`）**：`UWeatherViewEffectsComponent::ResolveWet()` 原生识别该标量并实时驱动 `0.0→1.0` 雨天光泽（干态零变化、`+0 MB VRAM`、零改动公共 `DA_WeaponWetIndex`）。
- **重导脚本防 1-LOD 静默退化**：所有 UE 5.8 Python 重导脚本必须用 `u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)` 并显式写入 `StaticMeshReductionOptions(auto_compute_lod_screen_size=False)` + `set_lod_screen_sizes`，收尾阶段再经独立冷启 `-NullRHI` 进程回读确认每档面数与屏占比非零。
