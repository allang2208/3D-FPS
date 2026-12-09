# 子章节二：UE 5.8 无头导入、SM6 材质、模块挂接与联机审计

本参考页定义「CAD 贴面珠宝浮雕工艺」（V5）在 UE 5.8 侧的无头 FBX 导入、3 槽 SM6 Substrate 材质、模块化武器配置、`1P/3P/远端客机` 同步及无头 Audit Commandlet 门禁；Blender 端几何构建见 [cad-geometry-and-ao-baking.md](cad-geometry-and-ao-baking.md)。

---

## 1. UE 5.8 经典 FBX 无头导入参数

1. **强制切换经典 FBX 管道**（确保 `VertexColor` 与平滑组切线完整保留）：
   ```python
   u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
   ```
   使用 `u.FbxFactory()` + `u.FbxImportUI()`：
   - `import_mesh = True`，`import_as_skeletal = False`，`import_materials = False`，`import_textures = False`
   - `static_mesh_import_data.combine_meshes = True`
   - `static_mesh_import_data.convert_scene = True`，`convert_scene_unit = True`
   - **`static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE`**
   - **`static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS`**
   - `static_mesh_import_data.auto_generate_collision = False`，`generate_lightmap_u_vs = False`
2. **网格后处理、Nanite 决策与 3 级 LOD**：
   - 因浮雕为附着于武器刀身的高密度贴合饰件（含高精顶点色法线拆分及挂骨随动展示），**强制 `nanite_settings.enabled = False` 并移除碰撞体**（`SM_SUB.remove_collisions(mesh)`）。
   - 通过 `u.get_editor_subsystem(u.StaticMeshEditorSubsystem)` 生成 **3 级 LOD**（`percent_triangles = (1.0, 0.45, 0.18)`，`screen_size = (1.0, 0.25, 0.08)`），`LOD0` 保留导入法线/切线（`recompute_normals=False, recompute_tangents=False`），开启 `use_mikk_t_space` 与高精度切线/UV。
   - 按索引 `0..2` 与 `material_slot_name` 显式绑定 3 套 SM6 材质，写入资产 Metadata Tag（如 `RuneRevision = CrystalDaggerAstralEclipse_CADReliefV5`）并输出 JSON 回执（`relief3d_import_receipt.json`）。

---

## 2. 3 套共享 SM6 Substrate `VertexColor` 材质契约

3 套材质位于独立包目录（如 `/Game/Weapons/.../Relief3D/Materials/`），**严禁污染现有通用 POM 母版**：

1. **节点连线硬规则**：
   - 读取 `u.MaterialExpressionVertexColor`：`RGB` 使用 `""` 引脚接入 Custom HLSL 的 `VC`（`float3`）；`Alpha` 通过 `connect_material_expressions(vc, "Alpha", ...)`（失败回退 `"A"`）接入 `VCA`（`float1`）。
   - **同时连接 Substrate 与经典材质属性端口**（参考 `import_astral_relief_v5_ue5.py`）：
     `MaterialExpressionSubstrateShadingModels(MSM_DEFAULT_LIT)` 连接 `BaseColor / Roughness / Metallic / Normal / Emissive Color`，再调用 `MaterialEditingLibrary.connect_material_property` 连接 `MP_BASE_COLOR / MP_ROUGHNESS / MP_METALLIC / MP_NORMAL / MP_EMISSIVE_COLOR / MP_AMBIENT_OCCLUSION / MP_FRONT_MATERIAL`。
   - 调用 `MaterialEditingLibrary.recompile_material(mat)` 断言零编译错误后再保存。
2. **三槽着色规范（与 Blender Cycles 1:1 对齐）**：
   - `M_AstralRelief_Platinum`：`p = saturate(VC.r)` 驱动三段铂银做旧渐变（`(0.055,0.065,0.105)` → `(0.42,0.45,0.53)` → `(0.89,0.92,0.97)`），`Roughness = lerp(0.40, 0.18, p)`，`Metallic = 0.92`，`AO = lerp(0.32, 1.0, saturate(VC.g))`。
   - `M_AstralRelief_IndigoEnamel`：`VC.b` 在靛青釉盆（`Metallic=0.10, Rough=0.54`）与外圈暖石咬合斜坡（`Metallic=0.00, Rough=0.65`）间混合，`VC.g` 驱动 `AO`。
   - `M_AstralRelief_StarGem`：`BaseColor = VC.rgb`，`Metallic = 0.0`，`Roughness = 0.04`，`Emissive = VC.rgb * saturate(VCA) * GlowStrength * (1.0 + 0.12 * sin(Time * PulseSpeed))`。

---

## 3. 模块化武器目录（`*-modules.json`）挂接规则

以 `Content/ColdSteelData/crystal-dagger-modules.json` 为标准样板：

1. 将浮雕所在逻辑槽位（如 `"blade_2"`）加入顶层 `"module_slots"` 数组（例：`["blade_1", "grip", "pommel", "lanyard", "blade_2"]`）。
2. 该槽位下仅覆盖材质纹理的选项（如 `"factory"` 及通用 POM 符文）**必须显式设置 `"hidden": true`**，使 `ModularSwordVisual` 既保留原有的 `surface_materials` POM 替换链，又不挂载多余子网格。
3. 3D 浮雕条目配置：
   - **移除 `"surface_materials"`**：使宿主底刃（`blade_1`）保持干净原厂材质（如 `M_CrystalDagger`），杜绝「3D 实模 + 底层 POM 符文重影」。
   - 配置 `"mesh"`（回退 `Factory`）、`"mesh_by_blade"`（精确映射所有 6 款变体 StaticMesh）、`"location_cm": [0,0,0]`、`"rotation_deg": [0,0,0]`、`"scale": [1,1,1]`、`"material_slot_names"` 与 `"materials"`（3 槽对应 3 套 `M_AstralRelief_*`）。
4. 挂接后由 `ColdSteelModularSword::DescribeGeometry` 与 `Apply` 统一驱动 **1P 视图、3P/远端同步装备、以及工匠台 3D 预览**，零额外 UI 预览胶水代码。

---

## 4. C++ 1P / 3P / 远端客机同步红线

若符文/饰件带有依赖识别组件材质或网格的附加特效（如刀身游离星屑、斩击裂隙材质路由），必须检查并落实以下三点：

1. **宿主与子附件兼容识别（防 ISM 自触发陷阱）**：
   - 判定函数（如 `AstralEclipseRune::HasAstralMaterial(const UStaticMeshComponent* Blade)`）须同时检查宿主 `Blade` 及其 `GetAttachChildren()` 中子 `UStaticMeshComponent` 的 `GetStaticMesh()->GetPathName()`（使用显式类型 `const UStaticMesh*`，因 UE 5.8 `GetStaticMesh()` 返回 `TObjectPtr<UStaticMesh>`，不能用 `const auto*` 推导）和各材质路径。
   - **关键红线**：`UInstancedStaticMeshComponent` 继承自 `UStaticMeshComponent`，遍历 `GetAttachChildren()` 时**必须跳过特效自身 Tag**（如 `Child->ComponentHasTag(EffectTag)`），否则卸载 3D 符文时残留的粒子 ISM 会导致下一帧误判仍装备该符文。
2. **3P 与远端客机挂载顺序**：
   - 在 `FPSPlayerBodyWeaponAssembly.cpp`（`RebuildWeapons`）中，**`AstralEclipseRune::RefreshBladeMotes(Part)` 必须放在 `for (const auto& Attachment : Definition.Parts)` 子附件循环完成并 `RegisterComponent()` 之后调用**，确保 3P 本机与远端玩家都能在刚装配完就立即识别 `blade_2` 子网格并挂出星屑/刀光。
   - 对专用服（`NM_DedicatedServer`），所有粒子与纯视觉生成逻辑必须直接 `return` 拦截。
3. **非符文预览排除**：
   - 在 `ModularSwordVisual.cpp` 的 `Apply` 槽位循环中增加 `if (!IncludeRune && Slot == ColdSteelFrostRunes::Slot(Item.Definition)) continue;`，确保关闭符文展示时干净跳过 `blade_2` 3D 附件。

---

## 5. 编译、无头审计与索引登记纪律

1. **编译目标纪律**：按 `D:/FPS3D/AGENTS.md` 日常开发只编译 **`FPSGAMEEditor Win64 Development`**（禁止自行构建独立 Game EXE 或打包）。
2. **无头审计扩展**：Audit Commandlet（如 `AstralEclipseAuditCommandlet.cpp`）必须包含：
   - 全部 `Relief3D` StaticMesh 存在、`Nanite == False`、`AggGeom.GetElementCount() == 0`、`StaticMaterials == 3`、`LODs == 3`；
   - 全部 SM6 `Relief3D` 材质可加载；
   - `ColdSteelModularSword::DescribeGeometry` 遍历全刀身变体均返回精确对应的 `blade_2` 3D 网格与干净 `blade_1` 原厂材质，且原厂无符文 / 通用 POM 符文不生成 `blade_2` 子网格；
   - 确认命令件输出 JSON `failures == 0`（`-Output=...`）。
3. **索引与真实边界交付**：交付时更新 `Docs/Production/README.md` 对应条目，附上制作/导入回执、审片看板、Audit 结果与**如实标明未实机 PIE/多人验证（`runtime_tested=false`）**。
