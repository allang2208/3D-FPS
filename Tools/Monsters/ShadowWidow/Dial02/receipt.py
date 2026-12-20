"""Retain the shared editor target's compile and link entries next to this material batch."""
from pathlib import Path
import sys,os,json,datetime
p=Path(__file__).resolve().parents[4];h=Path(os.environ['SW_HOST'])
source=Path(sys.argv[1])
rows=source.read_text(encoding='utf8',errors='replace').splitlines()
def meta(name):
 s=(p/name).stat()
 return dict(path=name,bytes=s.st_size,last_write_local=datetime.datetime.fromtimestamp(s.st_mtime).isoformat())
evidence=[line for line in rows if len(line)<210 and ('] Compile [x64] ShadowWidowLord.cpp' in line or '] Link [x64] UnrealEditor-FPSGAME.dll' in line or line.startswith('Result:') or line.startswith('Total execution time:'))]
artifacts=[meta(name) for name in ['Source/FPSGAME/Monsters/ShadowWidowLord.cpp','Source/FPSGAME/Monsters/ShadowWidowLord.h','Source/FPSGAME/Monsters/ShadowSundialGeometry.h','Source/FPSGAME/Monsters/ShadowSundial.inl','Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/ShadowWidowLord.cpp.obj','Binaries/Win64/UnrealEditor-FPSGAME.dll']]
record=dict(build_target='FPSGAMEEditor Win64 Development',log=source.as_posix(),build_evidence=evidence,artifacts=artifacts,live_coding=False,game_preview=False)
(h/'EditorLink.json').write_text(json.dumps(record,indent=2))
print('Saved',h/'EditorLink.json',evidence)
