"""Build the self-contained Google Colab notebook `colab_motion_worker.ipynb`
from `colab_motion_server.py` so the server source stays single-sourced in Git.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER_PY = HERE / "colab_motion_server.py"
NOTEBOOK_OUT = HERE / "colab_motion_worker.ipynb"


def md_cell(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.rstrip("\n").splitlines()],
    }


def code_cell(code: str, form_view: bool = False) -> dict:
    meta = {"cellView": "form"} if form_view else {}
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": meta,
        "outputs": [],
        "source": [line + "\n" for line in code.rstrip("\n").splitlines()],
    }


def build() -> None:
    server_src = SERVER_PY.read_text(encoding="utf-8")

    cells = [
        md_cell(
            """# FPSGAME Colab Ultra Motion Studio (自动 3D 动作生成工作流服务端)

适用于 **Google Colab Ultra / Pro+ (推荐 A100 40/80GB 或 H100；L4 24GB 可运行 `hymotion_lite`)**。

### 一键启动方式
1. 菜单栏选择 **代码执行程序 (Runtime) -> 更改运行时类型 -> A100 / H100 GPU**（Ultra 会员可开启「后台执行」）。
2. 点击 **全部运行 (Run all)**。
3. 首次挂载 Google Drive 后，会自动在 `MyDrive/FPSGAME_MotionBridge/` 生成鉴权 Token 与实时隧道地址 `session.json`。
4. 本地 Agent 自动读取最新隧道地址并直连（失败自动回退 Google Drive 队列），**无需手动复制 URL**。

### 内置引擎一览
- **纯文字 → 3D 骨骼动作（零参考视频，主力）**：
  - `hymotion_1b`（默认，腾讯开源 HY-Motion 1.0 1.0B Flow Matching DiT，适合 A100/H100）
  - `hymotion_lite`（轻量版 0.46B，速度更快，适合 L4 24GB 或快速探索）
  - 每次自动导出标准化 SMPL-H `.npz` + 通用 `.bvh` + 交互式 3D `.html` 预览（若安装 `fbxsdkpy` 同步导出 `.fbx`）。
- **视频 → 3D 动捕（可选扩展，默认关闭节省启动时间）**：
  - `flowhmr`（在 Cell 2 勾选 `INSTALL_FLOWHMR` 开启）
"""
        ),
        code_cell(
            """#@title 1. 检查 GPU、挂载 Google Drive 并初始化持久化 Token
import os, secrets, torch
from pathlib import Path
from google.colab import drive

drive.mount('/content/drive', force_remount=False)

BRIDGE_DIR = Path('/content/drive/MyDrive/FPSGAME_MotionBridge')
for sub in ('config', 'inbox', 'outbox', 'processed', 'failed', 'refs'):
    (BRIDGE_DIR / sub).mkdir(parents=True, exist_ok=True)

TOKEN_FILE = BRIDGE_DIR / 'config' / 'token.txt'
if TOKEN_FILE.exists() and TOKEN_FILE.read_text(encoding='utf-8').strip():
    WORKER_TOKEN = TOKEN_FILE.read_text(encoding='utf-8').strip()
else:
    WORKER_TOKEN = secrets.token_urlsafe(32)
    TOKEN_FILE.write_text(WORKER_TOKEN, encoding='utf-8')

os.environ['MOTION_WORKER_TOKEN'] = WORKER_TOKEN
os.environ['DRIVE_BRIDGE_DIR'] = str(BRIDGE_DIR)
os.environ['MOTION_WORK_DIR'] = '/content/motion_worker_jobs'
os.environ['USE_HF_MODELS'] = '1'

# Optional HF_TOKEN from Colab Secrets (accelerates HuggingFace downloads / raises rate limits)
try:
    from google.colab import userdata
    hf_tok = userdata.get('HF_TOKEN')
    if hf_tok:
        os.environ['HF_TOKEN'] = hf_tok.strip()
        print('HF_TOKEN loaded from Colab Secrets.')
except Exception:
    pass

CACHE_MODELS_ON_DRIVE = False #@param {type:"boolean"}
if CACHE_MODELS_ON_DRIVE:
    hf_cache = BRIDGE_DIR / 'hf_cache'
    hf_cache.mkdir(parents=True, exist_ok=True)
    os.environ['HF_HOME'] = str(hf_cache)
    os.environ['HYMOTION_CKPT_ROOT'] = str(BRIDGE_DIR / 'ckpts' / 'tencent')
    print(f'HF_HOME -> {hf_cache}')
else:
    os.environ['HYMOTION_CKPT_ROOT'] = '/content/HY-Motion-1.0/ckpts/tencent'

if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    vram_gb = p.total_memory / (1024**3)
    print(f'GPU Ready: {p.name} | VRAM: {vram_gb:.1f} GB | BF16: {p.major >= 8}')
    if vram_gb < 22.0:
        print('WARNING: HY-Motion 1.0 需要 >=24GB 显存，请在菜单「更改运行时类型」切换到 A100 (40/80GB) 或 L4 (24GB)。')
else:
    print('WARNING: 未检测到 GPU！请在菜单「代码执行程序 -> 更改运行时类型」切换为 A100 / H100 / L4 GPU。')

print(f'Drive Bridge Ready: {BRIDGE_DIR}')
print(f'Token stored securely in: {TOKEN_FILE} (prefix: {WORKER_TOKEN[:6]}...)')
""",
            form_view=True,
        ),
        code_cell(
            r"""#@title 2. 安装 HY-Motion 1.0 依赖与 Cloudflare Tunnel（保留 Colab 原生 CUDA PyTorch）
import os, stat, subprocess, urllib.request
from pathlib import Path

INSTALL_HYMOTION = True #@param {type:"boolean"}
DOWNLOAD_HYMOTION_1B = True #@param {type:"boolean"}
DOWNLOAD_HYMOTION_LITE = False #@param {type:"boolean"}
TRY_INSTALL_FBXSDK = True #@param {type:"boolean"}
INSTALL_FLOWHMR = False #@param {type:"boolean"}

def run_cmd(cmd, check=True):
    print('>>', cmd, flush=True)
    res = subprocess.run(cmd, shell=True)
    if check and res.returncode != 0:
        raise RuntimeError(f'Command failed ({res.returncode}): {cmd}')
    return res.returncode

# Core server + HY-Motion deps (keep Colab native CUDA torch intact!)
run_cmd(
    'pip install -q fastapi "uvicorn[standard]" python-multipart httpx '
    'huggingface_hub accelerate diffusers "transformers>=4.51,<5.0" '
    'torchdiffeq einops safetensors transforms3d PyYAML omegaconf scipy'
)

if INSTALL_HYMOTION:
    run_cmd('apt-get -qq -y install git-lfs > /dev/null 2>&1 && git lfs install', check=False)
    repo_dir = Path('/content/HY-Motion-1.0')
    if not repo_dir.exists():
        run_cmd('git clone --depth 1 -b master https://github.com/Tencent-Hunyuan/HY-Motion-1.0.git /content/HY-Motion-1.0')
    run_cmd('cd /content/HY-Motion-1.0 && git lfs pull', check=False)

    if TRY_INSTALL_FBXSDK:
        # Optional Autodesk FBX SDK wheel; if incompatible with Colab Python version, pipeline cleanly uses NPZ + BVH
        run_cmd(
            'pip install -q --extra-index-url https://gitlab.inria.fr/api/v4/projects/18692/packages/pypi/simple fbxsdkpy',
            check=False,
        )

    from huggingface_hub import snapshot_download
    ckpt_root = Path(os.environ.get('HYMOTION_CKPT_ROOT', '/content/HY-Motion-1.0/ckpts/tencent'))
    ckpt_root.mkdir(parents=True, exist_ok=True)
    hf_tok = os.environ.get('HF_TOKEN') or None

    if DOWNLOAD_HYMOTION_1B and not (ckpt_root / 'HY-Motion-1.0' / 'latest.ckpt').exists():
        print('Downloading HY-Motion-1.0 (1.0B) checkpoint...', flush=True)
        snapshot_download('tencent/HY-Motion-1.0', allow_patterns=['HY-Motion-1.0/*'], local_dir=str(ckpt_root), token=hf_tok)
    if DOWNLOAD_HYMOTION_LITE and not (ckpt_root / 'HY-Motion-1.0-Lite' / 'latest.ckpt').exists():
        print('Downloading HY-Motion-1.0-Lite (0.46B) checkpoint...', flush=True)
        snapshot_download('tencent/HY-Motion-1.0', allow_patterns=['HY-Motion-1.0-Lite/*'], local_dir=str(ckpt_root), token=hf_tok)

if INSTALL_FLOWHMR:
    if not os.path.exists('/content/flowhmr'):
        run_cmd('git clone --depth 1 https://github.com/flowhmr/flowhmr.git /content/flowhmr', check=False)

# Install cloudflared static binary (no account required for quick tunnels)
cf_bin = '/usr/local/bin/cloudflared'
if not os.path.exists(cf_bin):
    print('Downloading cloudflared...', flush=True)
    urllib.request.urlretrieve(
        'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64',
        cf_bin,
    )
    os.chmod(cf_bin, os.stat(cf_bin).st_mode | stat.S_IEXEC)

print('\n=== Motion Engine Verification ===')
import sys
if '/content/HY-Motion-1.0' not in sys.path:
    sys.path.insert(0, '/content/HY-Motion-1.0')
checks = [
    ('HY-Motion T2MRuntime', 'from hymotion.utils.t2m_runtime import T2MRuntime'),
    ('FBX SDK (optional; NPZ+BVH always available)', 'import fbx'),
    ('torchdiffeq / transforms3d', 'import torchdiffeq, transforms3d'),
]
for label, stmt in checks:
    try:
        exec(stmt, {})
        print(f'  [OK]   {label}')
    except Exception as exc:
        print(f'  [OPT/MISS] {label} -> {type(exc).__name__}: {exc}')
print('Dependencies & cloudflared ready.')
""",
            form_view=True,
        ),
        code_cell(
            "%%writefile /content/colab_motion_server.py\n" + server_src,
            form_view=False,
        ),
        code_cell(
            r"""#@title 3. 启动动作 Worker 服务 + 自动重连 HTTPS 隧道 + Drive 队列守护
import os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path

PORT = 8766 #@param {type:"integer"}
PRELOAD_ENGINE = "hymotion_1b" #@param ["hymotion_1b", "hymotion_lite", ""]
ENABLE_CLOUDFLARE_TUNNEL = True #@param {type:"boolean"}

if 'MOTION_WORKER_TOKEN' not in os.environ:
    raise RuntimeError('MOTION_WORKER_TOKEN missing — please run Cell 1 first!')

TUNNEL_FILE = Path('/content/motion_worker_tunnel_url.txt')
LOG_FILE = Path('/content/motion_worker_server.log')
BRIDGE_DIR = Path(os.environ.get('DRIVE_BRIDGE_DIR', '/content/drive/MyDrive/FPSGAME_MotionBridge'))
os.environ['TUNNEL_URL_FILE'] = str(TUNNEL_FILE)
TUNNEL_FILE.unlink(missing_ok=True)

subprocess.run('pkill -f "colab_motion_server:app" || true', shell=True)
subprocess.run('pkill -f "cloudflared tunnel" || true', shell=True)
time.sleep(1.0)

server_env = os.environ.copy()
server_env['PYTHONPATH'] = '/content:/content/HY-Motion-1.0' + (':' + server_env['PYTHONPATH'] if server_env.get('PYTHONPATH') else '')
server_cwd = '/content/HY-Motion-1.0' if os.path.isdir('/content/HY-Motion-1.0') else '/content'
server_log = open(LOG_FILE, 'w', encoding='utf-8')
server_proc = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'colab_motion_server:app', '--host', '127.0.0.1', '--port', str(PORT), '--log-level', 'info'],
    cwd=server_cwd,
    stdout=server_log,
    stderr=subprocess.STDOUT,
    env=server_env,
)

for _ in range(120):
    if server_proc.poll() is not None:
        server_log.flush()
        err_text = LOG_FILE.read_text(encoding='utf-8', errors='replace') if LOG_FILE.exists() else '(no log)'
        if BRIDGE_DIR.exists():
            (BRIDGE_DIR / 'last_error.log').write_text(err_text, encoding='utf-8')
        print('=== FastAPI startup log ===\n' + err_text[-3000:], flush=True)
        raise RuntimeError(f'FastAPI motion worker exited with code {server_proc.returncode}')
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/v1/ping', timeout=2) as r:
            if r.status == 200:
                break
    except Exception:
        time.sleep(0.5)
else:
    server_log.flush()
    err_text = LOG_FILE.read_text(encoding='utf-8', errors='replace') if LOG_FILE.exists() else '(no log)'
    if BRIDGE_DIR.exists():
        (BRIDGE_DIR / 'last_error.log').write_text(err_text, encoding='utf-8')
    print('=== FastAPI startup log ===\n' + err_text[-3000:], flush=True)
    raise RuntimeError('FastAPI motion worker timed out starting (>60s).')

print(f'Local FastAPI motion worker online at http://127.0.0.1:{PORT}', flush=True)

stop_flag = False
url_re = re.compile(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com')

def run_tunnel_forever():
    while not stop_flag:
        proc = subprocess.Popen(
            ['/usr/local/bin/cloudflared', 'tunnel', '--url', f'http://127.0.0.1:{PORT}', '--no-autoupdate'],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        announced = False
        for line in proc.stdout:
            m = url_re.search(line)
            if m and not announced:
                url = m.group(0)
                TUNNEL_FILE.write_text(url, encoding='utf-8')
                announced = True
                print('=' * 72, flush=True)
                print(f'COLAB MOTION TUNNEL READY: {url}', flush=True)
                print('Drive session.json will sync this URL automatically within 20s.', flush=True)
                print('=' * 72, flush=True)
        proc.wait()
        if not stop_flag:
            print('[Tunnel] cloudflared exited, reconnecting in 5s...', flush=True)
            time.sleep(5)

if ENABLE_CLOUDFLARE_TUNNEL:
    threading.Thread(target=run_tunnel_forever, daemon=True).start()

def preload_worker():
    token = os.environ['MOTION_WORKER_TOKEN']
    eng = PRELOAD_ENGINE.strip()
    if not eng:
        return
    try:
        print(f'Preloading motion engine in background: {eng} (first run downloads CLIP + Qwen3-8B)...', flush=True)
        req = urllib.request.Request(
            f'http://127.0.0.1:{PORT}/v1/engines/{eng}/load',
            method='POST',
            headers={'Authorization': f'Bearer {token}'},
        )
        with urllib.request.urlopen(req, timeout=900) as r:
            print(f'Preloaded {eng} OK:', r.read().decode('utf-8'), flush=True)
    except Exception as exc:
        print(f'Preload {eng} skipped/warn: {exc}', flush=True)

if PRELOAD_ENGINE.strip():
    threading.Thread(target=preload_worker, daemon=True).start()

print('Motion Worker is running (HTTP Tunnel + Google Drive Queue). Keep this cell running.', flush=True)
try:
    while server_proc.poll() is None:
        time.sleep(10)
except KeyboardInterrupt:
    stop_flag = True
    server_proc.terminate()
    print('Motion Worker stopped.')
""",
            form_view=True,
        ),
    ]

    nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {
                "provenance": [],
                "gpuType": "A100",
                "machine_shape": "hm",
            },
            "kernelspec": {
                "name": "python3",
                "display_name": "Python 3",
            },
            "language_info": {
                "name": "python",
            },
            "accelerator": "GPU",
        },
        "cells": cells,
    }

    for idx, cell in enumerate(cells):
        if cell["cell_type"] != "code":
            continue
        code_src = "".join(cell["source"])
        if code_src.startswith("%%writefile"):
            code_src = "\n".join(code_src.splitlines()[1:])
        ast.parse(code_src, filename=f"colab_motion_worker.ipynb:cell_{idx}")

    NOTEBOOK_OUT.write_text(json.dumps(nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {NOTEBOOK_OUT} ({NOTEBOOK_OUT.stat().st_size} bytes, all code cells AST-verified)")


if __name__ == "__main__":
    build()
