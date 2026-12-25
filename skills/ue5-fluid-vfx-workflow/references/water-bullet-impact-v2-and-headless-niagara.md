# 写实子弹击水特效（WaterImpactV2）与 UE 5.8 无头 Niagara 验收避坑规范

> 适用范围：枪械击中河流 / Clearwater 湖泊 / 喷泉 / 水洼 / 未注册 `SingleLayerWater` 水面的写实水花、涟漪与音频升级，以及 UE 5.8 无头命令列（`-run=pythonscript`）下的 Niagara 仿真与 D3D12 实拍验证。

## 1. 零新增显存（`+0 MB VRAM`）写实五层击水设计
- **纹理与音频零增量复用**：复用已常驻的 `T_RiverSplashPacked`（`1024×2048` BC7 4×32 Mantaflow FLIP 图集）与 `T_Ocean_Foam`（`1024×1024`），击水音频复用 4 条 `FORCE_INLINE` 音效 `/Game/Audio/FreeFootsteps/S_splash{1,2}{,_deep}`（在 `URiverPilotFXSubsystem` 上以 `UPROPERTY() TSoftObjectPtr<USoundBase>` 持有保 Cook，经预分配 4 声道 `UAudioComponent` 显式开启 `bOverrideAttenuation=true / bSpatialize=true / FalloffDistance=4200 cm`，按深浅水自动变调并做 `45 ms` 节流）。
- **光照模式铁律：`TLM_SURFACE` 严禁退回 `TLM_VOLUMETRIC_*`**：
  - 实测在无烘焙 VolumetricLightmap 的 Lumen 户外、超过 50m 的 Translucency Lighting Volume 外围以及 `SceneCapture2D` 离屏抓取中，`TLM_VOLUMETRIC_DIRECTIONAL` / `TLM_VOLUMETRIC_NON_DIRECTIONAL` 会因光照体积为空直接渲染成**纯黑水花/黑环**。
  - 改用 **`TLM_SURFACE`**（`1,154–1,274 PS`，相比原 `TLM_SURFACE_PER_PIXEL_LIGHTING` `1,848–1,876 PS` 仍降低 **32%–38%** 像素指令），可在日光、夜色与洞穴手电筒下获得真实直接照明与镜面高光；全材质启用 `enable_responsive_aa=True` + `TemporalResponsiveness=1.0`。
- **五层视觉防假穿帮细节**：
  1. **完整非空帧映射（`SplashSampleV2.hlsl`）**：将 `Age [0..1]` 经 `pow(Age, 0.82)` 映射至 `0 .. (endFrame - 1.05)`，修复旧版图集在 66% 寿命空帧截断的问题。
  2. **双阶桥接水柱防断层（`WaterGeyser`）**：严禁抬高 `Position.Z` 离开水面；主柱（`138–174 cm`）+ 中段桥接柱（`88–112 cm`）共锚水面 `pivot_y=0.80`，彻底消除 Mantaflow 中段收缩导致的半空悬空缝。
  3. **断裂微液滴聚类（`DropShapeV2.hlsl`）**：主水珠 + 1~2 颗 Rayleigh-Plateau 断裂子液滴 + 透明边缘玻璃高光，用 `pow(seed, 1.6)` 幂律尺寸分布替代均匀大白雨滴。
  4. **延迟撕裂逆光细雾（`SprayMistV2.hlsl`）**：`smoothstep(0.05, 0.22, Age)` 延迟浮现，避免入水首帧糊成圆形白雾团掩盖水柱轮廓。
  5. **脚步零回归 + 5 层水体全隔离 + 炮台联机补全**：`User.Ballistic`（`0` 脚步 vs `1` 枪弹）分流，近景 `30` 精灵 → 中景 `15` → 远景 `7` 自动 LOD + `16 cm / 45 ms` 霰弹合并；`FPSImpactFXSubsystem` 5 层判水（注册水底/Actor类/Tag/`MSM_SingleLayerWater`/命名）严格 0 火花/0 弹孔/0 紫水晶火花，未注册水面回落 `EmitBulletSplashFallback`（`32 cm / 65 ms` 防双生）；客机 `PlayWorldTracer` 复播同步调 `TryBulletCrossing`；Niagara 池（`SplashPool` 16 槽 + `SteamPool` 6 槽）显式关闭 `bVisibleInRayTracing / bAffectDistanceFieldLighting / bAffectDynamicIndirectLighting / bReceivesDecals` 并双守卫 `NM_DedicatedServer || IsRunningDedicatedServer()`。

## 2. UE 5.8 无头命令列（`-run=pythonscript`）Niagara 与贴图三大暗坑
1. **命令列无 `World->FXSystem` 导致所有 Niagara 静默不激活**：`UWorld::CreateFXSystem()` 刻意跳过 Commandlet，使 `fx.is_active()` 恒为 `False` 且 `NiagaraSimCache` 报错 `No valid simulation data`。须在编辑器专用工具库（`URainAssetEditor::EnsureCommandletFXSystem(UWorld*)`）中创建 `World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene)` 并同步 `World->Scene->SetFXSystem(...)`，且以 `-AllowCommandletRendering -d3d12`（非 `-nullrhi`）执行仿真/截图。
2. **保存前必须强制全编 `CompileRain(System, true)`**：非强制编译（`bForce=false`）在新增 `User.*` 暴露参数后可能留下旧脚本缓存，导致冷加载时部分发射器（如 `WaterGeyser`）粒子数为 `0`。作者脚本保存前必须调 `u.RainAssetEditor.compile_rain(s, True)` 并用冷加载 `NiagaraSimCache` 实测各发射器粒子数。
3. **无头首帧 BC7 图集异步加载空帧**：刚 `load_asset` 后大尺寸 BC7 图集可能仍停在 `32×32` 占位 mip 导致 `SceneCapture2D` 首帧粒子透明消失。抓帧前需执行 `r.TextureStreaming 0`、`r.Streaming.FullyLoadUsedTextures 1` 并刷新材质编译队列，断言 `blueprint_get_size_x()` 达到原始分辨率后再拍第 0 帧；多序列共用池切镜时务必 `set_visibility(False)` 并移离视锥防残留帧穿帮。
