"""Relink FPSGAMEEditor Win64 Development into the isolated test host only.
Use the existing UBT response file and object paths. Never replace a loaded module.
"""
from pathlib import Path
import sys,re,os,subprocess,hashlib,datetime,json,time
T=Path(__file__).resolve().parent;P=T.parents[2];W=P/'Work'/T.name
F=Path('F:/FPSGAMEData/ArtProduction')/T.name/'Net/FPSGAME/Binaries/Win64'
engine=Path('E:/Program Files (x86)/UE_5.8/Engine/Source')
link=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/link.exe')
reply=P/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/UnrealEditor-FPSGAME.dll.rsp'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
# Reuse the active module's link recipe in a separate host, overriding only
# the timing instrumentation object, with all outputs redirected to Work.
name='M870PresentationWireAudit.cpp'
orig=reply.parent/(name+'.obj')
obj=W/(name+'.obj')
compiler=link.with_name('cl.exe')
job=orig.with_suffix('.obj.rsp')
args=job.read_text('utf8')
base=reply.parent.as_posix()+'/'+name
args=args.replace(base,obj.parent.as_posix()+'/'+name)
for l in args.splitlines():
    if l.startswith(('/Fo','/sourceDependencies','/experimental:log','/Fd')) and W.as_posix() not in l:
        raise RuntimeError(l)
(W/'audit_compile.rsp').write_text(args,'utf8')
with (W/'audit_compile.log').open('wb') as handle:
    rc=subprocess.run([str(compiler),'@'+str(W/'audit_compile.rsp')],cwd=engine,stdout=handle,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW).returncode
if rc:
    print((W/'audit_compile.log').read_text('gbk',errors='replace')[-1000:])
    raise RuntimeError('Scoped compile failed')
s=reply.read_text('utf8')
if s.count(orig.as_posix())!=1:raise RuntimeError('No unique response input')
s=s.replace(orig.as_posix(),obj.as_posix())
for a in json.loads((W/'changes.json').read_text('utf8')):
    src=P/a['name'];o=reply.parent/(src.name+'.obj')
    if src.name==name:o=obj
    if sha(src)!=a['after'] or o.stat().st_mtime<src.stat().st_mtime or o.name not in s:
        raise RuntimeError('Compile pending: '+src.name)
if not link.exists() or F.resolve()!=F or not (F/'UnrealEditor.modules').exists():raise RuntimeError('No isolated editor')
out=F/'UnrealEditor-FPSGAME.dll'
s=re.sub('^/OUT:.*$', '/OUT:"'+out.as_posix()+'"',s,flags=re.MULTILINE)
s=re.sub('^/PDB:.*$', '/PDB:"'+out.with_suffix('.pdb').as_posix()+'"',s,flags=re.MULTILINE)
s=s.replace('/errorReport:prompt','/errorReport:none')
if any(line.startswith(('/OUT:','/PDB:')) and F.as_posix() not in line for line in s.splitlines()):raise RuntimeError('Incorrect output path')
rsp=W/'private_link.rsp';rsp.write_text(s,'utf8')
log=W/'private_link.log'
with log.open('wb')as handle:
    rc=subprocess.run([str(link),'@'+str(rsp)],cwd=engine,stdout=handle,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW).returncode
if rc:
    print(log.read_text('gbk',errors='replace')[-1000:])
    raise RuntimeError('Isolated link failed '+str(rc))
dump=dict(host=str(F),result=rc,response=str(reply),cpp='FPSGAMEEditor Win64 Development',sha=sha(out),time=datetime.datetime.now().isoformat())
(W/'private_link.json').write_text(json.dumps(dump,indent=2),'utf8')
print('Linked only',out)
