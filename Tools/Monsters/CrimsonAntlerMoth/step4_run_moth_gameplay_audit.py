import sys, unreal as u
ok = u.CrimsonAntlerMoth.run_headless_gameplay_audit()
u.log(f"[MOTH-AUDIT] PYTHON_RETURN={ok}")
if not ok:
    sys.exit(1)
