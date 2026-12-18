# Colab Ultra 动作管线参考（`Tools/MotionPipeline`）

## 架构概览（双工坊严格隔离）

与 `Tools/AudioPipeline` 同构，且 **HY-Motion** 与 **Kimodo** 因 `transformers` 版本冲突（`<5.0` vs `==5.1.0`）采用完全隔离的 Notebook、Drive 桥接目录与本地缓存：
- **HY-Motion 工坊（默认 `--worker hymotion`）**：
  - 服务端：`Tools/MotionPipeline/colab_motion_server.py` → `build_notebook.py` → `colab_motion_worker.ipynb`
  - Drive 桥接：`MyDrive/FPSGAME_MotionBridge/` | 本地缓存：`%LOCALAPPDATA%/FPSGAME/colab_motion.json` | 桌面快捷方式：`FPSGAME Colab 动作工坊.url`
- **Kimodo 工坊（隔离版 `--worker kimodo`，`--engine kimodo_*` 自动路由）**：
  - 服务端：`Tools/MotionPipeline/colab_kimodo_server.py` → `build_kimodo_notebook.py` → `colab_kimodo_worker.ipynb`
  - Drive 桥接：`MyDrive/FPSGAME_KimodoBridge/` | 本地缓存：`%LOCALAPPDATA%/FPSGAME/colab_kimodo.json` | 桌面快捷方式：`FPSGAME Colab Kimodo 动作工坊.url`
  - **T4 低显存满血模式**：`<22 GB` 显存自动启用 `bitsandbytes` 4-bit NF4（FP16 计算）加载 Llama-3-8B LLM2Vec（总显存 ~7.5–8.5 GB），满血运行可商用 `nvidia/Kimodo-SOMA-RP-v1.2`，并自动输出标准化 SMPL-H `.npz`（直通现有 Blender 5.1 精修管线）与无损 SOMA-77 `*_soma77.npz`。
  - **前置授权**：需免费注册 Hugging Face 账号，在 `meta-llama/Meta-Llama-3-8B-Instruct` 点击同意协议，将 Read Token 存入 Colab Secrets `HF_TOKEN`（或 `MyDrive/FPSGAME_KimodoBridge/config/hf_token.txt`）。
- 两套桥接目录均包含：
  - `config/token.txt`：持久化随机 Bearer Token（首次在 Colab 运行 Cell 1 自动创建）
  - `session.json`：Colab 每 20 秒刷新的心跳、GPU 显存、隧道 URL 与已加载引擎列表
  - `inbox/` `outbox/` `processed/` `failed/` `refs/`：HTTPS 隧道异常时的自动 Drive 队列回退目录

## 常用客户端命令

```powershell
# 1a. HY-Motion 工坊：重新构建并推送 Notebook
python Tools/MotionPipeline/build_notebook.py
python Tools/MotionPipeline/colab_motion_client.py deploy-notebook --desktop-shortcut

# 1b. Kimodo 隔离工坊：重新构建并推送 Notebook（桌面快捷方式：FPSGAME Colab Kimodo 动作工坊）
python Tools/MotionPipeline/build_kimodo_notebook.py
python Tools/MotionPipeline/colab_motion_client.py --worker kimodo deploy-notebook --desktop-shortcut

# 2. 检查在线状态与 GPU / 引擎信息
python Tools/MotionPipeline/colab_motion_client.py health
python Tools/MotionPipeline/colab_motion_client.py --worker kimodo health
python Tools/MotionPipeline/colab_motion_client.py --worker kimodo engines

# 3. 切换或预热模型
python Tools/MotionPipeline/colab_motion_client.py preload hymotion_1b
python Tools/MotionPipeline/colab_motion_client.py --worker kimodo preload kimodo_soma

# 4a. Kimodo 纯文字生成（T4 满血 v1.2；--engine kimodo_soma 自动路由至 Kimodo 隔离工坊）
python Tools/MotionPipeline/colab_motion_client.py generate `
  --engine kimodo_soma `
  --prompt "A person walks steadily forward, stops cleanly with both feet planted, and raises a hand in greeting." `
  --duration 4.0 --num-variants 4 --seed 101 --prefix npc_walk_greet `
  --out-dir SourceAssets/NpcMotion/R1

# 4b. HY-Motion 纯文字生成 4 个候选动作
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
- **Windows 系统代理自动探测与 `--url` 直连兜底（2026-12-18 沉淀）**：`colab_motion_client.py` 通过 `_detect_windows_system_proxy()` 读取注册表 `HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings` 自动适配当前代理端口（如 `127.0.0.1:10800`，不再写死 `7897`）；当 `gdrive` CLI 偶发 502 超时无法拉取 `session.json` 时，可直接由用户粘贴 Colab 控制台输出的活动 `trycloudflare.com` 地址并传入 `--url <tunnel_url>`，客户端自动复用本地缓存 Bearer Token 走高速 HTTPS 直连（严禁在可见回复或日志中回显 Token/隧道 URL）。
