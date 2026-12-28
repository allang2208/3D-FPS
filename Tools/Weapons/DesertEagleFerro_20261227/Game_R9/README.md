# 沙漠之鹰 · 霰弹手炮系统 Game R9 收尾记录

2026-12-28。沿用 [R6 优化模型](../Game_R6/README.md)、[R7 手炮暴击](../Game_R7/README.md) 和 [R8 重锤分流](../Game_R8/README.md)。本次修改运行源码与隔离测试，没有重写正式模型、材质、音频、动画、改造表或玩家存档。

[正式网格与动作检查明细](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/MeshReport.md) · [UE 渲染缓冲与包哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/assets.json) · [单持和双持样本](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/sweep_runtime.json) · [源码差异](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/FerroCloseout.patch)

## 本次处理

- 第三人称接收端拿不到发送方的第一人称组件。把瞄具、枪口和战术挂件的三个布尔状态放进一个装备字节。只在装备变更时更新，收到装备即可恢复变形。该装备结构需要客户端和服务器使用相同版本。
- 第三人称换弹补认 `SM_Ferro_ExtMag`，使用实际扩容匣的外形、掉落模型和行程。独立手位根据已装配的扩容匣子件隐藏原厂弹匣，避免专服无渲染数据时两只匣体重叠。
- 服务端扣弹后记录手炮模式、弹种射程、追踪距离和间隔。按上一发的间隔恢复射击预算，切换模式不追溯改变上一发冷却。六颗霰弹共享这组参数，命中时不再为这些参数反复查询枪匠配置。保留原有网络补发预算、逐弹丸独立命中与穿透记录。双持枪口被遮挡的即时命中与普通弹道对齐要害暴击规则。
- 已装备的混合双持按手位预载 Ferro 骨骼网格。左手单持跳过右侧手炮网格。补入重锤第一人称切枪预载，沿用远端每手独立的四声音源池和距离衰减。

## 资产与性能口径

- 正式游戏目录为 `/Game/Weapons/DesertEagle/FerroMKIV_20261228`。高速缓存以外的活动 Content 经工程入口联接至 `F:/FPSGAMEData/Content`。镜具位于 Holographic_20261223 和 PanoramicRedDot_20261220。
- 本次从 UE 加载 21 份网格，其中 5 份骨骼网格含原厂、金色子弹对照，16 份静态网格含两款赤脊握片、镜具、各类战术件、枪口件及弹匣。均关闭 Nanite。骨骼网格保留四级 LOD 和原有骨架，手炮保留 93 / 11 / 11 个形态。可动挂件保留三级 LOD，HX10、RD01 和 FL01 含透明或叠加材质。所有分段的渲染缓冲都有 UV。
- 有效面数按最高精度全部分段统计。手炮主体 175,734，单持含手臂与备匣 219,604，双持两份骨骼网格合计 395,338，未含另挂镜具等。单持的第四级为 25,253 面，双持每手 13,045 面。第一人称隐藏的第三人称投影已有降级路径。新读到的金色子弹单持为 122,575 面，主体为 79,651 面，旧版 262,460 面的比较已经过期。
- 专属目录的 29 张 4K 贴图全部允许流送，11 张 BC7、9 张法线及 9 张通道遮罩。材质的互斥变体按装备选择，磁盘包大小不代表实时显存。第一人称及重锤远端音效分别为立体声和单声道，时长均为 0.94 秒。使用原厂枪声的音效分类设置。
- 84 组静态装配未见配件之间相交或视线与发光轴遮挡。镜具和战术件对枪身无交叉。六款枪口件在安装内圈与衬套保有几何重叠，原版也存在，未把嵌入式接合改成悬空。详见 [相交部位](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/intersections.json)。1137 个姿势样本使用 UE 动画变换及 F 版 FBX，沿用 R2 的镜具和战术件基准。未抽测全部服装、全部视角和混合武器组合。
- 本轮是 NullRHI 逻辑与网格数据检查，不含实际 GPU 帧耗、帧率、声音听感或显存采样。改造件和附魔文案门禁覆盖 19 份目录、992 个选项及 18 份卷轴，零违规。

## 复用和恢复

- 使用当前项目队列的 Build-Editor.ps1 与本目录 run.ps1。通过 Mode 参数选择 assets、authority、wire 或 all，用新的 Run 名保留之前的结果。pose.py 通过 Invoke-UEPython.ps1 运行，geometry.py 在 Blender 后台先读 F 版分件、FBX 和 R2 试装基准，再带 sweep 参数读取本批姿势，最后用 summarize.py 汇总。静态检查结果和网络日志分开保存。
- 制作与验证文件在 `FPS_ART_DATA/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9`，默认根为 `F:/FPSGAMEData`。已退役的独立用户目录原位于工程 Work/DesertEagleFerro_20261227/Game_R9。早期运行记录与检测文件已转存 NAS trash，保留最终结果和本次源码补丁，恢复时只回退相应代码段，避免覆盖并行改动。前两轮联机进程退出后，本次脚本生成的 24 份独立注册表缓存副本共 2,421,211,272 字节同盘移入 `trash/DesertEagleFerro_20261227_Game_R9_NetCache`，见[含哈希的恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/netcache-archive.json)。未删除项目资源，释放 0 字节，未新增 NAS 快照。

## 联机结果与边界

- [隔离的服务端处理器](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3/ammo.json) 127 项通过。其中 21 项手炮专项及 14 项普通沙鹰，其他项目为同入口手枪基线。另有 8 项因弹种目录仅开放一种而不适用，未计作通过。包含六颗分别提交、重复与越界接触、跨手申报拒绝、切枪及切模式后延迟命中、单发暴击加成、伤害倍率、钝击标记、换弹中射击阻止和扩容匣实扣。该批直接调用正式处理器，未经过 UDP。
- 首轮 的通用夹具对右手换弹接触窗口和独立左手姿势作了错误假设。沙鹰原有右手换弹时间轴在 179/180 秒出现弹匣，222/180 秒入位。左手单持用独立左手，非镜像双手支撑。修正测试预期，保留原 0.90 秒样本，按实际时间核对过渡权重并新增 1.10 秒完整接触样本。左手核对独立左手驱动且无右手支撑约束。
- 最终实跑为本机回环 UDP 监听主机、独立客户端及断开后新进程重连，使用临时审计档案与 Entry 地图。主客各设发包延迟 60 ms、丢包率 5%，这是模拟配置。 [主机 13/13](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3/host.json) 为[首次连接 8 项](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3/client.json)与[重连后复跑 5 项](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3/rejoin.json)的总数。右手霰弹、左手手炮，重复左手开火 RPC 后服务器两匣各为 6 发，弹丸预算为 6 和 1。远端三处让位、扩容匣、持枪骨骼、换弹、掉匣及重锤音频引用通过。
- [被测模块记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3/scope.json)。实跑的开火 RPC 为未命中情形。测试场景固定物品和角色姿势，覆盖重新连接后的装备重建，不代表真实存档跨进程恢复。未运行独立专用服务器、真实外网多人对战、实体怪物破韧全流程或声音回放。

## 最终构建

- [FPSGAMEEditor Win64 Development 构建回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/build4.json) 为成功，退出码 0。正式 DLL 比本批修改文件新，源码补丁逆向应用检查通过。保留早期并行开发期间弓瞄准时间与金色子弹音频声明未同步时的失败日志。本次没有改写上述两个其他功能。
- net2 复测 已通过。重新链接后再次执行 net3，模块 SHA-256 为 `98a2e3d376dc892c9d33a484db36cebfed5b13d06b2adea393b47817a4c2acc7`，与最终构建一致。上面的结果均为 net3 实际数据。
- 最终复测新增的 12 份私有缓存副本共 1,210,605,636 字节同盘归档在 `trash/DesertEagleFerro_20261227_Game_R9_Net3Cache`，见[恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9/net3cache-archive.json)。三轮合计 36 份，3,631,816,908 字节，未触及共享缓存，未释放磁盘空间。


前两轮记录、临时计算数组和三批缓存已归入 Y 盘 trash，历史恢复清单记录首次隔离时的位置。当前恢复位置以[此次归档](../../../../Docs/Publication/DesertEagleFerroCloseout_20261228/README.md)为准。
