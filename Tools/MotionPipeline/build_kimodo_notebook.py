"""Build the isolated Google Colab notebook `colab_kimodo_worker.ipynb`
from `colab_kimodo_server.py` so the Kimodo server source stays single-sourced in Git
and strictly isolated from HY-Motion (`transformers<5.0` vs Kimodo `transformers==5.1.0`).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER_PY = HERE / "colab_kimodo_server.py"
NOTEBOOK_OUT = HERE / "colab_kimodo_worker.ipynb"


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
            """# FPSGAME Colab Kimodo Motion Studio（隔离版 · NVIDIA Kimodo-SOMA-RP v1.2）

与现有 HY-Motion 工坊（`colab_motion_worker.ipynb`）**完全隔离**：
- 独立环境：`transformers==5.1.0` + `peft>=0.18`（不干扰 HY-Motion 的 `transformers<5.0`）
- 独立 Google Drive 桥接目录：`MyDrive/FPSGAME_KimodoBridge/`（不覆盖 HY-Motion 的 `session.json` 与队列）
- **T4（15–16 GB 显存）满血运行**：自动启用 4-bit NF4 FP16 加载 Llama-3-8B LLM2Vec（总显存 ~7.5–8.5 GB，普通 T4 内存也稳跑；L4/A100/H100 自动切全精度 BF16）

### 首次使用前置（仅做一次，免费、无需注册码）
1. 注册/登录 [Hugging Face](https://huggingface.co)（邮箱即可，免费无邀请码）。
2. 打开 [meta-llama/Meta-Llama-3-8B-Instruct](https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct) 点击 **Agree / Submit** 申请免费协议（通常几分钟内自动通过）。
3. 在 [Settings -> Access Tokens](https://huggingface.co/settings/tokens) 新建一个 **Read** Token（`hf_...`）。
4. 推荐填入 Colab 左侧钥匙图标 **Secrets**，名称填 `HF_TOKEN` 并开启 Notebook 访问权限（或写入 Google Drive `FPSGAME_KimodoBridge/config/hf_token.txt`）。

### 一键启动方式
1. 菜单栏 **代码执行程序 (Runtime) -> 更改运行时类型 -> T4 / L4 / A100 GPU**。
2. 点击 **全部运行 (Run all)**。
3. 本机客户端自动直连：`python Tools/MotionPipeline/colab_motion_client.py --worker kimodo health`
"""
        ),
        code_cell(
            """#@title 1. 检查 GPU/内存、挂载 Google Drive、读取 HF_TOKEN 并初始化隔离 Token
import os, secrets, torch
from pathlib import Path
from google.colab import drive

drive.mount('/content/drive', force_remount=False)

BRIDGE_DIR = Path('/content/drive/MyDrive/FPSGAME_KimodoBridge')
for sub in ('config', 'inbox', 'outbox', 'processed', 'failed', 'refs'):
    (BRIDGE_DIR / sub).mkdir(parents=True, exist_ok=True)

TOKEN_FILE = BRIDGE_DIR / 'config' / 'token.txt'
if TOKEN_FILE.exists() and TOKEN_FILE.read_text(encoding='utf-8').strip():
    WORKER_TOKEN = TOKEN_FILE.read_text(encoding='utf-8').strip()
else:
    WORKER_TOKEN = secrets.token_urlsafe(32)
    TOKEN_FILE.write_text(WORKER_TOKEN, encoding='utf-8')

os.environ['KIMODO_WORKER_TOKEN'] = WORKER_TOKEN
os.environ['DRIVE_BRIDGE_DIR'] = str(BRIDGE_DIR)
os.environ['KIMODO_WORK_DIR'] = '/content/kimodo_worker_jobs'
os.environ['TEXT_ENCODER_MODE'] = 'local'

# Load HF_TOKEN (Priority: Colab Secrets > Drive config/hf_token.txt > Env)
hf_tok = os.environ.get('HF_TOKEN', '').strip()
if not hf_tok:
    try:
        from google.colab import userdata
        hf_tok = (userdata.get('HF_TOKEN') or '').strip()
        if hf_tok:
            print('HF_TOKEN loaded from Colab Secrets.')
    except Exception:
        pass
if not hf_tok:
    hf_file = BRIDGE_DIR / 'config' / 'hf_token.txt'
    if hf_file.exists():
        hf_tok = hf_file.read_text(encoding='utf-8').strip()
        if hf_tok:
            print(f'HF_TOKEN loaded from {hf_file}.')

if hf_tok:
    os.environ['HF_TOKEN'] = hf_tok
    os.environ['HUGGING_FACE_HUB_TOKEN'] = hf_tok
    print(f'HF_TOKEN ready (prefix: {hf_tok[:6]}...)')
else:
    print('WARNING: 未检测到 HF_TOKEN！Kimodo 文本编码器依赖门禁模型 meta-llama/Meta-Llama-3-8B-Instruct。')
    print('  -> 请在 Colab 左侧 Secrets 添加 HF_TOKEN，或在 Drive 创建 FPSGAME_KimodoBridge/config/hf_token.txt。')

CACHE_MODELS_ON_DRIVE = False #@param {type:"boolean"}
TEXT_ENCODER_MODE = "auto" #@param ["auto", "nf4", "cpu", "full"]
os.environ['KIMODO_TEXT_ENCODER_MODE'] = TEXT_ENCODER_MODE

if CACHE_MODELS_ON_DRIVE:
    hf_cache = BRIDGE_DIR / 'hf_cache'
    hf_cache.mkdir(parents=True, exist_ok=True)
    os.environ['HF_HOME'] = str(hf_cache)
    os.environ['HUGGINGFACE_CACHE_DIR'] = str(hf_cache)
    print(f'HF_HOME -> {hf_cache}')

ram_gb = 0.0
try:
    with open('/proc/meminfo', 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('MemTotal:'):
                ram_gb = int(line.split()[1]) / (1024 * 1024)
                break
except Exception:
    pass

if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    vram_gb = p.total_memory / (1024**3)
    print(f'GPU Ready: {p.name} | VRAM: {vram_gb:.1f} GB | SM: {p.major}.{p.minor} | BF16: {p.major >= 8} | RAM: {ram_gb:.1f} GB')
    if vram_gb < 22.0:
        if TEXT_ENCODER_MODE in ('auto', 'nf4'):
            print(f'INFO: 检测到 {vram_gb:.1f} GB 显存（T4 模式），将自动启用 4-bit NF4 FP16 加载 Llama-3-8B LLM2Vec，满血运行 Kimodo-SOMA-RP-v1.2（约 7.5-8.5 GB 显存）。')
        elif TEXT_ENCODER_MODE == 'cpu' and ram_gb < 20.0:
            print(f'WARNING: 当前选择 CPU 卸载模式但系统内存仅 {ram_gb:.1f} GB，可能 OOM；建议改为 auto/nf4 或开启 High-RAM。')
else:
    print('WARNING: 未检测到 GPU！请在菜单「代码执行程序 -> 更改运行时类型」切换为 T4 / L4 / A100 GPU。')

print(f'Isolated Drive Bridge Ready: {BRIDGE_DIR}')
print(f'Worker Token stored securely in: {TOKEN_FILE} (prefix: {WORKER_TOKEN[:6]}...)')
""",
            form_view=True,
        ),
        code_cell(
            r"""#@title 2. 安装 Kimodo v1.2 隔离依赖（transformers==5.1.0 + NF4 + MotionCorrection + Cloudflare Tunnel）
import os, stat, subprocess, sys, urllib.request
from pathlib import Path

BUILD_MOTION_CORRECTION = True #@param {type:"boolean"}
PREFETCH_SOMA_V12 = True #@param {type:"boolean"}
PREFETCH_SOMA_ARDY_V12 = False #@param {type:"boolean"}

def run_cmd(cmd, check=True):
    print('>>', cmd, flush=True)
    res = subprocess.run(cmd, shell=True)
    if check and res.returncode != 0:
        raise RuntimeError(f'Command failed ({res.returncode}): {cmd}')
    return res.returncode

# 1. Server + Kimodo strict dependencies (keep Colab native CUDA torch intact!)
run_cmd(
    'pip install -q fastapi "uvicorn[standard]" python-multipart httpx '
    '"transformers==5.1.0" "peft>=0.18" accelerate '
    'hydra-core omegaconf einops scipy pillow trimesh bvhio huggingface_hub safetensors tqdm pydantic'
)

import torch as _torch_chk
_vram_gb = (_torch_chk.cuda.get_device_properties(0).total_memory / (1024**3)) if _torch_chk.cuda.is_available() else 0.0
_te_mode = os.environ.get('KIMODO_TEXT_ENCODER_MODE', 'auto').lower()
if _te_mode == 'nf4' or (_te_mode == 'auto' and 0.0 < _vram_gb < 22.0):
    print(f'[AutoT4] Detected {_vram_gb:.1f} GB GPU -> installing bitsandbytes for 4-bit NF4 LLM2Vec...', flush=True)
    run_cmd('pip install -q -U bitsandbytes')

# 2. Clone nv-tlabs/kimodo and install editable with --no-deps (prevents overriding torch/gradio conflicts)
repo_dir = Path('/content/kimodo')
if not repo_dir.exists():
    run_cmd('git clone --depth 1 https://github.com/nv-tlabs/kimodo.git /content/kimodo')
run_cmd('pip install -q --no-deps --no-build-isolation -e /content/kimodo')

# 3. Optional C++ MotionCorrection extension (enables NVIDIA built-in foot-skate post-processing)
if BUILD_MOTION_CORRECTION and (repo_dir / 'MotionCorrection' / 'setup.py').exists():
    print('Building optional C++ MotionCorrection extension (for Kimodo foot-skate cleanup)...', flush=True)
    rc_mc = run_cmd('pip install -q --no-build-isolation -e /content/kimodo/MotionCorrection', check=False)
    if rc_mc != 0:
        print('INFO: MotionCorrection build skipped/failed — worker will run cleanly with post_processing=False (Blender IK still locks feet).', flush=True)

# 4. Pre-download commercial-ready Kimodo-SOMA-RP-v1.2 checkpoint & verify Llama-3 HF access
from huggingface_hub import HfApi, snapshot_download
hf_tok = os.environ.get('HF_TOKEN') or None

if PREFETCH_SOMA_V12:
    print('Prefetching nvidia/Kimodo-SOMA-RP-v1.2 (NVIDIA Open Model License)...', flush=True)
    snapshot_download('nvidia/Kimodo-SOMA-RP-v1.2', token=hf_tok)
if PREFETCH_SOMA_ARDY_V12:
    print('Prefetching nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2...', flush=True)
    snapshot_download('nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2', token=hf_tok)

try:
    HfApi(token=hf_tok).model_info('meta-llama/Meta-Llama-3-8B-Instruct', token=hf_tok)
    print('[OK]   HuggingFace access verified for meta-llama/Meta-Llama-3-8B-Instruct')
except Exception as exc:
    print(f'[WARN] Cannot access meta-llama/Meta-Llama-3-8B-Instruct yet: {exc}')
    print('       请在 https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct 同意协议，并在 Colab Secrets 配置 HF_TOKEN 后重跑 Cell 1。')

# 5. Install cloudflared static binary (no account required for quick tunnels)
cf_bin = '/usr/local/bin/cloudflared'
if not os.path.exists(cf_bin):
    print('Downloading cloudflared...', flush=True)
    urllib.request.urlretrieve(
        'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64',
        cf_bin,
    )
    os.chmod(cf_bin, os.stat(cf_bin).st_mode | stat.S_IEXEC)

print('\n=== Kimodo Worker Verification ===')
if '/content/kimodo' not in sys.path:
    sys.path.insert(0, '/content/kimodo')
checks = [
    ('transformers==5.1.0', 'import transformers; assert transformers.__version__ == "5.1.0", transformers.__version__'),
    ('kimodo load_model & SOMASkeleton77', 'from kimodo import load_model; from kimodo.skeleton import SOMASkeleton77'),
    ('peft & bvhio', 'import peft, bvhio'),
    ('bitsandbytes (for T4 NF4)', 'import bitsandbytes'),
    ('motion_correction (optional C++ postprocess)', 'from motion_correction import motion_postprocess'),
]
for label, stmt in checks:
    try:
        exec(stmt, {})
        print(f'  [OK]   {label}')
    except Exception as exc:
        print(f'  [OPT/WARN] {label} -> {type(exc).__name__}: {exc}')
print('Kimodo dependencies & cloudflared ready.')
""",
            form_view=True,
        ),
        code_cell(
            "%%writefile /content/colab_kimodo_server.py\n" + server_src,
            form_view=False,
        ),
        code_cell(
            r"""#@title 3. 启动 Kimodo Worker 服务（端口 8767）+ 自动重连 HTTPS 隧道 + 独立 Drive 队列守护
import os, re, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

PORT = 8767 #@param {type:"integer"}
PRELOAD_ENGINE = "kimodo_soma" #@param ["kimodo_soma", "kimodo_soma_ardy", ""]
ENABLE_CLOUDFLARE_TUNNEL = True #@param {type:"boolean"}

if 'KIMODO_WORKER_TOKEN' not in os.environ:
    raise RuntimeError('KIMODO_WORKER_TOKEN missing — please run Cell 1 first!')

TUNNEL_FILE = Path('/content/kimodo_worker_tunnel_url.txt')
LOG_FILE = Path('/content/kimodo_worker_server.log')
BRIDGE_DIR = Path(os.environ.get('DRIVE_BRIDGE_DIR', '/content/drive/MyDrive/FPSGAME_KimodoBridge'))
os.environ['TUNNEL_URL_FILE'] = str(TUNNEL_FILE)
TUNNEL_FILE.unlink(missing_ok=True)

subprocess.run('pkill -f "colab_kimodo_server:app" || true', shell=True)
subprocess.run('pkill -f "cloudflared tunnel" || true', shell=True)
time.sleep(1.0)

server_env = os.environ.copy()
server_env['PYTHONPATH'] = '/content:/content/kimodo' + (':' + server_env['PYTHONPATH'] if server_env.get('PYTHONPATH') else '')
server_cwd = '/content/kimodo' if os.path.isdir('/content/kimodo') else '/content'
server_log = open(LOG_FILE, 'w', encoding='utf-8')
server_proc = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'colab_kimodo_server:app', '--host', '127.0.0.1', '--port', str(PORT), '--log-level', 'info'],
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
        raise RuntimeError(f'FastAPI Kimodo worker exited with code {server_proc.returncode}')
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
    raise RuntimeError('FastAPI Kimodo worker timed out starting (>60s).')

print(f'Local FastAPI Kimodo worker online at http://127.0.0.1:{PORT}', flush=True)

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
                print(f'COLAB KIMODO TUNNEL READY: {url}', flush=True)
                print('Drive FPSGAME_KimodoBridge/session.json will sync within 20s.', flush=True)
                print('=' * 72, flush=True)
        proc.wait()
        if not stop_flag:
            print('[Tunnel] cloudflared exited, reconnecting in 5s...', flush=True)
            time.sleep(5)

if ENABLE_CLOUDFLARE_TUNNEL:
    threading.Thread(target=run_tunnel_forever, daemon=True).start()

def preload_worker():
    token = os.environ['KIMODO_WORKER_TOKEN']
    eng = PRELOAD_ENGINE.strip()
    if not eng:
        return
    try:
        print(f'Preloading Kimodo engine in background: {eng} (downloads Llama-3-8B LLM2Vec + Kimodo-SOMA-RP-v1.2)...', flush=True)
        req = urllib.request.Request(
            f'http://127.0.0.1:{PORT}/v1/engines/{eng}/load',
            method='POST',
            headers={'Authorization': f'Bearer {token}'},
        )
        with urllib.request.urlopen(req, timeout=1200) as r:
            print(f'Preloaded {eng} OK:', r.read().decode('utf-8'), flush=True)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode('utf-8', errors='replace')
        print(f'Preload {eng} HTTP {exc.code}: {body[:1600]}', flush=True)
    except Exception as exc:
        print(f'Preload {eng} skipped/warn: {exc}', flush=True)

if PRELOAD_ENGINE.strip():
    threading.Thread(target=preload_worker, daemon=True).start()

print('Kimodo Motion Worker is running (HTTP Tunnel + Isolated Google Drive Queue). Keep this cell running.', flush=True)
try:
    while server_proc.poll() is None:
        time.sleep(10)
except KeyboardInterrupt:
    stop_flag = True
    server_proc.terminate()
    print('Kimodo Motion Worker stopped.')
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
                "gpuType": "T4",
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
        ast.parse(code_src, filename=f"colab_kimodo_worker.ipynb:cell_{idx}")

    NOTEBOOK_OUT.write_text(json.dumps(nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {NOTEBOOK_OUT} ({NOTEBOOK_OUT.stat().st_size} bytes, all code cells AST-verified)")


if __name__ == "__main__":
    build()
