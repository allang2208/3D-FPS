"""V12. Replace two sections on the live skeletal mesh, preserve other slots and rig.
Publish neutral pressure steam from a private copy of Frost Arcane's V4.2 Niagara."""
import gc, json, runpy
from pathlib import Path
import unreal as u
d=runpy.run_path(str(Path(__file__).with_name("step2_import_heavy_hydraulic_ue.py")))
base=d["HH_GAME"]
out=d["PROD"].parent/'V12_Steam_20261215'
art=base+'/VFX'
frost='/Game/Weapons/M4/FrostArcane_20261213/VFX/'
E,L,S=d["E"],d["L"],d["S"]
def derive(name, original):
    if E.does_asset_exist(art+'/'+name):
        return u.load_asset(art+'/'+name)
    if not E.does_directory_exist(art): E.make_directory(art)
    return d["A"].duplicate_asset(name,art,u.load_asset(frost+original))
def steam():
    mat=derive('M_HH_WhiteSteam','M_M4Frost_CryoSmokeV15')
    # Remove the baked cyan lift as well as setting white ParticleColor at runtime.
    nodes=L.get_material_expressions(mat)
    particle=next(n for n in nodes if isinstance(n,u.MaterialExpressionParticleColor))
    for n in nodes:
        if isinstance(n,u.MaterialExpressionConstant3Vector):
            col=n.get_editor_property('constant')
            if abs(col.r-.34)<.001 and abs(col.g-.88)<.001 and abs(col.b-1.06)<.001:
                n.set_editor_property('constant',u.LinearColor(.60,.60,.60,1.))
    L.connect_material_property(particle,'',u.MaterialProperty.MP_BASE_COLOR)
    errors=L.recompile_material(mat)
    if errors: raise RuntimeError(str(errors))
    d["persist"](mat)
    ns=derive('NS_HH_WhiteSteam','NS_M4Frost_CryoSmokeStream')
    emitter='Muzzle_Smoke'
    def set_input(module,key,typ,value):
        if not u.RainAssetEditor.set_input(ns,emitter,'ParticleSpawnScript',module,key,typ,value):
            raise RuntimeError('Cannot write '+key)
    # Rebuilding the private effect from Frost must keep the current fade.
    runpy.run_path(str(Path(__file__).with_name('step19_v16_steam_fade.py')))['configure'](ns)
    set_input('AddVelocity','Cone Angle','/Script/Niagara.NiagaraFloat','(Value=48)')
    ref=u.NiagaraExt_StackItemReference()
    for k,v in dict(system=ns,emitter_name=emitter,renderer_index=0).items(): ref.set_editor_property(k,v)
    renderer=u.NiagaraExt_RendererData()
    renderer.set_editor_property('property_values',json.dumps(dict(Material=mat.get_path_name(),Alignment='Unaligned',
        FacingMode='FaceCamera',SubImageSize={'X':1.,'Y':1.},bSubImageBlend=False)))
    u.get_default_object(u.NiagaraToolset_System).call_method('SetRendererData',(ref,renderer))
    E.set_metadata_tag(ns,'Hydraulic.Source',frost+'NS_M4Frost_CryoSmokeStream')
    if not u.RainAssetEditor.compile_rain(ns): raise RuntimeError('Steam compile failed')
    if not u.EditorLoadingAndSavingUtils.save_packages([ns.get_outermost()],False): raise RuntimeError('Steam save failed')
    u.log('HH12_STEAM_SAVED '+ns.get_path_name())
    return ns.get_path_name()
def publish():
    info={'steam':steam()}
    wake=u.load_asset(base+'/Materials/M_HK416_HH_MoltenWake')
    hold=next(n for n in L.get_material_expressions(wake) if isinstance(n,u.MaterialExpressionScalarParameter)
              and str(n.get_editor_property('parameter_name'))=='HoldSeconds')
    hold.set_editor_property('default_value',.75)
    errors=L.recompile_material(wake)
    if errors: raise RuntimeError(str(errors))
    d['persist'](wake)
    info.update(hold=.75,release=.42)
    source=out/'Exports'/d['FBX_PATH'].name
    sk=u.load_asset(d['DST_SK_PATH'])
    donor=d['import_donor'](source)
    names=['M_HK416_HeavyHydraulic_Armor','M_HK416_HeavyHydraulic_Pistons']
    mesh,slots,counts=d['combine'](sk,donor,names)
    policy=sk.get_editor_property('lod_settings')
    opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=[m.material_interface for m in sk.materials],
        new_material_slot_names=slots,enable_recompute_normals=False,enable_recompute_tangents=True,
        enable_remove_degenerates=False,use_original_vertex_order=True)
    if S.get_lod_count(sk)>1: S.remove_lods(sk,list(range(int(S.get_lod_count(sk))-1,0,-1)))
    d['check_ok'](d['AU'].copy_mesh_to_skeletal_mesh(mesh,sk,opts,u.GeometryScriptMeshWriteLOD(lod_index=0)),'V12 LOD0')
    sk.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(sk,4,True,False): raise RuntimeError('V12 LOD generation failed')
    for li in range(4):
        settings=S.get_lod_build_settings(sk,li)
        desired=dict(use_full_precision_u_vs=True,use_high_precision_tangent_basis=True,recompute_normals=False,
                     recompute_tangents=True,remove_degenerates=False)
        if any(settings.get_editor_property(k)!=v for k,v in desired.items()):
            for k,v in desired.items():settings.set_editor_property(k,v)
            S.set_lod_build_settings(sk,li,settings)
    E.set_metadata_tag(sk,'HeavyHydraulicRev','HK416HeavyHydraulic_20261214_v12_steam')
    E.set_metadata_tag(sk,'HeavyHydraulicFBXSHA',d['sha_file'](source))
    d['persist'](sk)
    info.update(mesh=sk.get_path_name(),source=str(source),sections=counts,lods=4)
    (out/'ue_import_receipt.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    u.log('HH12_SAVED '+sk.get_path_name())
if __name__=='__main__':
    try: publish()
    finally: gc.collect()
