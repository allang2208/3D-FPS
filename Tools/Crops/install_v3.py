"""Assemble current crop mappings without installing packages or replacing live files."""


def make_catalog(manifest,verified):
    if len(verified['meshes'])!=36 or verified['status']!='reloaded_verified':
        raise ValueError('Unrecognized historical mesh metadata')
    mesh_rows={r['id']:r for r in verified['meshes']}
    catalog={
        'schema_version':1, 'model_version':'V3', 'asset_root':'/Game/Props/Crops/V3',
        'integration_scope':'asset_library_mapping_and_standalone_and_multiplayer_planting', 'gameplay_consumer_implemented':True,
        'growth_mode':manifest['growth_mode'], 'units':'centimeters', 'root_origin_cm':[0,0,0],
        'selection_rule':manifest['selection_rule'], 'suggested_instance_scale_range':manifest['suggested_instance_scale_range'],
        'suggested_yaw_degrees':manifest['suggested_yaw_degrees'], 'position_jitter_rule':manifest['position_jitter_rule'],
        'tint_scope':manifest['tint_scope'], 'visible_fruit_count_is_cosmetic':True,
        'source_manifest':'SourceAssets/CropsV3_20261022/Source/variant_manifest.json',
        'crops':{}, 'assets':[]}
    for crop in manifest['crops']:
        variants={}
        for variant in manifest['variant_ids']:
            rows=sorted((a for a in manifest['assets'] if a['crop']==crop and a['variant']==variant),key=lambda a:a['stage'])
            assert [a['stage'] for a in rows]==[1,2,3]
            variants[variant]={'stable_seed':rows[0]['stable_seed'], 'foliage_tint':manifest['variant_tint_presets'][variant],
                               'stages':{str(a['stage']):mesh_rows[a['id']]['path'] for a in rows}}
        catalog['crops'][crop]={'item_definition_id':crop,'variants':variants}
    for asset in manifest['assets']:
        row=mesh_rows[asset['id']]
        catalog['assets'].append({'id':asset['id'],'crop':asset['crop'],'variant':asset['variant'],
            'stage':asset['stage'],'mesh':row['path'],'dimensions_cm':row['dimensions_cm'],
            'triangles_per_lod':row['triangles'],'lod_screen_sizes':row['lod_screen_sizes'],
            'materials':row['slots']})
    catalog.update(gameplay_consumer='UColdSteelPlantingSystem',planting_rules='Content/ColdSteelData/planting_rules.json',
                   gameplay_network_implemented=True,gameplay_network_runtime_verified=False)
    return catalog


if __name__=='__main__':
    raise SystemExit('The legacy install host has retired. Use FieldWorks/FW-CROPS-R01/rebuild.py in a new Work folder. No installation.')
