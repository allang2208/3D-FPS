"""Rebuild the five approved fabrics from an indexed, explicit source set in a new folder."""
from pathlib import Path
import hashlib, json, os, subprocess, sys
from datetime import datetime

def sum256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def author(tool, orientation, dest, blender):
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    inputs = {}
    for item, sub in ((tool, 'TailoringFabrics20261225'), (orientation, 'AssetPipeline')):
        target = dest / 'Tools' / sub / item.name
        target.parent.mkdir(parents=True, exist_ok=True)
        data = item.read_bytes()
        target.write_bytes(data)
        if sum256(target) != sum256(item):
            raise RuntimeError('Input drift: ' + str(item))
        inputs[target.relative_to(dest).as_posix()] = sum256(target)
    entry = dest / 'Tools/TailoringFabrics20261225' / tool.name
    cmd = [str(blender), '-b', '--factory-startup', '--disable-autoexec', '-t', '8',
           '--python-exit-code', '1', '-P', str(entry)]
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','BLENDER','FPS_'))}
    env.update(FPS_FABRIC_SOURCE=str(dest/'Generated'),FPS_FABRIC_REVIEW=str(dest/'Review'),
               BLENDER_USER_RESOURCES=str(dest/'User'),TEMP=str(dest/'Temp'), TMP=str(dest/'Temp'))
    (dest/'Temp').mkdir()
    evidence = dict(inputs=inputs, command=cmd, cwd=str(dest),started=datetime.now().isoformat())
    with (dest/'author.log').open('xb') as log:
        subprocess.run(cmd, cwd=dest, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    evidence.update(finished=datetime.now().isoformat(),logSha256=sum256(dest/'author.log'))
    (dest/'author.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
    return evidence

def render_icons(tool,orientation,source,root,blender):
    root=root.resolve()
    root.mkdir(parents=True,exist_ok=False)
    inputs={}
    for item,sub in ((tool,"Items"),(orientation,"AssetPipeline")):
        target=root/"Tools"/sub/item.name
        target.parent.mkdir(parents=True)
        target.write_bytes(item.read_bytes())
        if sum256(target)!=sum256(item):raise RuntimeError(item)
        inputs[target.relative_to(root).as_posix()]=sum256(item)
    cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','-t','8','--python-exit-code','1','-P',str(root/'Tools/Items'/tool.name)]
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','BLENDER','FPS_'))}
    env.update(FPS_FABRIC_SOURCE=str(source.resolve()),FPS_FABRIC_ICONS=str(root/'Final'),FPS_FABRIC_REVIEW=str(root/'Review'),BLENDER_USER_RESOURCES=str(root/'User'))
    with (root/'render.log').open('xb')as log:
        subprocess.run(cmd,env=env,cwd=root,stdout=log,stderr=subprocess.STDOUT,check=True)
    return dict(inputs=inputs,command=cmd,logSha256=sum256(root/'render.log'))


def check_icons(source, actual):
    from PIL import Image, ImageChops, ImageStat
    result = {}
    for path in sorted(source.glob('*.png')):
        again = actual/path.name
        with Image.open(path) as a, Image.open(again) as b:
            if a.mode != 'RGBA' or b.mode != 'RGBA' or a.size != (768,384) or a.size != b.size:
                raise ValueError(path)
            diff = ImageChops.difference(a,b)
            delta = [max(pair) for pair in diff.getextrema()]
            changed = [int(n) for n in ImageStat.Stat(diff).sum]
            if delta[3] or max(delta)>1 or sum(changed)>300:
                raise ValueError((path,delta,changed))
            result[path.stem] = dict(maxChannelDelta=delta,absoluteErrorSum=changed,
                                     approved=sum256(path), rendered=sum256(again))
    if len(result)!=5:
        raise ValueError('Missing fabrics')
    return result


def compare_author(source,dest):
    generated = dest/'Generated'
    rebuilt=json.loads((generated/'authoring_manifest.json').read_bytes())['items']
    approved=json.loads((source/'authoring_manifest.json').read_bytes())['items']
    if len(rebuilt)!=5 or len(approved)!=5:raise ValueError("Expect five material tiers")
    for a,b in zip(approved,rebuilt):
        for k in ['item_id','scheme','mesh_name','dimensions_cm','lods','icon_px']:
            if a[k]!=b[k]: raise ValueError((k,a[k],b[k]))
    maps = {p.name:sum256(p) for p in (generated/'Maps').glob('*.png')}
    if len(maps)!=15 or maps!={p.name:sum256(p) for p in (source/'Maps').glob('*.png')}:
        raise ValueError("Rebuilt PBR set differs")
    return dict(icons=check_icons(source/'Icons',generated/'Icons'),maps=maps,items=rebuilt)


def main():
    from argparse import ArgumentParser
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--blender",type=Path,default=Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe"))
    parser.add_argument("--items",type=Path,default=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items"))
    parser.add_argument("--reauthor",action="store_true")
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[4]
    masters=project/'SourceAssets/ProductionMasters_20261228/FabricEditions'
    destination=args.output.resolve()
    if destination.is_relative_to(args.items.resolve()) or destination.is_relative_to((project/'Content').resolve()):
        raise ValueError("Choose an independent new directory")
    destination.mkdir(parents=True,exist_ok=False)
    roots={'Project':project,'Source':args.items/'TailoringFabrics20261225',
           'Finishing':args.items/'LeatherAndFabric2x1Icons_20261229'}
    records={}
    for key in ('LINEN','CANVAS','LEATHER','RUNESILK','STARWEAVE','SHARED','WOOL'):
        task='TF-'+key+'-R01'
        d=json.loads((masters/(task+'.json')).read_bytes())
        if d['id']!=task: raise ValueError(task)
        for entry in d['inputs']:
            path=Path(entry['file'])
            root=roots[path.parts[0]].resolve()
            original=root.joinpath(*path.parts[1:])
            if path.is_absolute() or '..' in path.parts or not original.resolve().is_relative_to(root):
                raise ValueError(path)
            data=original.read_bytes()
            if hashlib.sha256(data).hexdigest()!=entry['sha256']:
                raise ValueError('Changed edition: '+str(original))
            target=destination/path
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb")as f:f.write(data)
            if sum256(target)!=entry['sha256']:raise ValueError(target)
            records[path.as_posix()]=entry['sha256']
    tools=destination/'Project/Tools'
    repo=tools/'AssetHygiene/SourceConsolidation/FabricCloseout'
    source=destination/'Source'
    orient=tools/'AssetPipeline/collection_icon_orientation.py'
    stage=tools/'TailoringFabrics20261225'
    if sum256(repo/'rebuild.py') != sum256(Path(__file__)):raise ValueError('Rebuild script drift')
    cmd=[str(args.blender),'-b','--factory-startup','--disable-autoexec','-t','8','--python-exit-code','1',
         '-P',str(repo/'rebuild_meshes.py'),'--',str(source),str(destination/'Geometry')]
    result={'inputs':records,'geometryCommand':cmd}
    with (destination/'mesh.log').open('xb') as log:
        subprocess.run(cmd,cwd=destination,stdout=log,stderr=subprocess.STDOUT,check=True)
    result['geometry']=json.loads((destination/'Geometry/report.json').read_bytes())
    result['render']=render_icons(tools/'Items/reprocess_leather_fabric_2x1_icons.py',orient,
                                  source,destination/'Render',args.blender)
    result['icons']=check_icons(source/'Icons',destination/'Render/Final/Icons')
    restored=destination/'RestoredIcons'
    subprocess.run([sys.executable,'-B','-I',str(stage/'install_fabric_icons_and_config.py'),
                    '--restore-missing','--destination',str(restored)],cwd=destination,check=True,
                   env={**os.environ,'FPS_FABRIC_ICONS':str(destination/'Finishing')})
    result['restored']=check_icons(source/'Icons',restored)
    if args.reauthor:
        result['producer']=author(stage/'author_tailoring_fabrics.py',orient,destination/'Author',args.blender)
        result['built']=compare_author(source,destination/'Author')
    (destination/'recovery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Recovered five fabrics, fifteen mesh LODs and five 768x384 icons in',destination)


if __name__=='__main__':
    main()
