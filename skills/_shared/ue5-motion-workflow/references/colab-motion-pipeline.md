# Colab Ultra 动作管线参考（`Tools/MotionPipeline`）

## 架构概览

与 `Tools/AudioPipeline` 同构，使用独立目录避免与音频工坊互相冲突：
- **Colab 服务端**：`Tools/MotionPipeline/colab_motion_server.py`（通过 `build_notebook.py` 单源打包生成 `colab_motion_worker.ipynb`）
- **Google Drive 桥接根目录**：`MyDrive/FPSGAME_MotionBridge/`
  - `colab_motion_worker.ipynb`：云端 Notebook（对应桌面快捷方式 `FPSGAME Colab 动作工坊.url`）
  - `config/token.txt`：持久化随机 Bearer Token（首次在 Colab 运行 Cell 1 自动创建）
  - `session.json`：Colab 每 20 秒刷新的心跳、GPU 显存、隧道 URL 与已加载引擎列表
  - `inbox/` `outbox/` `processed/` `failed/` `refs/`：HTTPS 隧道异常时的自动 Drive 队列回退目录
- **本机缓存**：`%LOCALAPPDATA%/FPSGAME/colab_motion.json`（不入 Git）

## 常用客户端命令

```powershell
# 1. 修改 colab_motion_server.py 后重新构建并推送 Notebook，同时刷新桌面快捷方式
python Tools/MotionPipeline/build_notebook.py
python Tools/MotionPipeline/colab_motion_client.py deploy-notebook --desktop-shortcut

# 2. 检查在线状态与 GPU / 引擎信息
python Tools/MotionPipeline/colab_motion_client.py health
python Tools/MotionPipeline/colab_motion_client.py engines

# 3. 切换或预热模型（L4 24GB 推荐 hymotion_lite；A100/H100 推荐 hymotion_1b）
python Tools/MotionPipeline/colab_motion_client.py preload hymotion_1b
python Tools/MotionPipeline/colab_motion_client.py preload unload

# 4. 纯文字生成 4 个候选动作
python Tools/MotionPipeline/colab_motion_client.py generate `
  --engine hymotion_1b `
  --prompt "A person swings a heavy wooden staff diagonally from high right to low left, shifting weight onto the front foot, then recovers to guard." `
  --duration 3.2 --num-variants 4 --seed 202 --prefix witch_staff_swing `
  --out-dir SourceAssets/WitchMotion/R1
```

## HY-Motion 1.0 英文提示词最佳实践

1. **只用简洁英文描述躯干与四肢物理动作**（`< 60` 词），明确起手式 → 核心动作 → 收势，例如：
   - 好：`A woman stands calmly, raises both hands together in front of her chest in a gentle prayer gesture, bows her head slightly, then lowers her hands.`
   - 差：`A sad medieval nun in a dark chapel prays under candlelight while camera orbits.`（包含情绪/服装/灯光/镜头词会稀释动作质量）
2. **避免模型明确不支持的描述**：非人形动物、多人交互、服装/材质/镜头视角。
3. **循环动作处理**：HY-Motion 原生不保证首尾完全闭合；生成时让提示词包含对称的起止自然站姿/步态，并在本地 Blender 精修阶段开启 `-Loop -LoopBlendFrames 12` 完成无缝首尾缝合。

## 常见排障

- **首次预热慢（3–6 分钟）**：首次加载需从 HuggingFace 拉取 `openai/clip-vit-large-patch14` 与 `Qwen/Qwen3-8B` 文本编码器；在 Colab Cell 1 勾选 `CACHE_MODELS_ON_DRIVE=True` 可将权重缓存在 Drive 加速后续启动。
- **L4 24GB 显存吃紧**：在 Cell 2 勾选 `DOWNLOAD_HYMOTION_LITE=True`，Cell 3 选 `PRELOAD_ENGINE=hymotion_lite`，并保持单次 `--num-variants 2~4`、`--duration <= 6.0`。
- **FBX SDK 未安装提示**：`fbxsdkpy` 仅对特定 Python ABI 提供预编译包；服务端已内置纯 Python 标准化 `.npz` + `.bvh` 导出，本地 Blender 精修脚本直接读取 `.npz`，**完全不依赖 Colab 端 `fbxsdkpy`**。
