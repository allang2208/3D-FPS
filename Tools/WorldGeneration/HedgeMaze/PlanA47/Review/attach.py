from pathlib import Path
import json, shutil
base=Path(__file__).resolve().parents[5]/'Work/HedgeMazeCamp/A47Play'
dst=base/'Game/Binaries/Win64'
dll='UnrealEditor-CourtObserver.dll'
shutil.copy2(base/'Probe/Binaries/Win64'/dll,dst/dll)
manifest=dst/'UnrealEditor.modules'
d=json.loads(manifest.read_text(encoding='utf-8-sig'))
d['Modules']['CourtObserver']=dll
manifest.write_text(json.dumps(d))
print('Attached independent observer to',dst)
