# 树篱迷宫 V35 · 月光骸骨庭院近景石作和灯具

2026-12-15　[制作索引](../../../../Docs/Production/README.md) · [V34 室内色阶](../PlanA34/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/) · [正式发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/published.json)

## 三件资产

- **凉亭**　从 [V32 提取数据](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA32/Pavilion.npz) 沿用原组合 GLB 的上部尖拱、穹顶、屋面和尖饰，保留该部分的贴图坐标和法线。新砌两级八角石阶，使用独立倒角踏步、错缝台面石板和收边。束柱采用分段石鼓、附柱、柱脚、卷叶柱头和少量攀枝。吊灯改用八面雾玻璃、细格栅、金属帽与坠饰，灯底约 267 cm，石台顶约 54 cm。沿用四面入口、原点和摆位。网格 `SM_HM_A35_MoonPavilion` 输出 128,563 个三角面，使用 Nanite 和完整比例回退网格，沿用复杂碰撞。没有覆盖 V32 的原件或使用版。
- **火盆**　`SM_HM_A35_CryptBrazier` 含石座、锻铁支撑、连接卷饰、铆钉、内衬、炉箍和独立焦木。用分块炭和热缝分开发光，保留暗炭壳及灰烬，炉底有较慢的暖色脉动。导出三级三角面数为 28,878 / 14,770 / 3,728。保留盒形碰撞。火盆实例名仍为 HISM_OssuaryCryptBrazier，沿用原落叶采样。
- **五臂落地烛台**　`SM_HM_A35_CourtCandelabrum` 含铸铁三足、箍环、绞饰、卷臂、接蜡盘、不同燃烧高度的蜡烛、凹口、蜡滴、焦芯和弯曲火苗。沿用 V34 地面烛盘的蜡与火焰材质，未改地面烛盘。导出三级三角面数为 38,548 / 20,436 / 3,782。无碰撞，没有逐支增加灯或 Actor。
- [石材](carving.ush) 和[锻铁](ironwork.ush) 通过 [surface.ush](surface.ush) 使用项目已有的 Normandy 石材与锈蚀金属贴图，UV0 按实际尺寸映射，UV1 区分材质区域、磨边与积垢。建筑保留低饱和暖灰，灯玻璃保留青色，铜边和炭缝提供小面积暖色。台阶的砖缝与缺角来自几何。无大面积叠加砖缝贴图，未改变地面 v3.2 或全局曝光。

## 生成与版本

[配置入口](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 保留 `ossuary_pavilion`、`ossuary_crypt_brazier`、`ossuary_candelabra` 三个原有键。各随机种子都按原有房间分布读取新资产，不改变迷宫拓扑、落点、道路、草圃、其他房间独立的石瓮或已认可水体。新增 `secret_crypt_brazier` 和 `secret_candelabra` 指向既有暗道陈设。

[生成器源码](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在庭院四个火盆中心复用既有 NS_CampfireTorchFire，按火盆尺寸收至 0.68 倍，原有光源调至炭床上方。使用现有客户端可见性、距离休眠和回收逻辑。暗道单独读取原版火盆和落地烛台。仅旧模块运行时三件新模型及材质可由旧键读取，暗道共用新摆件，额外 Niagara 火焰与暗道分离须由新编译模块生效。

## 文件与恢复

- [stage.py](stage.py) 在 `Work/HedgeMazeCamp/A35Stage` 建立独立工作副本。用 Blender 5.1 后台运行 [build.py](build.py)，调用 [网格工具](craft.py)、[凉亭](pavilion.py) 和[金属器](metalwork.py)。[MoonCourt35.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/MoonCourt35.blend)、FBX 与 [kit.json](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/kit.json) 在 F 盘制作源。旧版本与原始 Meshy GLB 保留。
- 隔离 UE 5.8 commandlet 运行 [author.py](author.py)，[材质槽回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/slots.json) 与[生成目录回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/bindings.json) 保存于本批次。运行 [stage_catalog.py](stage_catalog.py) 与 [publish.py](publish.py) 接入正式工程。D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。三个静态网格在 `/Game/Dungeons/HedgeMaze/PlanA35/Meshes`，两份新材质在 `/Game/Dungeons/HedgeMaze/PlanA35/Materials`。
- 恢复 V34 可用[发布前原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Before/)按对应路径合并还原生成配置及本轮生成器源码，保留其他并行改动，再编译 FPSGAMEEditor。新增资源可保留。本次仅做离屏拍摄与挂接检查，未运行 PIE，NAS 待备份。

## 同机位近景与接入收尾

[六组拖动对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA35/index.html) · [新图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA35/Plate/) · [原图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA35/Before/) · [编辑器构建](D:/FPS3D/FPSGAME/Saved/BuildEditor/build-20261215-233854.log) · [生成器编译及模块版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/review_inputs.json)

- 首轮生成器编译及链接已完成，本轮 FPSGAMEEditor 再次构建成功。拍摄副本使用[构建后的 DLL](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Closeup/module.json)。固定种子 73109，T1 的光源设定沿用 V34 室内参照。新旧使用同一相机、日光预览、曝光和渲染尺寸。原始玩家截图未提供镜头变换，三张主图按参考画面复位。此为 UE 5.8 D3D12 离屏场景截图，不含角色和 HUD，没有运行 PIE。
- 首拍时 Niagara 尚未完成编译。[拍摄脚本](capture.py) 延迟预热，再读取并推进实际生成器挂接的系统。最终[场景读数](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA35/Plate/mounted.json) 包含一座凉亭、四只火盆、四座五臂烛台。四处火焰在炭床上方 108 cm 标高，灯位 149 cm，均以火盆脚下为零。暗道十二只火盆、两座烛台独立沿用原版。编辑器预览显式唤醒休眠组件，未测试玩家走近时的休眠切换或其他种子。最终对照在显存空闲后复拍，新旧使用同一套纹理常驻和定时预热设置。
- 根据日光近景补上沿炉箍的两圈碎炭，降低炉衬亮度。藤根沿柱脚分叉落到石阶。凉亭网格 130,323 三角面，火盆三级 32,718 / 16,750 / 4,112，五臂烛台不变。[近景模型源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/Closeup/) · [近景附加发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Closeup/published.json)。新增包在 `/Game/Dungeons/HedgeMaze/PlanA35/Closeup/`。如仅回退这次近景修整，用 [V35 初版配置](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Closeup/Before/Content/ColdSteelData/hedgemaze_catalog.json) 合并还原凉亭与火盆的两个引用即可。
- 复现脚本依次为 [review_host.py](review_host.py)、[build_closeup.py](build_closeup.py)、[bind_closeup.py](bind_closeup.py)、[closeup.py](closeup.py)、再次运行 bind_closeup.py、[capture.py](capture.py)、[compare.py](compare.py) 和 [publish_closeup.py](publish_closeup.py)。[逐镜头相机一致性与高光统计](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Closeup/comparison.json)。不改城镇、全局灯光、分流房或其他区域的原资产。
