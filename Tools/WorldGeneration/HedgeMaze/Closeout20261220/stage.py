from pathlib import Path
import sys,os,json,re,shutil,hashlib
project=Path.cwd();root=Path(sys.argv[1])
stage=root/'AssetHost'
(stage/'Config').mkdir(exist_ok=True,parents=True)
(stage/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=p,Enabled=True) for p in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(stage/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
rooms={'T2':'BriarCloisterR1 BriarDamaskR2 BriarFontR3','T4':'ThornBellR1 ThornBellCourtR2','T5':'WhisperGardenR1 WhisperGardenR3 WhisperGardenR4 WhisperGardenR5 WhisperSocketV32','T7':'BrokenWingCourtR1 BrokenWingCourtR2','HubConv':'ConfluenceObeliskR2'}
catalog=json.loads(Path('Content/ColdSteelData/hedgemaze_catalog.json').read_text(encoding='utf-8-sig'))
rooms['T7']+=' CourtCloseoutR1'
assets={};refs={}
for k,v in catalog['meshes'].items():
    if k=='raven7_plinth' and {'raven7_bedding','raven7_paving'}<=catalog['meshes'].keys():continue
    refs.setdefault(v.split('.')[0],[]).append(k)
for path in [Path('Source/FPSGAME/Dungeons')/('Hedge'+k+'.cpp') for k in ('ThornBell','WhisperStele')]:
    for item in re.findall(r'/Game/Dungeons/HedgeMaze/[a-zA-Z0-9/_]+',path.read_text(encoding="utf-8-sig")):refs.setdefault(item,[]).append(path.stem)
for room,dirs in rooms.items():
    for d in dirs.split():
        for file in (Path('Content/Dungeons/HedgeMaze')/d).rglob('*.uasset'):
            k='/Game/'+file.relative_to('Content').with_suffix('').as_posix()
            assets[k]=dict(room=room,refs=refs.get(k,[]),bytes=file.stat().st_size)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
todo=set(assets);done=set();missing=[]
while todo:
    k=todo.pop()
    if k in done:continue
    done.add(k);rel=Path('Content')/(k[6:]+'.uasset')
    if not rel.is_file():
        missing.append(k);continue
    dest=stage/rel
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(rel,dest)
    if k in assets:assets[k]['sha256']=sha(dest)
    if k.endswith('MPC_FPS_Weather') or rel.name.startswith(('T_','SW_')):continue
    for item in re.findall(rb'/Game/[\w/]+',rel.read_bytes()):
        new=item.decode()
        if new not in done and (new.startswith(('/Game/Dungeons/HedgeMaze/','/Game/Fluids/','/Game/Weather/','/Game/UnrealNormandy/','/Game/WaterMaterials/','/Game/Clearwater/')) or new.split('/')[-1].startswith(('M_','MI_','T_','MPC_','MF_'))):todo.add(new)
(root/'scope.json').write_text(json.dumps(assets,indent=1))
(root/'deps.json').write_text(json.dumps(dict(total=len(done),unavailable=missing),indent=1))
print(len(assets),len(done),missing[:8])
