"""Executed inside the Direct3D notebook only. All packages live under /content."""
import hashlib
from collections import deque
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HOME = Path("/content/fps_direct3d_v11")
CUDA = HOME / "cuda128"
PYTHON = HOME / "env/bin/python"
UV = HOME / "tools/bin/uv"
CODE = {
    "Direct3D-V3": "9429fd8d11ceaea421c8d80f233a675115764431",
    "VecShape": "d92b1cb522ff1b5979ffd671cdbc343807f21bc4",
}
MODELS = {
    "dino3": ("facebook/dinov3-vith16plus-pretrain-lvd1689m", "c807c9eeea853df70aec4069e6f56b28ddc82acc"),
    "direct": ("wushuang98/Direct3D-V3-1.1", "3df0baaf29128ec512e878e4d630489aec72a85d"),
    "vec": ("wushuang98/VecShape", "91ce3b055dd3564e5db9f519e5a63195ce640050"),
    "dino2": ("facebook/dinov2-large", "47b73eefe95e8d44ec3623f8890bd894b6ea2d6c"),
    "mask": ("ZhengPeng7/BiRefNet", "ee8863f3d5a45cee9a24359528309b5b8b8ced06"),
}
CUDA_TOOLS = {
    "cuda_nvcc": ("12.8.93", "9961b3484b6b71314063709a4f9529654f96782ad39e72bf1e00f070db8210d3"),
    "cuda_cudart": ("12.8.90", "8d566b5fe745c46842dc16945cf36686227536decd2302c372be86da37faca68"),
    "cuda_cccl": ("12.8.90", "0740e9e01e4f15e17c5ab8d68bba4f8ec0eb6b84edccba4ac45112d2d2174e4b"),
}
FLASH_WHEEL = "flash_attn-2.8.3+cu12torch2.8cxx11abiTRUE-cp312-cp312-linux_x86_64.whl"


def fetch(url, dest, sha=None):
    if dest.is_file() and (not sha or hashlib.sha256(dest.read_bytes()).hexdigest() == sha):
        return dest
    part = dest.with_name(dest.name + ".part")
    subprocess.run(["curl", "-fsSL", "--retry", "4", "--connect-timeout", "30",
                    "--proto", "=https", "--proto-redir", "=https", url, "-o", str(part)], check=True)
    if sha and hashlib.sha256(part.read_bytes()).hexdigest() != sha:
        raise ValueError("下载的文件与发布者校验值不一致：" + dest.name)
    part.replace(dest)
    return dest


def model_dir(key):
    return Path(os.environ["DIRECT3D_CACHE"]) / (key + "-" + MODELS[key][1])


def native_paths(arch):
    root = HOME / ("native-r2-cu128-" + arch)
    return (root/"voxelization", root/"fill_holes")


def build_extensions(env):
    # Colab's shell redirection can otherwise leave only CalledProcessError in the notebook.
    log=HOME/"native-build.log"
    with log.open("w",encoding="utf-8") as out:
        process=subprocess.Popen([str(PYTHON),"-u",str(HOME/"build_native.py")],cwd=HOME,
                                 env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                 text=True,encoding="utf-8",errors="replace")
        try:
            for raw in process.stdout:
                line=re.sub(r"hf_[A-Za-z0-9]{15,}","[redacted]",raw.rstrip())
                print(line,file=out,flush=True)
                if len(line)<360 and not line.startswith("Traceback"):
                    print(line,flush=True)
            rc=process.wait()
        except BaseException:
            if process.poll() is None:
                process.terminate()
                process.wait()
            raise
    if rc:
        lines=log.read_text(encoding="utf-8").splitlines()
        faults=[s for s in lines if re.search(r"fatal error|error:|nvcc fatal|killed|no such file|cannot find|undefined reference",s,re.I)]
        print("\n--- CUDA 编译错误摘要 ---")
        for line in (faults[:12] or lines[-16:]):
            print(line[:550])
        raise RuntimeError(f"CUDA 扩展构建失败，退出码 {rc}。请把上面的错误摘要发给我。完整记录在 {log}。") from None


def download_weights():
    from huggingface_hub import snapshot_download
    # No token is written to Drive or passed to the inference process.
    token = os.environ.pop("D3_ENCODER_READ", "")
    for key, (repo, rev) in MODELS.items():
        dest = model_dir(key)
        files = ["*.safetensors", "*.json"]
        if key == "mask":
            files.append("*.py")
        print("缓存", repo, flush=True)
        try:
            snapshot_download(repo_id=repo, revision=rev, local_dir=dest, allow_patterns=files,
                              token=token if key == "dino3" else False, max_workers=3)
        except Exception as exc:
            raise RuntimeError(f"{repo} 下载失败 ({type(exc).__name__})，请确认权限、网络和存储空间。") from None


def setup(cuda_arch, cache, https):
    from google.colab import userdata
    try:
        token = userdata.get("HF_TOKEN")
    except Exception:
        token = None
    if not token:
        raise RuntimeError("请在左侧 Secrets 设置 HF_TOKEN 并为本笔记本启用访问，然后重新运行本单元。")
    # Resolve the gated file before compiling or downloading large public models.
    # Do not forward the authorization header to a redirected file-storage host.
    import requests
    repo, rev = MODELS["dino3"]
    try:
        response = requests.head(f"https://huggingface.co/{repo}/resolve/{rev}/model.safetensors",
                                 headers={"Authorization": "Bearer " + token}, allow_redirects=False, timeout=30)
        status = response.status_code
        response.close()
        del response
    except requests.RequestException:
        raise RuntimeError("无法访问 Hugging Face，请稍后重试。") from None
    if status not in (200, 302, 303, 307, 308):
        raise RuntimeError(f"DINOv3 权限预检未通过（HTTP {status}），请确认账号已获批并授予令牌读取受限模型的权限。")
    HOME.mkdir(exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for k in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME"):
        env.pop(k, None)
    env.update(DIRECT3D_CACHE=str(cache), HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
               HF_HUB_DISABLE_TELEMETRY="1", HF_HOME=str(HOME / "hf"), PYTHONUNBUFFERED="1",
               CUDA_HOME=str(CUDA), TORCH_CUDA_ARCH_LIST=cuda_arch, MAX_JOBS="1",
               PATH=f"{CUDA}/bin:{PYTHON.parent}:" + env["PATH"],
               LD_LIBRARY_PATH=f"{CUDA}/lib64:" + env.get("LD_LIBRARY_PATH", ""),
               PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")

    def run(*args, cwd=HOME, step=None, child_env=None):
        # Notebook output captures Python prints reliably, but not inherited child stderr.
        cmd=[str(s) for s in args]
        label=step or Path(cmd[0]).name
        tail=deque(maxlen=24)
        with subprocess.Popen(cmd,cwd=cwd,env=child_env or env,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace") as proc:
            for raw in proc.stdout:
                line=re.sub(r"hf_[A-Za-z0-9]{15,}","[redacted]",raw.rstrip())
                tail.append(line[:480])
                if line.startswith("缓存 "):
                    print(line,flush=True)
            code=proc.wait()
        if code:
            print("\n".join(tail),flush=True)
            raise RuntimeError(f"{label} 失败（退出码 {code}），请查看上面的详细输出。")

    if not UV.is_file():
        run(sys.executable, "-m", "pip", "install", "--quiet", "--target", HOME/"tools", "uv==0.9.18")
    if not PYTHON.is_file():
        run(UV, "venv", "--python", "3.12", "--seed", HOME/"env")
    for name, rev in CODE.items():
        folder = HOME / f"{name}-{rev}"
        if not (folder/"README.md").is_file():
            bundle = fetch(f"https://codeload.github.com/DreamTechAI/{name}/zip/{rev}", HOME/f"{name}-{rev}.zip")
            with zipfile.ZipFile(bundle) as z:
                z.extractall(HOME)
    direct = HOME / ("Direct3D-V3-" + CODE["Direct3D-V3"])
    vec = HOME / ("VecShape-" + CODE["VecShape"])
    env["PYTHONPATH"] = os.pathsep.join(map(str,(*native_paths(cuda_arch),direct,vec)))
    def pip(*args):
        run(UV, "pip", "install", "--python", PYTHON, *args)

    stamp = HOME / ("ready-cu128-r2-" + cuda_arch)
    if not stamp.exists() or not all(any(p.glob("*.so")) for p in native_paths(cuda_arch)):
        print("安装独立环境和 CUDA 扩展，首次启动需要下载依赖。", flush=True)
        CUDA.mkdir(exist_ok=True)
        for name, (version, sha) in CUDA_TOOLS.items():
            filename = f"{name}-linux-x86_64-{version}-archive.tar.xz"
            archive = fetch(f"https://developer.download.nvidia.com/compute/cuda/redist/{name}/linux-x86_64/{filename}", HOME/filename, sha)
            run("tar", "-xJf", archive, "--strip-components=1", "-C", CUDA)
        if not (CUDA/"lib64").exists():
            (CUDA/"lib64").symlink_to(CUDA/"lib", target_is_directory=True)
        pip("torch==2.8.0+cu128", "torchvision==0.23.0+cu128", "--index-url", "https://download.pytorch.org/whl/cu128")
        pip("setuptools==80.9.0", "wheel", "packaging", "psutil", "ninja", "numpy==2.2.6",
            "pillow", "trimesh>=4.5,<5", "pyfqmr", "transformers==4.57.6", "accelerate>=1.0",
            "huggingface-hub>=0.34,<1", "safetensors", "scikit-image>=0.22,<0.27",
            "timm>=1.0,<2", "kornia>=0.7", "einops>=0.8", "opencv-python-headless", "tqdm",
            "fastapi", "uvicorn", "python-multipart")
        if cuda_arch == "10.0":
            # FlashAttention 2 prebuilt packages are aimed at Ampere / Ada / Hopper.
            raise RuntimeError("请使用 A100、H100 或 L4 运行时。")
        wheel = fetch("https://github.com/Dao-AILab/flash-attention/releases/download/v2.8.3/" + FLASH_WHEEL,
                      HOME/FLASH_WHEEL, "f25da18657a87fc83dc1bfb8b7751b82246e9db355510226b674fd437c34b5fb")
        pip("--no-deps", wheel)
        build_extensions(env)
        run(PYTHON, "-c", "import torch, flash_attn, cudavoxelize, fillhole_cpp, vecshape, direct3d; from transformers import DINOv3ViTModel",
            step="独立环境加载 CUDA 扩展与模型依赖")
        stamp.write_text("ready")
    if https:
        binary = fetch("https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-linux-amd64",
                       HOME/"cloudflared", "758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2")
        binary.chmod(0o755)
    run(PYTHON, HOME/"bootstrap.py", child_env={**env, "D3_ENCODER_READ":token}, step="下载模型权重")
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    return env


if __name__ == "__main__":
    download_weights()
