import unreal as u
ok=u.CrimsonAntlerMoth.run_headless_gameplay_audit()
u.log(f'[MOTH_R7] PYTHON_RETURN={ok}')
if not ok:
    raise RuntimeError('Moth R7 combat checks failed')
