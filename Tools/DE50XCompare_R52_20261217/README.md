# GMod 原始片段与 R5.2 的本地对照

由[制作目录与功能索引](../../Docs/Production/README.md)进入。[逐帧对照](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/OriginalComparison_R5_2/Index.html) · [审片资料](F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/OriginalComparison_R5_2/Files.json) · [数据说明](Notes.md) · [R5.2 制作源](../DE50XHero_R52_20261217/README.md)。

版本为 2026-12-17 首次离线比较，工作缓存目录为 Work/DE50XCompare_R52_20261217。恢复成片时按 F 盘清单保留相对路径。未创建新的 UE 包、游戏绑定、R5.2 资产或 NAS 快照。

比较使用本地工坊包 3529260905、3529121373、2459720887、GMod 的 VPK 以及项目 R5.2 原始缓存。reader.py 在内存中读取所选资源，reference.py 使用 GModMotion/study.py 的 --sequence 选项读取指定序列。playback.py 和 view.py 只服务于本地审片。未落盘外部模型、材质或可复用原动画轨道。compose.py 依赖 R5.2 与 R5.1 审片工具、项目的 Work 缓存、PyAV 和离屏 GPU 环境。audit.py 比对不同速度的输出与已归档的 R5.2。publish.py 在全新目录归档审片资料。

旧版单机录制脚本与预览已归档至 trash/PistolPublication_20261219。后续按 R6 流程读取本地源数据。
