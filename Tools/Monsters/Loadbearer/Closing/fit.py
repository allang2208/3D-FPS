"""Executed only by assets.py in a copy of the delivered packages."""
changed=[]
def saveasset(obj):
    if not lib.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+name(obj))
    changed.append(name(obj))
def setp(obj,**fields):
    for key,value in fields.items():obj.set_editor_property(key,value)
mat=u.load_asset(base+'/M_Loadbearer')
mat.modify()
setp(mat,used_with_nanite=True,used_with_instanced_static_meshes=True)
u.MaterialEditingLibrary.recompile_material(mat)
saveasset(mat)
for key in ('FlailV29/SM_LB_BridledStone','Phase2V19/SM_LB_OathStone','RightCastV20/SM_LB_ChainHaft',
            'RightCastV20/SM_LB_ForgedLink','AxeV2/SM_LB_DoubleAxe'):
    a=u.load_asset(base+'/'+key)
    isstone=key.endswith('Stone')
    haft=key.endswith('ChainHaft')
    a.modify()
    cfg=get(a,'nanite_settings')
    setp(cfg,enabled=isstone)
    if isstone:
        # Preserve the rim of the non-Nanite integrity overlay at LOD0.
        setp(cfg,explicit_tangents=True,fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES,
             fallback_percent_triangles=1.,fallback_relative_error=0.)
    setp(a,nanite_settings=cfg,support_ray_tracing=False)
    if haft or isstone:
        screens=[1.,.23,.08] if isstone else [1.,.17,.06]
        opt=u.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size=False
        opt.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=z) for r,z in zip((1.,.48,.21),screens)]
        if T.set_lods(a,opt)<3:raise RuntimeError('LOD build '+key)
        finish()
        if not T.set_lod_screen_sizes(a,screens):raise RuntimeError('LOD screens '+key)
    saveasset(a)
finish()
(out/'modified.json').write_text(json.dumps(changed,indent=2),encoding='utf8')
