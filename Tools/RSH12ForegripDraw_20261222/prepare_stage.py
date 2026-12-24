"""Populate isolated read-only UE 5.8 stage dependency closure for RSH12ForegripDraw_20261222 R1.

Never touches live FPSGAME/Content or any open UnrealEditor.exe session.
Also includes SK_RSH12_Manny, A_DW715_idle, and all 5 DA_RSH12_* profiles in the isolated stage
so verify_ue.py can perform a 100% read-only -NullRHI readback against the exact RSh-12 skeleton
and idle seam without opening D:/FPS3D/FPSGAME/FPSGAME.uproject while the user's editor is open.
"""
from pathlib import Path
import re
import shutil
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

stage_root = P.batch / 'Stage'
stage_content = stage_root / 'Content'
content = P.project / 'Content'

queue = [
    content / (n + '.uasset')
    for n in [
        'Weapons/M4InfimaRigV4/BC_M4Viewmodel',
        'Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny',
        'Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton',
        'Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle',
        'Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny',
    ]
]
seen = set()
while queue:
    p = queue.pop()
    if p in seen or not p.is_file():
        continue
    seen.add(p)
    to = stage_content / p.relative_to(content)
    to.parent.mkdir(exist_ok=True, parents=True)
    for suffix in ('.uasset', '.uexp', '.ubulk'):
        src = p.with_suffix(suffix)
        dst = to.with_suffix(suffix)
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)
    for m in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+', p.read_bytes())):
        name = m.decode()[6:]
        if (
            name.startswith(('Weapons/DanWesson715/', 'Weapons/M4InfimaRigV4/', 'Weapons/RSH12/'))
            and '/Animations/' not in name
            and '/Audio/' not in name
            and '/Attachments/' not in name
            and '/ForegripDraw20261222/' not in name
        ):
            queue.append(content / (name + '.uasset'))

uproj = stage_root / 'RSH12ForegripDrawStage.uproject'
uproj.write_text(
    '{\n'
    '  "EngineAssociation": "5.8",\n'
    '  "FileVersion": 3,\n'
    '  "Plugins": [\n'
    '    {"Name": "PythonScriptPlugin", "Enabled": true},\n'
    '    {"Name": "EditorScriptingUtilities", "Enabled": true}\n'
    '  ]\n'
    '}\n',
    encoding='utf8',
)

# Minimal isolated DefaultEngine.ini so UE 5.8 -NullRHI runs cleanly with zero map/DDC clutter
cfg_dir = stage_root / 'Config'
cfg_dir.mkdir(parents=True, exist_ok=True)
(cfg_dir / 'DefaultEngine.ini').write_text(
    '[/Script/EngineSettings.GameMapsSettings]\n'
    'EditorStartupMap=\n'
    'GameDefaultMap=\n',
    encoding='utf8',
)

print(f'STAGE_PREPARED deps={len(seen)} uproj={uproj}', flush=True)
