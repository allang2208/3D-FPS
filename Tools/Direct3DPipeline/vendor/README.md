# Direct3D 多视图推理依赖

`direct3d_mv/` 来自 [visualbruno/ComfyUI-Direct3D-V3 的 direct3d 子目录](https://github.com/visualbruno/ComfyUI-Direct3D-V3/tree/e83a652b2301052b7113f83fd037c57f883fed78/direct3d)，固定版本 `e83a652b2301052b7113f83fd037c57f883fed78`。[MIT 许可](direct3d_mv/LICENSE) 随源码与笔记本分发。

保留原始 Python 包源文件，将导入名改为 `direct3d_mv`，避免遮盖 R2 使用的官方 `direct3d`。只在多视图任务加载该包，复用原有 CUDA 扩展和 BF16 权重。无需安装 ComfyUI、第三方安装器、额外权重或预编译二进制文件。

更新时从对应提交替换此子目录及 LICENSE，同时更新 `protocol.MV_REVISION` 和本说明，按上层 README 重新构建并发布。
