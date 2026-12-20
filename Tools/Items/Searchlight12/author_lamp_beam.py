"""Build the dedicated movable searchlight shaft from the village cone material."""
import unreal as ue

base='/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone'
target='/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12/M_SL12_Beam'
lib=ue.EditorAssetLibrary
editor=ue.MaterialEditingLibrary
tag='Searchlight12.ConeSource'
if lib.does_asset_exist(target):
    mat=lib.load_asset(target)
    if str(lib.get_metadata_tag(mat,tag))!=base:
        raise RuntimeError('Refusing to update an unowned package')
else:
    mat=lib.duplicate_asset(base,target)
if not mat:raise RuntimeError('Missing material '+base)
node=next(n for n in editor.get_material_expressions(mat)
          if isinstance(n,ue.MaterialExpressionCustom) and ('ConeFogFactor' in n.get_editor_property('code') or n.get_editor_property('description')=='SL12 near-field searchlight scattering'))
node.set_editor_property('description','SL12 near-field searchlight scattering')
node.set_editor_property('code',"""
// The moving fixture has a broad soft shell and a fainter, narrow core.
// Position along the shaft is independent of the local and world up axes.
float3 eye = CamPos - WorldPos;
float d = length(eye);
float side = abs(dot(normalize(NormalWS), eye / max(1.0,d)));
float v = saturate(UV.y);
float edge = pow(saturate(side), max(SoftPower,1.8));
float axial = smoothstep(0.0,0.045,v)*pow(saturate(1.0-v),1.65);
float cameraFade = smoothstep(15.0,105.0,d);
float cull = 1.0-smoothstep(7400.0,10600.0,length(CamPos-CenterWS));
float exposure = clamp(EyeInv.x,0.065,5.0);
float3 colour = lerp(float3(.76,.86,1.0),float3(.99,.97,.91),saturate(Warmth));
float opacity = axial*edge*cameraFade*cull*saturate(DepthFade);
return colour*opacity*Strength*exposure;
""".strip())
lib.set_metadata_tag(mat,tag,base)
errors=editor.recompile_material(mat)
if errors:raise RuntimeError(str(errors))
if not lib.save_loaded_asset(mat,False):raise RuntimeError('Failed to save '+target)
ue.log('SL12_CONE_SAVED '+mat.get_path_name())
