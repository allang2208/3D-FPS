"""Run only in a read-only UE Python commandlet, after building FPSGAMEEditor."""
import unreal as u
from pathlib import Path
import json
w=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Work/ASH12_Oden_Game_20261218'
j=json.loads((w/'catalog.json').read_text('utf8'))
keys=[k for k in j['OT']['clips'] if not k.startswith(('grip_','ref_'))]
(w/'SupportR2/keys.txt').write_text('\n'.join(keys)+'\n',encoding='ascii')
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world,'fps.ASH12SupportStudy')
