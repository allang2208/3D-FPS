"""Loaded in Blender from a fresh build folder. No production or retirement paths."""
import sys
import os
import json
import runpy
from pathlib import Path

import bpy

local = Path.cwd().resolve()
tool = Path(bpy.app.binary_path).resolve().parent
tag, entry = sys.argv[sys.argv.index('--')+1:]
entry = Path(entry).resolve()
if not entry.is_relative_to(local) or local.parent.name != 'PotGeo-01a2cd38':
    raise RuntimeError('Run this through BODY/rebuild.py')
opened = set()
blocked = []


def audit(event, args):
    if event in ('subprocess.Popen', 'os.system', 'socket.connect'):
        blocked.append(event)
        raise PermissionError(event)
    if event != 'open' or not args or isinstance(args[0], int):
        return
    path = Path(os.fsdecode(args[0])).resolve()
    if path.is_relative_to(tool):
        return
    if str(path).lower() in ('nul', '\\\\.\\nul', '\\\\?\\nul'):
        return
    if not path.is_relative_to(local):
        blocked.append(str(path))
        raise PermissionError(str(path))
    opened.add(path.relative_to(local).as_posix())


sys.addaudithook(audit)
sys.argv = [str(entry), '--mode', 'meshes']
try:
    runpy.run_path(str(entry), run_name='__main__')
finally:
    (local / (tag + '-access.json')).write_text(
        json.dumps({'version':bpy.app.version_string, 'pythonFiles':sorted(opened), 'blocked':blocked},
                   ensure_ascii=False, indent=2), encoding='utf8')
if blocked:
    raise PermissionError(blocked)
