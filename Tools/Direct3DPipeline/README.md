# FPSGAME Colab 图生 3D 工坊

从本地 colab_direct3d_worker.ipynb 导入自己的 Colab，使用个人 Drive 目录。

2026-12-19 R3。保留官方单图路径，增加 [Multiview 推理扩展](vendor/README.md)。VecShape 用主图生成粗模，也可以直接传入与主图对齐的 OBJ、PLY 或 GLB。直接用多张图时，每个视角需要单独一个文件。提取前景后，在各个采样阶段按模型表面朝向混合各视角预测，生成一个模型。没有引入混元。输出仅包含几何，无法保证准确还原尺寸、厚度、机械分件或原拓扑、UV、贴图和绑定。

## 单图与多视图

从 R2 升级时请先确认旧任务已完成，停下第 4 步，保留 GPU 运行时和权重，刷新原笔记本。看到 R3 后从顶部「全部运行」。发布笔记本只更新 Drive，已运行的工作进程仍用启动时的代码。单图任务沿用 `mesh_` 编号， 多视图使用 `mv_` 编号，旧工坊会跳过多视图队列。客户端 `health` 应显示 `worker` 为 `R3`，以及支持的五个附加视角。

从 Colab 直接上传时勾选 `UPLOAD_ON_START`，一次选齐图片和可选粗模。单图文件名不限。多图按下表命名，可用物品名加下划线作前缀，例如 `rock_front.png`。不要镜像、旋转翻面或将三视图拼成一张提交。各图保持同一姿态和比例。

| 文件名 | 客户端参数 | 视角约定 |
|---|---|---|
| front | `--image` 或 `--front` | 必选。正面，相机在 +Z，画面上方为 +Y |
| back | `--back` | 背面，相机在 −Z |
| left | `--left` | 相机在 +X，物体正面在画面左边 |
| right | `--right` | 相机在 −X，物体正面在画面右边 |
| top | `--top` | 从上往下，正面在画面底部 |
| bottom | `--bottom` | 从下往上，正面在画面顶部 |

提交 2 至 6 张图即进入多视图模式。每个视角分别应用同一前景策略，透明与不透明图片混合用 `auto`。回传的 `cutout.png` 对应主图。`job.json` 中的 `views` 为参与精修的视角，`patch_weights` 为各分辨率下的平均融合权重。权重并不等于还原精度。若粗模与侧面图差异很大，可先按三视图调整粗模并使用 `--mesh`。

## 首次启动

**2026-12-19 安装器 R2**。如果首版在第 2 步安装 voxelization 或 fill_holes 时退出，保留 GPU 运行时，刷新原笔记本，从顶部点击「全部运行」。更新时需要重写前面的脚本单元。第 2 步应显示「安装器 R2」。无需重新创建 HF_TOKEN。

[扩展构建器](build_native.py) 使用隔离环境的 PyTorch 读取 NVIDIA 库头文件路径，以单任务顺序编译两个本地模块。产物按 GPU 架构分开放在当前虚拟机。失败时查看该单元「CUDA 编译错误摘要」，完整编译记录为运行时中的 `/content/fps_direct3d_v11/native-build.log`。不要转发令牌或私人连接信息。

1. 用个人 Hugging Face 账号到 [Meta DINOv3](https://huggingface.co/facebook/dinov3-vith16plus-pretrain-lvd1689m) 申请模型访问权限。批准后在 Colab 左侧钥匙图标的 Secrets 中设置只读 `HF_TOKEN`，允许该笔记本访问。令牌需要有该受限仓库的读取权限。不要把令牌粘贴到代码、日志或聊天中。
2. 双击桌面的「FPSGAME Colab 图生3D工坊」。独立选择 A100 高内存或 H100，L4 建议从 512 开始。点「全部运行」并同意挂载自己的 Drive。权限预检先于大文件下载。首次安装会编译两个上游 CUDA 扩展。
3. 如需直接从 Colab 上传，运行前勾选 `UPLOAD_ON_START`。可同时选 1 至 6 张图片和 1 个对应的粗模。分辨率、面数和种子表单只影响这次上传，Windows 客户端提交的任务采用各自参数。
4. 最后一个单元持续运行，显示就绪后即可提交。停止单元结束工坊循环。闲置 45 分钟会结束循环，此后仍应在 Colab 菜单断开并删除不再使用的运行时，防止继续消耗计算额度。

## Windows 客户端

从工程根运行。沿用现有 Python 3.11、httpx、numpy、MotionPipeline 的 Drive CLI、系统代理检测和桌面发布函数。安装本机工具前先确认现有动作工坊能用，勿覆盖其私有缓存。

```powershell
$pythonExe = (Get-Command python.exe).Source
$client = 'Tools/Direct3DPipeline/colab_direct3d_client.py'
& $pythonExe -B $client health
& $pythonExe -B $client generate --image 'D:/Art/item.png' --resolution 1024 --faces 500000 --seed 2026
& $pythonExe -B $client generate --front 'D:/Art/front.png' --right 'D:/Art/right.png' --back 'D:/Art/back.png' --resolution 1536 --faces 90000 --seed 2026
& $pythonExe -B $client generate --image 'D:/Art/item.png' --mesh 'D:/Art/blockout.glb' --resolution 1536 --background alpha
& $pythonExe -B $client generate --image 'D:/Art/item.png' --queue
& $pythonExe -B $client fetch '任务编号'
```

- `generate` 默认等候并回传到 `Work/Direct3D/Received/<任务编号>/`。用 `--out` 指定其他接收父目录。离线可用 `--queue`，完成后用 `fetch` 取回。回传中断时按原任务编号继续接收。不要为取回同一结果重复提交。
- `--background auto` 优先保留已有透明通道，纯色照片用 BiRefNet 分离前景。用 `alpha` 强制要求透明背景，或用 `keep` 保留原图。图片上限 24 MiB，粗模上限 64 MiB。粗模应独立可读，无需上传外部材质。
- `--resolution` 取 0 自动、512、1024 或 1536。此工坊将 1536 限于显存至少 36 GiB 的设备。显存不足可降低分辨率、使用 `--max-tokens 80000`。面数参数控制最终减面目标，范围 10,000 至 4,000,000。
- 文件有 `cutout.png`、`coarse.glb`、`shape.glb` 和 `job.json`。回执含种子、版本、面数、显存、耗时及文件校验值。制作采用的原件再归入对应功能的制作目录，Blender 清网、UV、贴图与 UE 导入另行进行。

## 运行与回退

- 独立目录 `MyDrive/FPSGAME_Direct3DBridge/` 使用 `config / refs / inbox / outbox / processed / failed`，每 20 秒写入一次 `session.json`。本机私有缓存为 `%LOCALAPPDATA%/FPSGAME/colab_direct3d.json`。本任务未将任何游戏素材、HF 令牌或其他工坊的配置上传到笔记本中。
- 默认只使用 Drive。可选的 `ENABLE_HTTPS` 会为本次笔记本交互开放带随机令牌的临时接口。仅在自己的受信任 Drive 和允许的使用环境中开启。接口令牌存于私有目录 `config/token.txt`。禁止分享该目录、密钥、会话地址或客户端缓存。客户端优先使用已启用的 HTTPS，连接异常时以同一任务编号走 Drive。可用 `--drive` 强制队列方式。请遵守 [Colab 使用规则](https://research.google.com/colaboratory/faq.html)。
- 默认权重位于本次虚拟机。勾选 `CACHE_MODELS_ON_DRIVE` 时，只在自己的 Drive 的 `weights/` 缓存权重和模型所需文件。受限模型不可公开分享。切换 GPU 请使用新运行时。同一 Drive 目录只运行一份本工坊。
- 若中断任务仍在 inbox，重启后会继续处理未完成的请求。请在 `outbox/<任务编号>/job.json` 查看阶段、输入和失败原因。生成失败后修改参数并提交新任务。

## 开发和恢复

[启动依赖](bootstrap.py) 固定两份源码、五组模型和 CUDA 工具包。独立 Python 3.12、PyTorch 2.8.0 cu128、FlashAttention 2.8.3 预编译轮子，适配 Ampere、Ada 和 Hopper。与上游演示的 PyTorch 2.14.1 / CUDA 13.0 环境有区别，R2 单图已在 A100 上生成 1536 模型。依据 [Direct3D-V3](https://github.com/DreamTechAI/Direct3D-V3)、[1.1 权重](https://huggingface.co/wushuang98/Direct3D-V3-1.1) 和 [VecShape](https://github.com/DreamTechAI/VecShape) 接入，遵守各组件原有授权。单图用原版推理，多图用扩展。默认直接使用图像，未安装或调用 Qwen 图像增强。

修改 [模型推理](engine.py)、[多视图依赖](vendor/README.md)、[队列服务](colab_direct3d_server.py)、[任务协议](protocol.py) 或 [启动依赖](bootstrap.py) 后，按下列步骤重新生成并发布。只发布自包含笔记本。已运行的 Colab 会话需重新运行才能采用更新。

```powershell
& $pythonExe -B Tools/Direct3DPipeline/build_notebook.py
& $pythonExe -B $client deploy-notebook --desktop-shortcut
```
