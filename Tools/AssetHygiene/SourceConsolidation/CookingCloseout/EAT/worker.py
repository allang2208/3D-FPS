"""Offline single-stage worker. Every project read belongs to the current scratch directory."""
import json
import os
from pathlib import Path
import runpy
import sys

area = Path.cwd().resolve()
if area.parent.name != 'CookEat-01a2cd38' or Path(__file__).resolve().parent != area:
    raise RuntimeError('Run rebuild.py in the FPSGAME root')
mode = sys.argv[-1]
scripts = {
    'fit':'fit_bowl_spoon_hands.py', 'animation':'author_bowl_spoon_eat_3p.py',
    'textures':'author_eating_spoon.py', 'mesh':'author_eating_spoon.py'}
script = area/'Tools/CookingWorkbench'/scripts[mode]
prefixes = [Path(sys.executable).resolve().parent, Path(sys.base_prefix).resolve()]
if mode == 'mesh':
    import bpy
    prefixes.append(Path(bpy.app.binary_path).resolve().parent)
trace = {'reads':set(),'writes':set()}
blocked = []
denied_processes = []

def guard(kind,args):
    if kind == 'subprocess.Popen':
        # SciPy can probe the number of CPUs. Never start a nested host.
        denied_processes.append(str(args[0]))
        raise PermissionError(kind)
    if kind in ('os.system','socket.connect'):
        blocked.append(kind)
        raise PermissionError(kind)
    if kind != 'open' or isinstance(args[0],int):
        return
    target = Path(os.fsdecode(args[0])).resolve()
    if target == Path(os.devnull).resolve():
        return
    write = bool(args[2] & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC))
    if target.is_relative_to(area):
        trace['writes' if write else 'reads'].add(target.relative_to(area).as_posix())
        return
    if write or not any(target.is_relative_to(base) for base in prefixes):
        blocked.append(str(target))
        raise PermissionError(target)

sys.addaudithook(guard)
sys.dont_write_bytecode = True
sys.argv = [str(script)]+(['--gen-textures'] if mode=='textures' else [])
try:
    runpy.run_path(str(script), run_name='__main__')
finally:
    with (area/(mode+'-trace.json')).open('x', encoding='utf8') as f:
        json.dump(dict(reads=sorted(trace['reads']),writes=sorted(trace['writes']),blocked=blocked,
                       nestedProcessesPrevented=denied_processes),f,indent=2)
if blocked:
    raise RuntimeError(blocked)
