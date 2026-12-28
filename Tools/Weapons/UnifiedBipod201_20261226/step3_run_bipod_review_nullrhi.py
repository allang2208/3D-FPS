r"""Step 3: Run live UE 5.8 -NullRHI C++ regression `fps.m24.ReviewBipod` (covering all 6 unified QJB-201 bipod platforms,
server authority, mounted reload stabilization, and default no-bipod checks) and verify 0 failures!
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\UnifiedBipod201_20261226\Audit\bipod_review_20261226.json")
OUT.parent.mkdir(parents=True, exist_ok=True)
if OUT.exists():
    OUT.unlink()

u.SystemLibrary.execute_console_command(None, f"fps.m24.ReviewBipod {OUT}")
assert OUT.exists(), f"Review output not written: {OUT}"
rep = json.loads(OUT.read_text(encoding="utf-8"))
cases = rep.get("cases", [])
fails = [c["name"] for c in cases if not c.get("pass")]
u.log(f"BIPOD_REVIEW_TOTAL={len(cases)} FAILURES={rep.get('failures')} FAILED_NAMES={fails}")
if rep.get("failures", 1) != 0:
    raise SystemExit(1)
