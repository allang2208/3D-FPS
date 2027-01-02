"""Regenerate surface repairs in an empty project Work folder, using Blender in background."""
from pathlib import Path
import sys, json, os, subprocess, hashlib, runpy, datetime
from compare import compare

BASE=Path('SourceAssets/DungeonSurfaceRepair20260924')
INDEX=Path('SourceAssets/ProductionMasters_20261228/BoundaryCloseout/SD-SURFACE24-R01/index.json')


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def produce(project, dest, edition=None):
    project = project.resolve()
    if not (project/'FPSGAME.uproject').is_file():
        raise ValueError('Run inside the FPSGAME project')
    if not dest.is_relative_to(project/'Work') or dest.exists() or dest.resolve()!=dest:
        raise ValueError('Pass a new directory below FPSGAME/Work')
    edition = project if edition is None else edition
    index = json.loads((edition/INDEX).read_bytes())
    if index['id']!='SD-SURFACE24-R01' or len(index['records'])!=51:
        raise ValueError('Unexpected entry or scope')
    dest.mkdir(parents=True)
    files = {}
    for source, mapping in [(edition/BASE,index['inputs']), (project/BASE,index['upstream'])]:
        for key,expected in mapping.items():
            item = source/key
            if not item.is_relative_to(source) or item.resolve()!=item or not (dest/key).is_relative_to(dest):
                raise ValueError(key)
            if sha(item)!=expected:
                raise ValueError('Unexpected input '+str(item))
            # Authoring uses only the unmodified donor FBX and its signed recipe.
            if key not in index['upstream'] and key not in ['Scripts/author_geometry.py','Scripts/prepare_geometry.py','Config/geometry-targets.json']:
                continue
            files[key]=expected
            dst=dest/key
            dst.parent.mkdir(exist_ok=True,parents=True)
            with dst.open('xb') as output:output.write(item.read_bytes())
            if sha(dst)!=expected:raise ValueError(key)
    if len(files)!=54:raise ValueError('Incomplete inputs')
    rows=runpy.run_path(str(dest/'Scripts/prepare_geometry.py'))['active']()
    if set(index['records'])!={x['path'] for x in rows}:raise ValueError('Roster drift')
    blender=Path(os.environ.get('FPSGAME_BLENDER',r'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'))
    if not blender.is_file():raise FileNotFoundError(blender)
    env={k:v for k,v in os.environ.items() if k.upper()in ('SYSTEMROOT','WINDIR','USERPROFILE','COMSPEC','PROGRAMFILES','PROGRAMDATA','NUMBER_OF_PROCESSORS')}
    home=dest/'Settings'
    home.mkdir()
    env.update(PATH=str(blender.parent)+';'+env['SYSTEMROOT']+r'\System32',TEMP=str(home),TMP=str(home),USERPROFILE=str(home),APPDATA=str(home),LOCALAPPDATA=str(home),BLENDER_USER_CONFIG=str(home/'Config'),BLENDER_USER_SCRIPTS=str(home/'Scripts'),BLENDER_USER_DATAFILES=str(home/'Data'),PYTHONDONTWRITEBYTECODE='1')
    command=[str(blender),'--background','--factory-startup','--disable-autoexec','--offline-mode','-t','4','--python-exit-code','51','--python',str(dest/'Scripts/author_geometry.py')]
    with (dest/'build.log').open('xb')as log:
        subprocess.run(command,env=env,cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=json.loads((dest/'Receipts/geometry.json').read_bytes())
    if result['stage']!='authored' or set(result['meshes'])!=set(index['records']):
        raise ValueError('Incomplete regenerated meshes')
    for key,item in result['meshes'].items():
        if any(item[k]!=v for k,v in index['records'][key]['compare'].items()):raise ValueError(key)
        for extension in ['.blend','.fbx']:
            p=(dest/item['fbx']).with_suffix(extension)
            if not p.stat().st_size:raise ValueError(str(p))
    if not all(sha(dest/key)==h for key,h in files.items()):raise ValueError('Donor changed')
    # Read approved outputs only after the isolated process exits.
    results={}
    for item in rows:
        key=item['path']
        baseline=project/BASE/item['export']
        approved=index['records'][key]
        if sha(baseline)!=approved['published_input'] or sha(project/approved['formal'])!=approved['published_input']:
            raise ValueError(f'Changed source or published export: {key}')
        results[key]=compare(baseline, dest/result['meshes'][key]['fbx'])
    (dest/'geometry-values.json').write_text(json.dumps(results,indent=2),'utf8')
    evidence=dict(id=index['id'],created=datetime.datetime.now().isoformat(timespec='seconds'),entry=sha(edition/INDEX),inputs=files,command=command,meshCount=51,log=sha(dest/'build.log'),blender=sha(blender),root=dest.as_posix())
    (dest/'build.json').write_text(json.dumps(evidence,indent=2),'utf8')
    print('Rebuilt and compared all 51 retained targets in',dest)


if __name__=='__main__':
    produce(Path.cwd(),Path(sys.argv[1]).absolute())
