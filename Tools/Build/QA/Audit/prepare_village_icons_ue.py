"""Prepare explicitly authorized village and spell textures before the QA input snapshot."""
from pathlib import Path
import json
import os
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

import unreal as ue
sys.path.insert(0, str(Path(__file__).resolve().parent))
from village_icons import digest, inventory, member, package, require
from interface_art import collect, spell_inventory


def texture(pkg):
    obj = ue.EditorAssetLibrary.load_asset(pkg)
    expected = pkg + '.' + pkg.rsplit('/', 1)[1]
    require(isinstance(obj, ue.Texture2D) and obj.get_path_name().casefold() == expected.casefold(),
            'expected a Texture2D at ' + expected)
    require(obj.blueprint_get_size_x() > 0 and obj.blueprint_get_size_y() > 0,
            'invalid texture size: ' + pkg)
    return obj


def prepare():
    scope = os.environ.get('FPSGAME_VILLAGE_ICON_SCOPE', '')
    require(re.fullmatch('[a-f0-9]{32}', scope), 'missing explicit QA preparation scope')
    receipt = ROOT/'Saved/BuildPackage'/('village-icons-' + scope + '.json')
    require(not receipt.exists(), 'preparation already recorded')
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.wait_for_completion()
    ui = collect(ROOT, diagnostic=True)
    require(not ui['missingSources'], 'missing UI bindings: ' + str(ui['missingSources'][:12]))
    before = inventory(ROOT, allow_new=True)
    spell_before = spell_inventory(ROOT, allow_new=True)
    source_images = {**before['packages'], **spell_before['packages']}
    pending = before['pending'] + spell_before['pending']
    # Identify any broken pre-existing binding before creating the first new asset.
    for pkg, row in source_images.items():
        if row['raw'] not in pending:
            texture(pkg)
    for raw in pending:
        src = member(ROOT, raw)
        dst = src.with_suffix('.uasset')
        pkg = package(raw)
        require(not dst.exists() and not ue.EditorAssetLibrary.does_asset_exist(pkg),
                'asset appeared while waiting: ' + pkg)
        require(digest(src) == source_images[pkg]['imageHash'], 'image changed: ' + raw)
        task = ue.AssetImportTask()
        for field, value in {'filename': str(src), 'destination_path': pkg.rsplit('/', 1)[0],
                             'destination_name': src.stem, 'automated': True, 'save': False,
                             'replace_existing': False, 'replace_existing_settings': False}.items():
            task.set_editor_property(field, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        objects = list(task.get_objects())
        require(len(objects) == 1 and isinstance(objects[0], ue.Texture2D), 'unexpected import: ' + raw)
        obj = objects[0]
        require(obj.get_path_name().casefold() == (pkg + '.' + src.stem).casefold(), 'wrong destination ' + raw)
        obj.set_editor_property('lod_group', ue.TextureGroup.TEXTUREGROUP_UI)
        obj.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        obj.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_EDITOR_ICON)
        obj.set_editor_property('srgb', True)
        obj.set_editor_property('never_stream', True)
        require(not dst.exists() and digest(src) == source_images[pkg]['imageHash'],
                'destination occupied or input changed: ' + raw)
        require(ue.EditorAssetLibrary.save_loaded_asset(obj, False) and dst.is_file(),
                'could not save ' + pkg)
        texture(pkg)
        ue.log('QA_VILLAGE_TEXTURE_CREATED ' + pkg)
    after = inventory(ROOT)
    require(before['slots'] == after['slots'], 'widget bindings changed during preparation')
    spell_after = spell_inventory(ROOT)
    verified = {**after['packages'], **spell_after['packages']}
    require(source_images.keys() == verified.keys(), 'changed UI bindings')
    for pkg, row in source_images.items():
        require(all(verified[pkg].get(k) == v for k, v in row.items()),
                'an existing input changed during preparation: ' + pkg)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    with receipt.open('x', encoding='utf-8') as out:
        json.dump(dict(scope=scope, batch=os.environ['FPSGAME_QUEUE_BATCH'],
                       imported=before['pending'], inventory=after, skills=spell_after,
                       importedSkills=spell_before['pending']), out, indent=2)
    ue.log('QA_UI_TEXTURES scope=%s imported=%d native=%d' % (scope, len(pending), len(verified)))


prepare()
