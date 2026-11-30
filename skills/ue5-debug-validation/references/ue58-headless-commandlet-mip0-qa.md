# UE 5.8 无头 D3D12 Commandlet 渲染与全 Mip0 独拍规范

本参考沉淀自 `MagicShopWitchHutPlanA_20261130` 期间定位并解决的 UE 5.8 无头脚本崩溃与低分辨率模糊问题（仅在用户明确要求渲染检查或离线批处理时使用）。

## 1. 优先 `-run=pythonscript` 纯 Commandlet 模式

- 在 UE 5.8 中，使用 `-ExecutePythonScript=...` 会拉起完整编辑器子系统，易触发 `SemanticSearch` 关停崩溃或 Turnkey 挂载挂起。
- 后台导入、保存、审计与离屏 D3D12 截帧一律优先纯 Commandlet 形态：
  ```powershell
  UnrealEditor-Cmd.exe "<uproject>" -run=pythonscript -script="<script.py>" -d3d12 -sm6 -RenderOffscreen -AllowCommandletRendering -NoTextureStreaming -unattended -nop4 -nosplash -NullAudio
  ```

## 2. 防止近景检图退化为 32×32 尾 Mip

- 无头 `SceneCapture2D` 单帧抓拍常因纹理流送尚未驻留而渲染为 32×32 模糊尾 Mip，误导材质与贴图缺陷排查。
- 拍摄角色或近景道具独拍图时必须显式传入 `-NoTextureStreaming`（必要时辅以 `r.Streaming.FullyLoadUsedTextures=1`），并在目标网格上确认高分辨率贴图完全驻留后再出图。

## 3. 拼图与后处理分离

- UE 5.8 内置 Python 环境不含 `PIL`/`Pillow`；无头脚本仅负责落盘原始单视角 PNG，拼图、标注与接触表合成由外部系统 Python 独立完成，并在验收收口后将零散单帧归档至 `trash/`。
