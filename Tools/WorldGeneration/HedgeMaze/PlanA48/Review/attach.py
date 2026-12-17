from pathlib import Path
import json, shutil
base=Path(__file__).resolve().parents[5]/'Work/HedgeMazeCamp/A48Play'
dst=base/'Final/Binaries/Win64'
game=base/'Final'
work=base
project=Path(__file__).resolve().parents[5]
import hashlib
dll='UnrealEditor-FPSGAME.dll'
shutil.copy2(project/'Binaries/Win64'/dll,game/'Binaries/Win64'/dll)
print('Game module SHA256',hashlib.sha256((game/'Binaries/Win64'/dll).read_bytes()).hexdigest())
dll='UnrealEditor-CourtObserver.dll'
shutil.copy2(base/'Probe/Binaries/Win64'/dll,dst/dll)
manifest=dst/'UnrealEditor.modules'
d=json.loads(manifest.read_text(encoding='utf-8-sig'))
d['Modules']['CourtObserver']=dll
manifest.write_text(json.dumps(d))
print('Attached independent observer to',dst)
