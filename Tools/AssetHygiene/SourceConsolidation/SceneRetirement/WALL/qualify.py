"""Original-side evidence only. This is not part of the production runner.
Run before moving the identified candidates; this script never moves or removes them."""
from branch import *
from PIL import Image
import numpy as np
import re


def pixels(p):
    with Image.open(p,formats=['PNG'])as x:
        need(x.size==(4096,4096)and x.mode in ('I;16','I'),p)
        return hashlib.sha256(np.asarray(x,dtype='<u2').tobytes()).hexdigest()


def main():
    root=Path(__file__).resolve().parents[5]
    base=root/'Work/SceneRetirement-20270101-1310'
    proof=base/'WallEvidence'
    need(not proof.exists() and proof.resolve()==proof,proof)
    tools=root/'Tools/WorldGeneration/VillageMasonry'
    source={'WALL':WALL/'stage/Intermediate','HEIGHT':HEIGHT.parent/'20261120-210607-879'}
    declared={row['id']:row for row in read(base/'plan.json')}
    scans=read(base/'Trial/HEIGHT/result.json')['scans']
    catalog=read(WALL/'published.json')
    inputs={}
    for key in ('HEIGHT','WALL'):
        trial=base/'Trial'/key
        row=declared['SC-'+key+'-R01']
        selected=read(trial/'inputs.json')
        for p,h in selected.items():
            q=Path(p)
            need(any(q.is_relative_to(Path(r))for r in row['reads']) and sha(q)==h and not q.is_relative_to(source[key]),q)
        reviewed=read(trial/'reads.json')
        need(set('Input/'+Path(p).name for p in selected)=={n for n in reviewed if n.startswith('Input/')},key)
        inputs[key]=dict(staged_inputs=selected,production=sha(trial/'result.json'),opened=reviewed,writer=sha(trial/'branch.py'))
    current=read(base/'Trial/WALL/result.json')
    expected={
        'CachedAssetRegistryDiscovery.bin':'UE asset-discovery cache',
        'CachedAssetRegistry/CachedAssetRegistry_0.ref':'cache pointer to the next item',
        'CachedAssetRegistry/'+(WALL/'misplaced-cache-reference.txt').read_text().strip():'UE binary registry cache',
        'PipInstall/extra_urls.txt':'empty host installer list',
        'PipInstall/merged_requirements.in':'empty generated dependency list',
        'PipInstall/pyreqs_plugins.list':'empty generated plugin list',
        'PipInstall/Lib/site-packages/plugin_site_package.pth':'engine USDCore plugin path pointer',
        'ShaderAutogen/PCD3D_SM5/AutogenShaderHeaders.ush':'generated shader definitions',
        'ShaderAutogen/PCD3D_SM6/AutogenShaderHeaders.ush':'generated shader definitions'}
    files={};d=source['WALL']
    need(d.resolve()==d and d.as_posix() in declared['SC-WALL-R01']['writes'],d)
    for folder,dirs,names in os.walk(d):
        for node in dirs+names:
            p=Path(folder)/node
            need(p.resolve()==p and not p.lstat().st_file_attributes&1024,p)
            if node in dirs:
                continue
            n=p.relative_to(d).as_posix()
            require_nlink=p.stat().st_nlink
            need(n in expected and require_nlink==1,n)
            files[n]=dict(length=p.stat().st_size,sha=sha(p),purpose=expected[n])
    need(set(files)==set(expected),'host scope changed')
    pointer=(d/'CachedAssetRegistry/CachedAssetRegistry_0.ref').read_text().strip()
    need('CachedAssetRegistry/'+pointer in files,'registry links outside scope')
    need(all(files[p]['length']==0 for p in expected if expected[p].startswith('empty')),d)
    need('USDCore/Content/Python/Lib/Win64/X64/site-packages'in (d/'PipInstall/Lib/site-packages/plugin_site_package.pth').read_text(),d)
    need(files['ShaderAutogen/PCD3D_SM5/AutogenShaderHeaders.ush']['sha']==files['ShaderAutogen/PCD3D_SM6/AutogenShaderHeaders.ush']['sha'],'autogen difference')
    need(len(catalog)==current['published_packages'] and len(catalog)==13 and all('published'in r and len(r['published'])==64 for r in catalog.values()),d)
    height={}
    for key in IMAGES:
        name=key+'.png'
        old=source['HEIGHT']/name;live=HEIGHT/name;generated=base/'Trial/HEIGHT/Generated'/name
        need(old.as_posix()in declared['SC-HEIGHT-R01']['writes'] and old.resolve()==old and old.stat().st_nlink==1 and not old.samefile(live),old)
        need(sha(old)==sha(live) and pixels(old)==pixels(live)==pixels(generated)==scans[key]['pixels_le'],name)
        height[name]=dict(old=old.as_posix(),replacement=live.as_posix(),bytes=old.stat().st_size,original_and_current=sha(live),
                          rebuilt_pixels_sha256=scans[key]['pixels_le'],field_sha256=scans[key]['field64'])
    reviewed={}
    for p in [*tools.glob('*.py'),*tools.glob('*.ps1'),*WALL.glob('*.py'),*WALL.glob('*.ps1')]:
        code=p.read_text(encoding='utf-8-sig')
        need(not re.search(r'210607-879|CachedAssetRegistry|(?:^|[/\\])Intermediate(?:$|[/\\])',code,re.I),p)
        reviewed[p.as_posix()]=sha(p)
    proof.mkdir()
    save(proof/'WALL.json',dict(id='SC-WALL-R01',status='independent deployment recipe',candidates=files,production=inputs['WALL'],
       script_scope=reviewed,published_batch_packages=sorted(catalog),observed=current,generated_only=True,keep='Entire stage except Intermediate, including all linked Content, all source data and receipts. No change to assets or world.'))
    save(proof/'HEIGHT.json',dict(id='SC-HEIGHT-R01',status='exact released source replacement',candidates=height,production=inputs['HEIGHT'],
       script_scope=reviewed,keep='Only the two named PNGs in the old batch are candidates. Do not move their parent directory or any stage Content.'))
    print('WALL',len(files),sum(d['length']for d in files.values()),'HEIGHT',len(height),sum(v['bytes']for v in height.values()),'readers',len(reviewed))


if __name__=='__main__':main()
