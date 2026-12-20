"""Package only the worker and its Colab setup. No project data or credentials."""
from pathlib import Path
import json
import textwrap

HERE=Path(__file__).resolve().parent
NOTEBOOK=HERE/"colab_direct3d_worker.ipynb"
cells=[]


def cell(name,body,markdown=False):
    entry={"cell_type":"markdown" if markdown else "code","metadata":{},"id":name,
           "source":textwrap.dedent(body).strip().splitlines(keepends=True)}
    if not markdown:
        entry.update(execution_count=None,outputs=[])
        entry["metadata"]["cellView"]="form"
    cells.append(entry)


cell("about","""
# FPSGAME · 图生 3D 工坊
**Direct3D-V3 1.1 · R3 · VecShape · 单图和多视图 · 仅几何**　推荐 A100 高内存或 H100，L4 从 512 开始。

升级时先停下旧版第 4 步，保留 GPU 运行时，刷新页面后「全部运行」。客户端提交的任务无需勾选上传。

1. 先用你的账号申请 [Meta DINOv3 模型访问权](https://huggingface.co/facebook/dinov3-vith16plus-pretrain-lvd1689m)。
   获批后在 Colab 左侧 🔑 Secrets 添加只读 HF_TOKEN，并为本笔记本启用访问。
2. 选择 GPU，点「全部运行」，根据 Colab 提示授权挂载个人 Drive。首次启动下载模型并编译扩展。
3. 手动上传请勾选 UPLOAD_ON_START，再在第 3 步一次选中所有文件。单图文件名不限。多图请先拆分，每个视角一个文件，名称使用 front（必需）、back、left、right、top 或 bottom，也可使用物品名加下划线和视角名。
   侧面图中正面朝画面左边用 left，朝右用 right。顶视图正面朝下，底视图正面朝上。均可附带对齐正面的独立 GLB、OBJ 或 PLY。额外视角只参与精修。
4. 看到「已就绪」后保持最后一个单元运行。结果保存在 MyDrive/FPSGAME_Direct3DBridge/outbox/任务编号/。
   用完停止单元并断开 GPU 运行时，空闲退出任务循环不会自动释放 Colab 计算资源。

默认只用 Drive。仅在私人交互式会话、平台允许且理解临时 HTTPS 暴露范围时启用可选通道。
不使用 Qwen 图像增强，不自动生成贴图、骨架或 UE 资产。
[Direct3D](https://github.com/DreamTechAI/Direct3D-V3) · [VecShape](https://github.com/DreamTechAI/VecShape) · [Multiview](https://github.com/visualbruno/ComfyUI-Direct3D-V3#multiview) · [使用限制](https://research.google.com/colaboratory/faq.html)
""",True)
cell("settings",'''
#@title 1 · 选择参数与挂载独立工作目录
CACHE_MODELS_ON_DRIVE = False #@param {type:"boolean"}
PRELOAD = True #@param {type:"boolean"}
ENABLE_HTTPS = False #@param {type:"boolean"}
UPLOAD_ON_START = False #@param {type:"boolean"}
RESOLUTION = "auto" #@param ["auto","512","1024","1536"]
TARGET_FACES = 500000 #@param {type:"integer"}
SEED = 2026 #@param {type:"integer"}
IDLE_MINUTES = 45 #@param {type:"slider", min:10, max:120, step:5}
import sys, subprocess, os, json, importlib, shutil
from pathlib import Path
from google.colab import drive
GPU_INFO=subprocess.check_output(["nvidia-smi","--query-gpu=name,compute_cap,memory.total,driver_version","--format=csv,noheader,nounits"],text=True).splitlines()[0]
gpu,arch,vram,driver=map(str.strip,GPU_INFO.split(","))
print("GPU",gpu,"·",vram,"MiB · 驱动",driver)
if arch not in {"8.0","8.6","8.7","8.9","9.0"} or int(driver.split(".")[0])<570:
    raise RuntimeError("当前环境需要 Ampere、Ada 或 Hopper 和 R570+ 驱动。请选择 A100、H100 或 L4。")
if int(vram)<21500:
    raise RuntimeError("此部署配置面向 22 GiB 以上显存的 GPU，请选择 A100、H100 或 L4。")
home=Path("/content/fps_direct3d_v11")
home.mkdir(exist_ok=True)
drive.mount("/content/drive")
root=Path("/content/drive/MyDrive/FPSGAME_Direct3DBridge")
for sub in ("refs","inbox","outbox","processed","failed","config"):
    (root/sub).mkdir(exist_ok=True,parents=True)
cache=root/"weights" if CACHE_MODELS_ON_DRIVE else home/"weights"
if str(home) not in sys.path:
    sys.path.insert(0,str(home))
print("任务目录",root,"· 权重缓存",cache)
''')

# Ship the pinned inference package only. No ComfyUI server, installer or bundled wheels.
vendor=HERE/"vendor"/"direct3d_mv"
sources={f.relative_to(vendor).as_posix():f.read_text(encoding="utf-8")
         for f in [vendor/"LICENSE",*sorted(vendor.rglob("*.py"))]}
cell("src-multiview",f"""#@title 写入 Multiview 推理扩展及许可
for name,source in {sources!r}.items():
    target=home/"direct3d_mv"/name
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text(source,encoding="utf-8")
""")

for name,title in [("bootstrap","环境与权重管理"),("build_native","CUDA 扩展构建器"),("protocol","任务协议"),
                   ("engine","几何生成器"),("colab_direct3d_server","队列与回传")]:
    filename=name+".py"
    source=(HERE/filename).read_text(encoding="utf-8")
    cell("src-"+name,f"#@title 写入{title}\n_ = (home / {filename!r}).write_text({source!r},encoding='utf-8')")

cell("setup",'''
#@title 2 · R3 授权预检、复用或编译 CUDA 扩展和缓存权重
import bootstrap
importlib.reload(bootstrap)
print("Direct3D-V3 1.1 · R3 · 单图与 Multiview")
worker_env=bootstrap.setup(arch,cache,ENABLE_HTTPS)
worker_env.update(DIRECT3D_ROOT=str(root),DIRECT3D_IDLE_MIN=str(IDLE_MINUTES),
                  DIRECT3D_PRELOAD=str(int(PRELOAD)),DIRECT3D_HTTPS=str(int(ENABLE_HTTPS)))
print("依赖和权重准备完成。")
''')

cell("upload",'''
#@title 3 · 可选：单图或多视图上传，可附带一个粗模
if UPLOAD_ON_START:
    from google.colab import files
    import protocol
    importlib.reload(protocol)
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=home) as tmp:
        prev=os.getcwd()
        try:
            os.chdir(tmp)
            uploaded=files.upload()
            images=[Path(p).resolve() for p in uploaded if Path(p).suffix.lower() in protocol.IMAGE_EXT]
            models=[Path(p).resolve() for p in uploaded if Path(p).suffix.lower() in protocol.MESH_EXT]
            if not 1<=len(images)<=6 or len(models)>1 or len(uploaded)!=len(images)+len(models):
                raise ValueError("请选择 1 至 6 张图片，可同时选择 1 个对齐的粗模。")
            front,views=protocol.split_upload(images)
            mesh=models[0] if models else None
            job=protocol.make_job(front,mesh,views=views,
                resolution=0 if RESOLUTION=="auto" else int(RESOLUTION),target_faces=TARGET_FACES,seed=SEED)
            for key,path in dict(image=front,mesh=mesh,**views).items():
                if path:
                    shutil.copyfile(path,root/"refs"/protocol.filename(job,key))
            protocol.write_json(root/"inbox"/(job["job_id"]+".json"),job)
            print("已排队",job["job_id"],"视角",["front",*views])
        finally:
            os.chdir(prev)
else:
    print("等待本机任务。")
''')

cell("serve",'''
#@title 4 · 开始工作，停止本单元即可结束
import signal
proc=subprocess.Popen([str(bootstrap.PYTHON),"-u",str(home/"colab_direct3d_server.py")],
                      cwd=home,env=worker_env,start_new_session=True)
try:
    rc=proc.wait()
    if rc:
        raise RuntimeError(f"工坊退出，代码 {rc}。请查看本单元上方记录。")
except KeyboardInterrupt:
    if proc.poll() is None:
        os.killpg(proc.pid,signal.SIGINT)
        try:
            proc.wait(timeout=12)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGTERM)
    print("本次工坊已停止。请在运行时菜单断开 GPU。")
''')
nb={"nbformat":4,"nbformat_minor":5,"metadata":{
    "accelerator":"GPU","colab":{"provenance":[],"gpuType":"A100","machine_shape":"hm"},
    "kernelspec":{"name":"python3","display_name":"Python 3"},"language_info":{"name":"python"}},
    "cells":cells}
NOTEBOOK.write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
print(NOTEBOOK)
