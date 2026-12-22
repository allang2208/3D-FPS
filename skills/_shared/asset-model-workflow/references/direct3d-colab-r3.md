# Direct3D-V3 1.1 图生 3D · Colab R3

用于 FPSGAME 的自然岩石等不规则独立物件。先查工程制作目录与功能索引中的「图生 3D 工坊」，按 WORKFLOW 第 4.1 节确定独立批次目录。下文路径均相对当前含 FPSGAME.uproject 的工程根，正式资产使用 /Game 包名。

## 明确本次交付边界

- 先出图、挑选、看五款，交付按字母命名的独立三视图。只生成二维参考，不提交 GPU，不替换已选母版。记录原始提示词、参考和候选编号。
- 要求生成模型时，先冻结选中图。按要求决定单图或多图，保留种子、原始图、视角映射及任务回执。只在明确要求时渲染、测试或接入游戏。
- 已经开着的 Colab 工坊通过现有 Windows 客户端和个人 Drive 使用，不操作浏览器，不启用 Computer Use。不要重复申请已有权限。不要输出或转存 HF_TOKEN、个人认证缓存和临时通道凭据。

## 参考图

用 imagegen 生成一款一张的横向三视图，正面、侧面、背面依次横排。相同实体、姿态、基线、尺度和光照。各视图分离，四周留白，纯净浅灰背景，无文字、植被、附属物或强投影。保持裂缝、棱线和石英脉的对应关系。系列变体共用参考材质，改变岩块长宽高比例、断口方向、重心和风化方式。不要只换贴图或把镜像当背面。

分别按本批视图间隙无损裁取独立输入。不要等分三份，不要把整张排版当单图。front 是主图。相机在 +Z，画面向上为 +Y。back 为 −Z。侧视图里正面在画面右边用 right（相机在 −X），在左边用 left（+X）。top 正面朝下，bottom 正面朝上。遇到方向不明，先看同一处裂缝和遮挡，不能凭文件名猜。每个附加视角只传一次，2 至 6 张共同精修同一模型。

## 提交与恢复

入口为 Tools/Direct3DPipeline/README.md。使用已配置的 Python 3.11 和项目 Drive 客户端。从工程根在 PowerShell 运行，传入真实的 $pythonExe、$refs 和本批 $out。单图或多图只选一条生成命令。

```powershell
$client = Join-Path (Get-Location) 'Tools/Direct3DPipeline/colab_direct3d_client.py'
& $pythonExe -B $client health
# 三视图，示例侧面为 right
& $pythonExe -B $client generate --front "$refs/front.png" --right "$refs/right.png" --back "$refs/back.png" --resolution 1536 --faces 90000 --steps 15 --seed 2026 --background auto --drive --out $out
# 单图
& $pythonExe -B $client generate --image "$refs/front.png" --resolution 1536 --faces 90000 --steps 15 --seed 2026 --background auto --drive --out $out
# 已有任务只取回，不再 generate
& $pythonExe -B $client fetch $jobId --drive --out $out
```

1. 多视图须由 R3 或更新的兼容进程接收，health 中检查 worker 和 extra_views。离线可加 --queue，保留任务号。R2 不识别 mv_。发布到 Drive 不会热换运行进程。需要重载时由用户停旧第 4 步，保留 GPU，刷新原链接后全部运行。客户端排队时无需勾选 UPLOAD_ON_START。
2. 默认由 VecShape 用正面生成粗模，附加视角经 visualbruno 扩展在各精修阶段融合。无需混元或独立 ComfyUI 服务。可用 --mesh 传已对齐的 OBJ、PLY、GLB 替代粗模。遮挡和比例仍受粗模影响。混合背景选 auto，全部确有透明通道才用 alpha。
3. 本工坊的 1536 档要求至少 36 GiB 显存，优先现有 A100 或 H100；**Colab L4（22.5 GiB）实测可零 OOM 稳定跑 `--resolution 1024 --faces 90000 --steps 15 --max-tokens 80000`**（峰值显存 `12.6–13.7 GiB`，单件 `~11–13 min`，适合路缘/庭院装饰摆件），批量提交脚本应内置 Drive 429 冷却退避与 `1024→512` OOM 兜底。单图 `mesh_`，多图 `mv_`。Drive 限流时按原编号续取。失败先读该任务错误再处置。没有选中版本时勿启动下一轮。
4. 保留 shape.glb、coarse.glb、cutout.png、job.json。交付按回执实际分辨率、最终面数和 views 报告，patch_weights 是各阶段视角权重，不能当还原率。coarse.glb 是中间件，不按其面数交付。几何输出不自带 PBR。

## Blender 与 UE

- **复合材质程序化 4K PBR 与 UE5 微细节/碰撞门禁（2026-12-22 蒸汽工坊 Batch 3 沉淀）**：对单壳复合装饰物（如木桶+铁箍+铜阀、斜放木箱+金属工具+麻绳）做程序化 4K PBR 烘焙时，先在 Blender 按实测边界去旋对齐主轴，再以实测几何坐标/曲率/法线分层遮罩防止铁件晕染木纹或漏色；进入 UE 5.8 后，Triplanar 微细节叠加必须选用**各向同性颗粒材质**（严禁把方向性木拼板贴图三向投影到金属/石材上造成鬼影），同时将非可行走高面摆件（`30k–90k` tris）由 `CTF_USE_COMPLEX_AS_SIMPLE` 收敛为 4-hull 紧凑简单凸包 + `CTF_USE_DEFAULT`，避免 Chaos 复杂物理三角形膨胀。

- 复用制作索引的 GraniteMV_20261219 实例。原始模型不覆盖，Blender 合并重合顶点、修局部破口与法线。用户要求 10 万面以内时初始目标 90,000 三角面，最后按单个交付网格的实际三角面数计。尺寸无参照时注明展示尺度。对比时等宽、同机位、同光照，灰模与材质分开，注明不同主图造成的差异。
- 可编辑花岗岩母版位于制作源 Environment/GraniteMV_20261219/Granite_MV_1536.blend。Recipe 是该岩石专用配方，含任务断言和文件名。新批次按实际视角与模型设置参数，勿照搬历史作业号。材质用程序化花岗岩、长石、云母、石英脉。入库前展 UV，烘焙 sRGB 基色、DirectX 绿色通道法线和线性粗糙度。
- 纯石块接入查 Tools/Production/GraniteHarvest/README.md。保留 SM_LS_Rock_0*A_Stone 的旧路径和单材质槽，保留触地锚点、地下延伸、简单碰撞和 LOD，注意暴露高 98 cm 或水平宽 165 cm 会改变采集产量。不能把外观更新扩散到含矿岩、掉落物或共用母版。使用隔离 UE 命令行宿主导入。只替换明确的文件，按工程规则记录旧版、发布版、哈希和可恢复的 trash 位置。
- 工坊源码固定版本见 Tools/Direct3DPipeline/protocol.py、bootstrap.py、vendor/README.md。改动后按 README 构建和发布自包含笔记本。R3 案例为 mv_20261219_114035_526ff3008313，A100 上三视图 1536，回传 90,000，Blender 89,324 三角面。历史耗时和 GPU 状态只作参考。

## 可采集岩石的导入交接

- 由单张合图制作多视图时，先确认正、侧、背的朝向一致并分别裁出。保留原始参考、作业参数和最终可编辑模型。候选选择与正式入库分开记录。
- 同包替换时同步缩放可见模型、UCX、地下延伸和用于场景生成的标准宽度，检查归一化或净空限制是否抵消放大。生命与产量使用暴露尺寸，排除人为增加的地下底座。共享水岸网格按最终实例尺寸筛选，保留小型装饰。
- 对高面数不透明静态岩石优先评估 Nanite，保留简单凸包与非 Nanite 回退。透明灯罩、动态碎片及建造预览分别评估，预览可在组件限制最低 LOD，切换网格时恢复默认。回读材质实际混合模式、凸包、分级、包围盒和发布包散列。Nanite 的常规网格三角面读数可能是回退数据，不能换算实际帧率。
- 当前工程花岗岩重导入口为 Tools/Production/RiverHarvest/import_granite.py，回读及隔离制作入口为 Tools/Production/DefenseHarvestCloseout。历史规格为 1.25 倍等比尺寸、地下 45 厘米、四级 LOD。按新任务的实际尺寸重新确定参数。
