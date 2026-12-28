"""Admission adapter for standalone foreground Python launchers, never for in-editor code."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run_queued(kind, script, *, required_mb=8192):
    """Re-enter once under the shared PowerShell lease with the same argv and working directory."""
    outer = os.environ.get("FPSGAME_QUEUE_BATCH", "")
    queue = HERE.parents[1] / "Saved/BuildEditor/QueueV2"
    if re.fullmatch(r"\d{19}-[0-9a-f]{32}", outer) and (queue / "Leases" / (outer + ".live")).is_file():
        if (queue / "Batches" / (outer + ".json")).is_file() and not (queue / "Results" / (outer + ".json")).exists():
            return
    if os.environ.get("FPSGAME_QUEUE_PY_CHILD") == str(Path(script).resolve()):
        raise RuntimeError("Parent queue lease disappeared before launch")
    shell = shutil.which("pwsh.exe") or shutil.which("powershell.exe")
    if not shell:
        raise RuntimeError("Missing PowerShell for FPSGAME work queue")
    script = str(Path(script).resolve())
    env = os.environ.copy()
    env["FPSGAME_QUEUE_PY_REQUEST"] = json.dumps(
        {"Python": sys.executable, "Arguments": ["-B", "-u", script, *sys.argv[1:]]}
    )
    result = subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-File", str(HERE / "Invoke-QueuedTask.ps1"),
         "-PythonRequest", "-Kind", kind, "-Label", script, "-RequiredMB", str(required_mb)],
        env=env, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    raise SystemExit(result.returncode)
