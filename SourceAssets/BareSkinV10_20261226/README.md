# 第一人称手部与枪体制作源

**当前制作入口**　[独立母版与新建工作副本](Independent.md) · [从空工作目录重建](rebuild_v10.py) · [T11 和 R12](../../Docs/Publication/ArmsV10_T11_R12_20261228/README.md)。

[项目交付与恢复说明](../../Docs/Publication/ArmsV10_T11_R12_20261228/README.md)列出代码、版本和二进制输入边界。本目录为可复用的作者算法和参数存档。完整制作需本机 UE 原生包、Blender 母版、贴图、局部形变数据和受控的独立制作宿主。

- V10 的 meshio10、sculpt、joint、flex_solve、derive 与 skin_v10.hlsl 定义原生绑定、肤质与腕肘分区。
- ActionAudit 的局部扫描和 R5 处理翻面，LOD6 解析分段、UV 及有效形变。重导时保留骨架、原始手部顶点、每档本地简化设置和每条有效权重。
- [Topology11](ActionAudit/Topology11/Results.json)保留六款枪体的输入目标、选择参数和分档结果。reduce.cpp 按刚性区域受限折叠，edit.inl 保留面角属性，rebind.py 按实际渲染编号重绑。Closeout12 留存小指边界修正、最低档形变和枪托调整。
- 旧脚本包含历史工具链版本与独立批次约定。脚本需要以对应工具版本、目录联接和未覆盖的输入恢复。新制作应按 WORKFLOW.md 第 4.1 节选定生产根，按 Tools/Build/README.md 通过当前队列提交编译、导入与独立宿主操作。不要直接复跑旧发布脚本或覆盖更新后的正式包。
