"""Recreate an approved chest in a fresh offline directory without launching Unreal."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def recreate(index, destination, blender):
    project = index.resolve().parents[4]
    config = read(index)
    output = destination.absolute()
    if (not output.is_relative_to(project / 'Work') or output.exists() or output.resolve()!=output
            or not output.parent.is_dir() or not (project / 'SourceAssets').is_dir()):
        raise ValueError('Use a new empty location under project Work with a real parent directory.')
    output.mkdir()
    for path, sha in config['inputs'].items():
        src, dst = project / path, output / path
        if not (src.is_relative_to(project / 'SourceAssets') and dst.is_relative_to(output)
                and src.resolve()==src and dst.resolve()==dst and digest(src)==sha):
            raise ValueError(f'Input changed: {src}')
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if digest(dst)!=sha:
            raise IOError(dst)
    def launch(label, args):
        log = output / (label + '.log')
        with log.open('xb') as out:
            p = subprocess.run(list(map(str, args)), cwd=output, stdin=subprocess.DEVNULL,
                stdout=out, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                env={**os.environ, 'PYTHONDONTWRITEBYTECODE':'1', 'OMP_NUM_THREADS':'3', 'OPENBLAS_NUM_THREADS':'2'})
        if p.returncode:
            raise RuntimeError(str(log) + ' failed\n' + log.read_text('utf8',errors='replace')[-850:])
    def model(label, script, *files):
        launch(label, [blender, '--background', '--factory-startup','--disable-autoexec', '--threads','4',
                       *files, '--python-exit-code', '1', '--python', script])
    src = output / 'SourceAssets'
    report = dict(branch=config['branch'], inputCount=len(config['inputs']), manifest=digest(index))
    if config['branch']=='DS-CHEST3-R01':
        asset = src / 'GamedevTreasureChestV3_20261004'
        # 5.2 signed FBX drives UE's two static poses. The editable scene
        # independently generates an interchange FBX to compare with that source.
        approved = asset/'UE/input/TreasureChest_v3/exports/TreasureChest_v3.fbx'
        approved.parent.mkdir(parents=True)
        (asset/'exports/TreasureChest_v3.fbx').rename(approved)
        launch('Textures', [sys.executable, '-B', '-X', 'utf8', asset / 'scripts/export_materials_v3.py', '--prepare-only'])
        model('V3', asset/'scripts/export_v3.py', asset/'TreasureChest_v3.blend')
        validation = read(asset/'reports/validation.json')
        if validation['totals']['triangles']!=158044 or validation['bones']!=['Root','Lid']:
            raise ValueError('Unexpected V3 geometry')
        model('Poses', asset/'UE/prepare_static_poses.py')
        report.update(totals=validation['totals'], bones=validation['bones'], poses=read(asset/'UE/derived/provenance.json')['poses'])
    elif config['branch']=='DS-GOLD-R01':
        base = src/'GildedFinalTreasure20261022'
        detail = src/'GildedFinalTreasureDetail20261022'
        for tag, asset in [('Body',base),('Detail',detail)]:
            (asset/'Authored').mkdir(exist_ok=True)
            launch(tag+'Textures', [sys.executable, '-B', '-X', 'utf8', asset/'Scripts/make_surface_maps.py'])
        # The approved base components and opening action are production inputs.
        # Do not tessellate the retired wire-ornament revision as a new upstream.
        model('Detail', detail/'Scripts/author_chest.py')
        report['Detail']=read(detail/'Receipts/authoring.json')
        if report['Detail']['triangles']!=213231:
            raise ValueError(report['Detail'])
        recipe=runpy.run_path(str(detail/'recipe.py'))
        first=runpy.run_path(str(base/'recipe.py'))
        report['catalogs']={}
        for name in ['DungeonRoutes20260922','DungeonFacilityFlow20261007']:
            file=src/name/'Config/catalog.json'
            current=read(file)
            # Regenerate the mesh selection independently of the previous catalogue value.
            boss=next(m for m in current['modules'] if m['id']=='BossPumpHall')
            chest=next(v for v in boss['props'] if v.get('role')=='final_reward_chest')
            if chest.get('skeletal_mesh')!=recipe['MESH'] or chest.get('material_overrides'):
                raise ValueError('Another branch changed the installed final reward chest')
            original=dict(chest)
            chest['skeletal_mesh']=recipe['PREVIOUS']
            chest['material_overrides']={'prior':'retired'}
            boss['runtime_assets']=[p for p in boss['runtime_assets'] if p!=recipe['MESH']]
            once=first['reapply_if_installed'](current)
            clean=recipe['reapply_if_installed'](once)
            src_boss=next(m for m in clean['modules']if m['id']=='BossPumpHall')
            rendered=next(v for v in src_boss['props']if v.get('role')=='final_reward_chest')
            if rendered!=original or once!=clean or recipe['PREVIOUS'] in src_boss['runtime_assets']:
                raise ValueError('Final reward not stable')
            # No edits to unrelated rooms, NPCs, layout entries or reward logic.
            expected=read(file)
            old=next(m for m in expected['modules'] if m['id']=='BossPumpHall')
            old['runtime_assets']=sorted(set(old['runtime_assets'])-{recipe['PREVIOUS']})
            if expected!=clean:
                raise ValueError('Unexpected catalogue diff')
            attachment=output/(name+'-detail.json')
            attachment.write_text(json.dumps(dict(chest=rendered,dependencies=src_boss['runtime_assets']),ensure_ascii=False,indent=2),encoding='utf8')
            report['catalogs'][name]=dict(binding=digest(attachment),oldReferenceRemoved=True,layoutPreserved=True,instance=rendered)
    else:
        raise ValueError(config['branch'])
    (output/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('destination', type=Path)
    parser.add_argument('blender', type=Path)
    args=parser.parse_args()
    recreate(Path(__file__).with_name('index.json'),args.destination,args.blender)
