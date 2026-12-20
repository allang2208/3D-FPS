from pathlib import Path
import os,sys
w=Path(__file__).resolve().parent
r=w.parents[2]
p=Path(os.getenv('FPSGAME_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'OutpostWorkers'/w.name/'Audit'
assert r.name=='FPSGAME' and w.name=='StaffCloseout_20261220'
build=r/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
base='ColdSteelAcquisitionAuditCommandlet.cpp'
ui=r/'Source/FPSGAME/UI'
def load(f):return f.read_text(encoding='utf-8-sig')
def save(f,t):f.write_text(t,encoding='utf-8-sig')
original=load(ui/base)
save(w/base,original[:original.index('int32 UColdSteelAcquisitionAuditCommandlet::Main')]+load(w/'audit.inc'))
cl=load(build/(base+'.obj.rsp')).replace((ui/base).as_posix(),(w/base).as_posix()).replace((build/base).as_posix(),(w/base).as_posix())
cl+='\n/I "'+ui.as_posix()+'"\n'
assert all(w.as_posix() in s for s in cl.splitlines() if s.startswith(('/Fo','/sourceDependencies','/experimental:log')))
save(w/'audit.rsp',cl)
link=load(build/'UnrealEditor-FPSGAME.dll.rsp').replace((build/(base+'.obj')).as_posix(),(w/(base+'.obj')).as_posix())
link='\n'.join(s for s in link.splitlines() if not s.upper().startswith(('/PDB','/DEBUG:','/OUT:','/IMPLIB:','/MAP:','/ILK:','/MANIFESTFILE:')))
assert (w/(base+'.obj')).as_posix() in link and '/NOIMPLIB' in link and '/INCREMENTAL:NO' in link
link+='\n/DEBUG:NONE\n/OUT:"'+(p/'Binaries/Win64/UnrealEditor-FPSGAME.dll').as_posix()+'"\n'
save(w/'isolated.rsp',link)
