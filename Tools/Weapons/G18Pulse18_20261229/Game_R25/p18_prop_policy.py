"""Apply the approved P18 feed-part policy to fresh imports before saving.
Called by the R4, R6 and R9 publishers, which already require a queue ticket.
"""
SPECS={'SinglePort/SM_P18_PortMount':(.022,.008),'SinglePort/SM_P18_PortCollar':(.035,.014),
      'FrontFeed/SM_P18_Carrier':(.03,.011),'SinglePort/SM_P18_PortReady':None,'SM_P18_Tracker':None}

def prepare_new_part(u,m):
    key=m.get_path_name().split('.')[0].removeprefix('/Game/Weapons/G18/Pulse18_20261229/')
    if key not in SPECS:return
    dist=SPECS[key]
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    if m.get_editor_property('nanite_settings').enabled:raise RuntimeError('Unexpected Nanite '+key)
    lods=sm.get_lod_count(m)
    before=[m.get_num_triangles(i) for i in range(lods)]
    slots=[(str(s.material_slot_name),s.material_interface.get_path_name()) for s in m.static_materials]
    if dist:
        if lods!=1:raise RuntimeError('Existing chain '+key)
        spec=u.StaticMeshReductionOptions()
        spec.auto_compute_lod_screen_size=False
        spec.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=q,screen_size=z)
            for q,z in zip((1.,.50,.23),(1.,*dist))]
        if sm.set_lods(m,spec)!=3:raise RuntimeError('Cannot reduce '+key)
    m.set_editor_property('support_ray_tracing',False)
    for i in range(sm.get_lod_count(m)):
        settings=sm.get_lod_build_settings(m,i)
        settings.distance_field_resolution_scale=0.
        sm.set_lod_build_settings(m,i,settings)
    after=[m.get_num_triangles(i) for i in range(sm.get_lod_count(m))]
    if after[0]!=before[0] or slots!=[(str(s.material_slot_name),s.material_interface.get_path_name()) for s in m.static_materials]:
        raise RuntimeError('Protected baseline '+key)
    if dist and not after[0]>after[1]>after[2]>0:raise RuntimeError('Nondecreasing chain '+key)
    if len(after)!=(3 if dist else 4 if key=='SM_P18_Tracker' else 1):raise RuntimeError('LOD count '+key)
