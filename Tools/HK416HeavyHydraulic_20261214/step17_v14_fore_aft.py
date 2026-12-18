"""Author the shared HK416 slide on the installed V12 mesh, before skinning.
Run after step16 whenever rebuilding from the unposed Blender donor.
The V11 clock controls a single weight. No world/camera vector drives geometry.
"""
from pathlib import Path
from collections import Counter
import gc, json, math, runpy
import unreal as u

recipe=runpy.run_path(str(Path(__file__).with_name("step2_import_heavy_hydraulic_ue.py")))
OUT=recipe["PROD"].parent/"V14_ForeAft_20261215"
E,S,L=recipe["E"],recipe["S"],recipe["L"]
Q,G,Lists=recipe['Q'],recipe['AU'],recipe['LU']
key='HH_ForeAft'
full_travel=4.25
# Exactly the travel ratios of the authored HH Fore-Aft key. Negative =
# short counter-moving front collar. Both sides and both rows share one clock.
ratios={0:1.,1:.39,2:.06,4:-.075,6:0.,8:.40}

def station_centre(points):
    return [(min(col)+max(col))*.5 for col in zip(*points)]

def slide(dm,slot):
    # Use the installed vertex IDs, not the order of the original FBX, which
    # preceded the V12 section merge. Ignore all other material vertex colors.
    tags={}
    for tid in recipe['get_all_tids'](dm):
        if recipe['get_mat_id'](dm,tid)!=slot: continue
        tri,valid=Q.get_triangle_indices(dm,tid)
        _,a,b,c,color_ok=Q.get_triangle_vertex_colors(dm,tid)
        if not (valid and color_ok): raise RuntimeError('Source mesh is missing its V12 motion masks')
        for vi,col in zip((tri.x,tri.y,tri.z),(a,b,c)):
            part=round(col.a*8)
            if part not in ratios or tags.setdefault(vi,part)!=part:
                raise RuntimeError('Ambiguous slide island at vertex '+str(vi))
    _,vectors,_=Q.get_all_vertex_positions(dm,False)
    positions=list(Lists.convert_vector_list_to_array(vectors))
    def points(part):
        return [(positions[i].x,positions[i].y,positions[i].z) for i,g in tags.items() if g==part]
    # The four long chrome stems provide two cross sections in bind space.
    # Derive their common axis directly, including the donor import rotation.
    stems=points(1)
    spans=[max(col)-min(col) for col in zip(*stems)]
    k=spans.index(max(spans))
    ends=[]
    for fn in (min,max):
        station=fn(p[k] for p in stems)
        ends.append(station_centre([p for p in stems if abs(p[k]-station)<.01]))
    axis=[b-a for a,b in zip(*ends)]
    # Compression moves from the front collars (4) towards the bronze sleeves (8).
    if axis[k]*(station_centre(points(8))[k]-station_centre(points(4))[k])<0:
        axis=[-v for v in axis]
    length=math.sqrt(sum(x*x for x in axis))
    if length<full_travel: raise RuntimeError('Cannot resolve the installed longitudinal guide')
    unit=[x/length if abs(x/length)>.00001 else 0. for x in axis]
    u.log('HH14_AUTHOR '+json.dumps(dict(counts=dict(Counter(tags.values())),ends=ends,axis=unit)))
    for i,part in tags.items():
        d=full_travel*ratios[part]
        if d:
            v=positions[i]
            positions[i]=u.Vector(v.x+d*unit[0],v.y+d*unit[1],v.z+d*unit[2])
    u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,Lists.convert_array_to_vector_list(positions))
    return dict(bind_axis=unit,station_centres=ends,groups=dict(Counter(tags.values())),travel_cm=full_travel,ratios=ratios)

def publish():
    OUT.mkdir(parents=True,exist_ok=True)
    sk=u.load_asset(recipe['DST_SK_PATH'])
    slots=[str(m.material_slot_name) for m in sk.materials]
    slot=slots.index("M_HK416_HeavyHydraulic_Pistons")
    mat=sk.materials[slot].material_interface
    if mat.get_name()!='M_HK416_HeavyHydraulic_Pistons': raise RuntimeError('Unexpected material on the piston section')
    policy=sk.get_editor_property('lod_settings')
    if not policy or policy.get_name()!='DA_HK416_HeavyHydraulic_LODSettings':
        raise RuntimeError('Requires the private hydraulic LOD policy')
    dm=u.DynamicMesh()
    recipe['check_ok'](G.copy_mesh_from_skeletal_mesh(sk,dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False,ignore_remove_degenerates=True),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0)), 'Read bind mesh')
    info=slide(dm,slot)
    levels=list(policy.get_editor_property('lod_groups'))
    for n,group in enumerate(levels):
        if n==0: continue
        reduce=group.get_editor_property('reduction_settings')
        reduce.set_editor_property('remap_morph_targets',True)
        group.set_editor_property('reduction_settings',reduce)
    policy.set_editor_property('lod_groups',levels)
    sk.set_editor_property('lod_settings',policy)
    opts=u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,emit_transaction=False,
        defer_mesh_post_edit_change=False)
    recipe['check_ok'](G.copy_morph_target_to_skeletal_mesh(dm,sk,key,opts,u.GeometryScriptMeshWriteLOD(lod_index=0)),
        'Create '+key)
    u.log('HH14_MORPH_WRITTEN '+key)
    if not S.regenerate_lod(sk,4,True,False): raise RuntimeError('Cannot rebuild the V12 LOD chain with morph remapping')
    # Disconnect only the old vertex motion. Retain lighting, pulse masks,
    # normals, wetness and the authored gold witness-band emission.
    wpo=L.get_material_property_input_node(mat,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    if wpo:
        if not isinstance(wpo,u.MaterialExpressionCustom) or 'OffsetWS' not in wpo.get_editor_property('code'):
            raise RuntimeError('Unexpected WPO graph; leave the installed material intact')
        L.delete_material_expression(mat,wpo)
    mat.set_editor_property('used_with_morph_targets',True)
    errors=L.recompile_material(mat)
    if errors: raise RuntimeError(str(errors))
    E.set_metadata_tag(sk,'HeavyHydraulicRev','HK416HeavyHydraulic_20261214_v14_fore_aft')
    E.set_metadata_tag(sk,'HeavyHydraulicMotion',key)
    for obj in (policy,sk,mat): recipe['persist'](obj)
    info.update(mesh=sk.get_path_name(),material=mat.get_path_name(),lod_policy=policy.get_path_name(),morph=key)
    (OUT/'ue_import_receipt.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    u.log('HH14_SAVED '+sk.get_path_name())

if __name__=='__main__':
    try: publish()
    finally: gc.collect()
