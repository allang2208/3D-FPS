"""Hedge courtyard final pass. Call on the isolated project immediately before saving a mesh."""
import unreal as u
LIB=u.EditorAssetLibrary
SUB=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
ENABLE={'SM_TB_Frame','SM_TB_BronzeRipple','SM_WG_Quatrefoil','SM_HC_Inlay','SM_HC_RavenBedding'}
DIRECT={'M_TB','M_TB_AgedBronze','M_WG_Oracle','M_WG_Bed'}
RATES={'SM_TB_Bell':(.54,.23),'SM_TB_Clapper':(.58,.27),'SM_HC_Pendulum':(.68,.4),
       'SM_HC_RavenPaving':(.62,.36),'SM_WG_SocketV32':(.67,.39)}
RATES.update({'SM_WG_Shingle'+str(j):(.58,.27) for j in range(3)})
def set_material_flags(m):
    if m.get_name() not in DIRECT:return False
    if m.get_editor_property('used_with_nanite'):return False
    m.modify()
    m.set_editor_property('used_with_nanite',True)
    u.MaterialEditingLibrary.recompile_material(m)
    return True
def apply(sm):
    name=sm.get_name()
    n=sm.get_editor_property('nanite_settings')
    if name in ENABLE or n.enabled:
        # Thin ornament must also remain intact on non-Nanite clients. Never reduce bell collision.
        sm.modify()
        n.enabled=True
        n.explicit_tangents=True
        n.generate_fallback=u.NaniteGenerateFallback.ENABLED
        if name in ENABLE:
            n.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
            n.fallback_percent_triangles=1.
            n.fallback_relative_error=0.
        sm.set_editor_property('nanite_settings',n)
        return True
    if name in RATES:
        sm.modify()
        if SUB.get_lod_count(sm)<3:
            o=u.StaticMeshReductionOptions();o.auto_compute_lod_screen_size=False
            arr=[]
            for percent,threshold in zip((1.,)+RATES[name],(1.,.14,.058)):
                l=u.StaticMeshReductionSettings();l.percent_triangles=percent;l.screen_size=threshold
                arr.append(l)
            o.reduction_settings=arr
            SUB.set_lods(sm,o)
        if SUB.get_lod_count(sm)!=3:raise RuntimeError('LOD chain did not build '+name)
        if not SUB.set_lod_screen_sizes(sm,[1.,.14,.058]):raise RuntimeError('Thresholds '+name)
        return True
    return False
