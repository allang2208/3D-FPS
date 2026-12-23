# QJB-201 Wave 2 R5 正式接入 + 全步枪/霰弹大弹鼓 R5 换弹覆盖（`LMG201_MW19_Game_20261222`）

> **路径与归属**：本目录存放全部可重跑制作、重定向、无头入库与 UE 5.8 D3D12 视觉质检脚本；可编辑母本、FBX、SHA-256 改前备份及一键回退脚本落盘于 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1\`；D3D12 实机质检图板落盘于 `F:\FPSGAMEData\ArtReviews\Weapons\LMG201_MW19_GMod_20261222\Game_R1_QA\`。

## 1. 交付范围

1. **QJB-201（`ue_lmg201`）Wave 2 R5 全量 UE 5.8 接入**
   - 升级骨骼网格：`/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10`（完整保留 Wave 1 V7 机匣/护木/双侧 5 槽 CNC 皮轨、17 材质槽、4 级 LOD、`SK_LMG201_FeedSkeleton` 与分离式两段折叠拉机柄 `WPN_ChargingHandle` + `WPN_BoltCatch`，将 5.8×42mm 弹链升级为 **11.35 mm M27 密排节距 + 14 枚铰接磷化钢桥**，`230,241` 顶点 / `356,675` 三角面；同步更新 `LMG201BeltLayout.h` 与 M249 阻尼 `LMG201BeltDynamics.cpp`）。
   - 新增独立内容包 `/Game/Weapons/LMG201_MW19_R5/`（已加入 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`）：
     - **29 条 60Hz 第一人称 AnimSequence**（`Animations/A_LMG201_MW19_*`：`draw_first`, `idle`, `ads_in`, `aim_idle`, `fire_ads`, `ads_out`, `fire`, `inspect`, `draw`, `holster`, `reload_cloth`, `reload_cloth_empty`, `reload`, `reload_empty`, `reload_drum`, `reload_empty_drum`, `walk_loop`, `jog_loop`, `jog_out`, `sprint_in/loop/out`, `super_sprint_in/loop/out`, `bipod_in`, `bipod_out`, `melee_miss_01`, `melee_hit_01`）。
     - **4 套前握把参考姿**（`Grips/A_LMG201_MW19_grip_{angled,vertical,canted,prism}`）。
     - **48 条 48kHz PCM `FORCE_INLINE` 机械 Foley SoundWave**（`Audio/S_LMG201_MW19_*`，保留原 `/Game/Weapons/LMG201/FireAudio01/S_LMG201_Fire_01..04` 枪声）。
   - 完整 C++ 接线：`UsesMW19LMG201Motion()`、12 轨镜头摇晃（`LMG201MW19Camera.inl`）、3 套供弹（150 发弹链布袋 / 40 发曲面匣 / 75 发大弹鼓）阶段与物理丢匣/击落弹鼓（`M4DrumVisual.cpp` / `WeaponReloadStages.cpp` / `WeaponMagazineDrop.cpp`）、全套 1P/3P 专服隔离音效（`LongGunAudio.{h,cpp}` / `LongGunReloadAudio.cpp` / `FPSPlayerBodyGunEffects.cpp`）、高位战术冲刺（`M4TacticalSprintComponent.cpp`）与归属预加载（`WeaponOwnershipPreloadSubsystem.cpp`）。

2. **其余全部 7 支大弹鼓长枪 R5 大弹鼓换弹覆盖（共 58 条 60Hz AnimSequence + `KnockoutDrum` 精确衔接）**

| 武器 ID | 平台 / 空仓上膛 | 覆盖路径与数量 | 弹鼓半径 / 挂载 | 时长（非空仓 / 空仓） |
| --- | --- | --- | --- | --- |
| `ue_akm` | AK（原装右手拉栓） | `/Game/Weapons/AKM_MW19_R1/AKM/Animations/`（2 条） | `R=6.02 cm` / `socket_001` | `3.000 s` / `4.133 s` |
| `ue_a762` | AK（原装右手拉栓） | `/Game/Weapons/AKM_MW19_R1/A762/Animations/`（2 条） | `R=6.02 cm` / `socket_001` | `3.000 s` / `4.133 s` |
| `ue_saiga12k` | AK（原装右手拉栓，全 6 握把） | `/Game/Weapons/Saiga12K/AKM_R2/{base,angled,vertical,tactical_vertical,canted,prism}/`（12 条） | `R=9.68 cm`（`+3.53 cm` 径向贴形）/ `socket_001` | `3.000 s` / `4.133 s` |
| `ue_m4a1` | AR（C2 拼接原装左手拍空仓挂机） | `/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/`（2 条） | `R=6.02 cm` / `inv_bind_mag` | `3.000 s` / `3.583 s` |
| `ue_hk416` | AR（C2 拼接原装左手拍空仓挂机） | `/Game/Weapons/M4A1_MW19_R8/HK416/Animations/`（2 条） | `R=6.02 cm` / `inv_bind_mag` | `3.000 s` / `3.583 s` |
| `ue_qbz191` | AR/QBZ（C2 拼接原装左手拍空仓挂机） | `/Game/Weapons/M4A1_MW19_R8/QBZ191/Animations/`（2 条） | `R=6.02 cm` / `socket_001` | `3.000 s` / `3.583 s` |
| `ue_m16a2` | AR（C2 拼接原装左手拍空仓挂机，全 18 套 `OT/DV/AO × 6 grips`） | `/Game/Weapons/M16A2/MW19_R1/<body_grip>/`（36 条） | `R=6.02 cm` / `inv_bind_mag` | `3.000 s` / `3.583 s` |

- **刻意保留不动项**：`ue_g18`（`g18_drum_50`）为手枪握把内插式 50 发弹鼓，与长枪双手底仓击落换鼓机械不兼容，完整保留原有手枪单/双持换鼓动作。

3. **2026-12-22 PIE 实测 4 项专项精修（Game R1b）**
   - **① 原厂 40 发曲面匣与聚合物弹匣换弹双匣衔接**：从 `LMG201_Wave2_Master.blend` 导出 V4 4K PBR 静态网 `/Game/Weapons/LMG201_MW19_R5/Meshes/SM_LMG201_Mag40_R5`（Non-Nanite 3 LOD、`arm_err=0.0000 cm`、`M_LMG201_Magazine` 槽位）；修复 `convert_tracks.py` 战术换弹 `f148..f180` `-94.5 cm` 离屏瞬移缺陷并精算 3 套零误差 `hand_l` 变换（`TacticalNewMag` / `TacticalOldMag` / `EmptyNewMag`）；在 `M4DrumVisual.cpp` 接入 QJB-201 原厂 40 发与聚合物标准/加长弹匣双匣 L-Swap（`f28..45` 新匣举升 + `f46..124` 旧匣拔出归袋、无地面误丢、透明弹窗实时区分满弹与余弹）及空仓击落（`f28..42` 新匣击落 + `f42->43` 物理飞出 + `0.000 mm` 接管），同步更新 `WeaponMagazineDrop.cpp` 与预加载路径。
   - **② 开火中腰射 ↔ ADS 切换防闪动**：将 `/Game/Weapons/LMG201_MW19_R5/` 纳入 `FPSGunplayAnimInstance.cpp` 的 `bMW19Rifle` 与 `bLoopAimClip`（启用握把空间混合、`bMW19RapidFire` 连发免残影与 `EGripApproachMode::MW19Action/Inspect`）；将 `LongGunCalibration.inl` 中 `ue_lmg201` 由旧版 `EFill::Reference` 升级为基于实测 60Hz `fire` / `fire_ads` 轨道的 `EFill::Native` 校准曲线（`43` / `55` 关键帧）。
   - **③ 共振握把动作衔接零直指乱入**：`FPSGAMECharacterActionPose.cpp` `GripRouted` 为 `UsesMW19LMG201Motion()` 放行 `InspectAnimation`（避免检视首尾退回裸护木导致 `Deviation=8.8 cm` 卡死在 `Route1[5..6]` 直指姿）；在 `ResonanceWindows.inl` Route 1 补齐全部 **25 条 `A_LMG201_MW19_*`** 精确离手/回握窗口并重算 `WindowOffsets`（Python 仿真全部 20 条动作/冲刺 `bad_seated=0`）。
   - **④ 拉栓动作枪手协同自然化**：重构 `charge_rack.py`，将用户认可的 MW19 `AKM R1 reload_empty_drum.npz` 完整 **86 帧 60Hz 拉栓序列**（预备侧倾抬枪 + 弹簧阻力沉枪 + 67ms 4 帧枪机猛撞回位 + 标志性向后外侧甩手脱离 + 镜头重量联动 + 双手扶枪过冲回位）按机枪特性分层迁移至 `draw_first` / `reload_cloth_empty` / `reload_empty` / `reload_empty_drum`，并加入自然右肩前伸与二段解算限腕（拉动期指钩贴合 `82°` 展开拉机柄 `0.000 mm` 零滑脱）。
   - **验证**：`SM_LMG201_Mag40_R5` + 5 条更新动画无头入库零报错（回读误差 `≤0.0314° / 0.00007 cm`），`FPSGAMEEditor` 编译 `BUILD_EXIT=0`，UE 5.8 D3D12 8 面板无遮挡实拍验收板 `UE58_D3D12_QA_Plate3_QJB201_4Fixes.png` 目检通过。

4. **2026-12-22 PIE 实测 3 项专项精修（Game R1c：大弹鼓防消失 + 左上臂稳定性 + 右侧机匣抛壳窗/钢枪机/拉机柄精雕与首次装备对齐）**
   - **① 大弹鼓防瞬间消失**：`convert_tracks.py` 锁紧 `reload_drum` 与 `reload_empty_drum` `f108..end` 挂点贴合 `body[108:]`，根治空仓换鼓尾段 `f215..f248` `-102.2 cm` 离屏瞬移消失；`M4DrumVisual.cpp` 为 QJB-201 `LMG201LargeDrum` 补齐 `FirstPersonPrimitiveType` / `bOnlyOwnerSee` / `bOwnerNoSee` / `BoundsScale(5.0f)` 与 `UpdateDrumState` 逐帧同步，根治 1P 近裁剪剔除与投影跳变。
   - **② 大弹鼓换弹（普通 & 空仓）左上臂零扭曲/零入镜（同步覆盖全部 7 支大弹鼓长枪）**：修复 `charge_rack.py` `solve_arm_from_wrist` 锁骨增量旋转（`clavicle_l` 跳变 **`63.9° → 0.60°/1.00°`**）与 `keep_left_on_hg` 相机空间肩锚定；`mag_drum_grasp.py` 对 `reload_drum` / `reload_empty_drum` 启用相机空间稳态肩锁与肘部下外安全走廊，消除 `upperarm_l` 下坠 `-49.6 cm`、内收 `-7.1 cm` 及 `f140..f170` 向上顶入 1P 镜头的异常；同步重导其余 7 支大弹鼓长枪全 58 条动画（`worst_arm_len_err=0.00098%`、`worst_seam=0.00000 cm`）。
   - **③ 右侧机匣抛壳窗/钢枪机/130 mm 拉机槽/CNC 6 槽防滑折叠拉机柄重构 + `draw_first` 与全 4 段拉栓精准对齐**：新建 `upgrade_right_charging_handle.py`（改前母本备份 `LMG201_Wave2_Master_preHandle.blend`）——删除旧版误置埋墙块、在 `SK_LMG201_Cover10` 右侧实雕真 3D 开口抛壳窗（内腔+暗钢枪膛尾座+偏转挡壳块+防尘盖铰链销）与 `WPN_bolt` 亮钢往复枪机框（`304` 顶点，内退至 `X≤2.07 cm < 后机匣外壁 2.17 cm` 确保全行程 `-9.6 cm` 零穿透）、雕刻 `130 mm` 开放式拉机槽（内置亮钢导杆 + 5 枚内六角螺钉），并于精确静姿坐标（`hinge=(+3.55,+18.40,+1.42) cm`，与 `convert_tracks.py` 移除旧偏移后的 `L_ref` 零误差一致）重塑 `WPN_ChargingHandle` 滑块双耳铰链+不锈钢销与 `WPN_BoltCatch` 镂空 CNC 折叠臂+外凸 `15 mm` 6 槽防滑指钩旋钮（保持 17 材质槽 / 4 LOD / 191 骨零增槽）；在 `charge_rack.py` 新增 `lock_right_grip_after=0.36` 消除 `draw_first` `f75..f96` FiNN 幽灵手 `+22 cm` 飞天跳变并增加右臂下外肘走廊消除 4 段拉栓单帧翻肘（`upperR 178°→12°..25°`），实测全 4 段拉栓指钩贴合 6 槽旋钮误差 **`0.004–0.006 mm`**。
   - **验证**：`SK_LMG201_Cover10`（17 槽 4-LOD）+ 29 条 QJB-201 动画 + 4 握把 + 58 条步枪大弹鼓动画无头入库零错（最大回读误差 `0.0328° / 0.00013 cm`），`FPSGAMEEditor` 编译 `BUILD_EXIT=0`，UE 5.8 D3D12 8 面板验收板 `UE58_D3D12_QA_Plate4_QJB201_DrumArmHandle.png` 逐格目检通过（`runtime_tested=false`）。

5. **2026-12-22 QJB-201 大弹鼓升级替换为最新 `DrumV2_MW19` 双套 4K PBR 并清理旧资产（Game R1d，零 C++ 改动 / `+0.0 MB` 显存 / 释放 `31.56 MB` 旧包）**
   - **替换**：通过 `export_lmg201_drum_v2.py` 从最新 `DrumV2_MW19_Master.blend`（`57,972` 面闭环母本，后置烟熏玻璃余弹窗可见螺旋黄铜弹）精确适配 QJB-201 `WPN_SOCKET_Magazine`（`12.04 × 8.47 × 17.94 cm`、钢供弹塔 `2.89 × 6.91 cm` 零缝入仓且距扳机护圈 `+11.72 mm`、距右侧新开抛壳窗底缘 `+6.97 mm` 零穿出、底部与 R5 左手托握中心误差 `0.06 mm / 0.4 mm`）；经 `replace_lmg201_drum_v2_ue.py` 原位替换 `/Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum`（Non-Nanite、4 级 LOD `81,026 → 5,337` verts、3 凸包碰撞，直连复用 `/Game/Weapons/M4A1_MW19_R8/DrumV2/` 3 套共享 4K 干/湿/玻璃材质，`+0.0 MB` 额外贴图显存）。
   - **删除旧资产**（改前全部 10 份原件已 SHA-256 归档备份至 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1\Before_DrumV2\` 含 `restore_old_drum.ps1`）：已彻底删除旧 QJB-201 专属大弹鼓材质与 3 张 4K 贴图（`M_LMG201_V3_LargeDrum`、`T_LMG201_V3_LargeDrum_{BaseColor,NormalDX,ORM}_4K`）及废弃旧模型 `SM_D47_389c567d6d` 并清理空目录 `DrumJoint47/Parts`（净释放 `31.56 MB`）；4 个仍被全局天气湿润数据表（`DA_WeaponWetIndex` / `DA_WeatherPresentation` / `DA_LMG201_AttachmentWetMaterials`）引用的 `10 KB` 旧材质标签保留以防断链。
   - **验证**：独立新进程 UE 5.8 冷重载校验 `COLD_VERIFY_DRUMV2_OK`（3 共享材质 / 4 LOD / Non-Nanite）与 D3D12 SM6 6 视角实拍验收板 `UE58_D3D12_QA_Plate5_QJB201_DrumV2.png`（左右弹匣井接缝、抛壳窗净距、后置玻璃弹窗、全身侧影、非空仓托握与空仓双鼓击落）逐格目检全通（`runtime_tested=false`）。

## 2. 工具链与重跑顺序

1. `probe_ue_all.py`：在 UE 5.8 无头读取全部 8 支大弹鼓长枪骨架/参考姿/挂点及现有待机与空仓换弹轨道。
2. `upgrade_sk_lmg201_belt.py`：在 Blender 5.1 将 11.35mm M27 弹链与 14 枚铰接钢桥合并入 Wave 1 V7 `SK_LMG201_Cover10` 并导出 `SK_LMG201_Cover10_Wave2.fbx` 与 `belt_layout_wave2.json`。
3. `convert_tracks.py`：输出 QJB-201 全 29 条 60Hz 动画轨道、4 前握把参考姿及 `LMG201MW19Camera.inl`。
4. `extract_audio.py`：从本地 GMA 提取/重采样 48 条 48kHz PCM Foley WAV 并生成 `LMG201MW19Assets.h`。
5. `retarget_drum_all_rifles.py`：将审核定稿的 R5 贴形托握（非空仓）与零扭腕重心击落（空仓）精确重定向至其余 7 支大弹鼓长枪（全部 58 条 60Hz 轨道，含 `Saiga-12K` `R=9.68 cm` 径向补偿与 AR/QBZ C2 五次方拍挂机平滑拼接，并求解逐枪 `f45` 零误差 `KnockoutDrumRelativeTransform`）。
6. `import_to_ue.py`：自动完成改前 59 个覆盖 `.uasset` 的 SHA-256 备份，再批量导入并保存全部 **140 个资产**（`1 SK + 48 SoundWaves + 29 LMG201 Anims + 4 Grips + 58 Rifle Drum Anims`），逐条回读验证最大误差 **`0.0328°` / `0.00013 cm`**。
7. `render_ue_qa.py` + `compose_ue_qa_plates.py`：在 UE 5.8 `-AllowCommandletRendering -RenderOffscreen -d3d12` 实拍 24 帧并拼合双验收板。

## 3. 备份与一键回退

- 全部 59 个被覆盖 `.uasset`（`SK_LMG201_Cover10` + 58 条步枪/霰弹大弹鼓 AnimSequence）的改前原件、SHA-256 清单与一键还原脚本位于：
  - `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1\Before\backup_manifest.json`
  - `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1\Before\restore_before.ps1`
- 回退方法：执行 `powershell -ExecutionPolicy Bypass -File F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1\Before\restore_before.ps1`，并按需回滚对应 C++ 源码提交及删除 `/Game/Weapons/LMG201_MW19_R5/` 即可完整恢复。
