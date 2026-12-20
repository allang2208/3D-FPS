# 断翼鸦庭 · R2 石座和碎石

[制作索引](../../../../../Docs/Production/README.md) · [入盘规则](../../../../../WORKFLOW.md#41-存储分配与文件操作边界)

## 正式引用

- [房间目录](../../../../../Content/ColdSteelData/hedgemaze_catalog.json) 中 raven7_plinth 和 raven7_scree 指向 /Game/Dungeons/HedgeMaze/BrokenWingCourtR2/SM_BW_Plinth 和 SM_BW_Scree。R1 渡鸦、落翼、全鸟母版、房间布局和发生概率均沿用原版。R1 的实机图片仅展示上一版。
- 石座高 112 cm，保留 R1 的八角 UCX、原点与实例变换，碎石无碰撞。中部 16 块承重石板与外圈 16 块压顶石按实际轮廓切开。M_BW2_Cap 从 T5 的 M_WG_RadialFlags 派生，保留迷宫四组石纹、雨湿和微粒，各块使用独立纹理格。UV1 记录物理宽深，UV2 记录爪下遮蔽和磨损。石缝与倒角已做实体，表层视差 1.42 cm。
- M_BW2_CourtStone 使用石灰石、地衣岩石、苔藓和 T4 青铜，按区域区分石座立面、压边、金属细线和碎石断面。碎石用真实切面和倒角，未套地砖视差。地面碎片来自固定种子 7311202，采样现有翼下高度并烘入接触遮蔽。石座及碎石都使用 Nanite。

## 制作与恢复

- 从 [D 盘逻辑入口](../../../../../SourceAssets/HedgeMaze/README.md) 定位 [R2 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BrokenWingCourtR2/)，含 Raven_CourtStone.blend、两份 FBX 和 cap_compiled.ush。雕像遮蔽输入为同级 BrokenWingCourtR1/Raven_Split.blend。保留两版。NAS 待备份。
- [20261220-BrokenWingCourtR2](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-BrokenWingCourtR2/) 为独立宿主与恢复批次。正式包只取 Stone/Content/Dungeons/HedgeMaze/BrokenWingCourtR2/ 下的两网格、两材质。导入和最终保存回执为 Stone/saved.json、Stone/finish.json、stone-finish.log，发布记录为 packages.json 与 published.json。其他材质、纹理均为依赖副本。
- 在正式工程根用 Blender 5.1 后台执行 carve.py，两个位置参数依次是 R1、R2 制作源。设置 BW_STAGE 指向批次下的 Stone、BW_RECIPE 指向此目录、BW_SOURCE 指向 R2 制作源。系统 Python 运行 stage.py 后用 UE 5.8 D3D12 SM6 PythonScript commandlet 执行 import_ue.py。首轮建立材质连线及导入网格，第二轮 BW_PASS=finish 重编和保存已接线的材质与网格。沿用工程共享缓存配置及传统 FBX 导入。
- 发布时在工程根运行 python Tools/WorldGeneration/HedgeMaze/BrokenWingCourt/StoneR2/publish.py F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-BrokenWingCourtR2 。回退时追加 --rollback，仅回退这两个目录键，保留已有资产及其他任务的修改。原始目录副本在 Before/，不要整份覆盖。
- 本批次未启动游戏、拍照或测试。
