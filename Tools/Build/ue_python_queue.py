"""One queue entry for UE Python commandlets. Never wait from inside an engine process."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

TOOLS = Path(__file__).resolve().parent
QUEUE = TOOLS.parents[1] / "Saved/BuildEditor/QueueV2"


def require_ue_ticket(script, *, writes=True):
    """Fail before touching packages if an old direct -script launch skipped admission."""
    ticket = os.getenv("FPSGAME_QUEUE_BATCH", "")
    if re.fullmatch(r"\d{19}-[a-f0-9]{32}", ticket):
        live = QUEUE / "Leases" / (ticket + ".live")
        batch = QUEUE / "Batches" / (ticket + ".json")
        result = QUEUE / "Results" / (ticket + ".json")
        if live.is_file() and batch.is_file() and not result.exists():
            data = json.loads(batch.read_text(encoding="utf-8-sig"))
            kinds = {"Commandlet", "Package"} if writes else {"Commandlet", "Package", "Review"}
            if data.get("Id") == ticket and data.get("Kind") in kinds:
                return
    raise RuntimeError(
        f"Missing FPSGAME admission for {Path(script).name}. "
        "Queue the launch with Tools/Build/Invoke-UEPython.ps1 before opening UE. "
        "Do not wait or re-launch from inside the editor."
    )


def launch_ue(script, *options, engine_root=None, project=None):
    """For normal Python launchers. Use one process for one UE operation."""
    if "unreal" in sys.modules or Path(sys.executable).name.lower().startswith("unrealeditor"):
        raise RuntimeError("Use require_ue_ticket inside UE; never queue from a loaded module")
    shell = shutil.which("pwsh.exe") or shutil.which("powershell.exe")
    if not shell:
        raise RuntimeError("PowerShell not found")
    command = [shell, "-NoProfile", "-NonInteractive", "-File",
               str(TOOLS / "Invoke-UEPython.ps1"), "-ScriptPath", str(Path(script).resolve())]
    if engine_root:
        command.extend(["-EngineRoot", str(engine_root)])
    if project:
        command.extend(["-ProjectFile", str(project)])
    env = os.environ.copy()
    if options:
        env["FPSGAME_UEPY_OPTIONS"] = json.dumps(options)
        command.append("-FromPython")
    return subprocess.run(command, env=env, creationflags=subprocess.CREATE_NO_WINDOW).returncode
