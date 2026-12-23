"""One optional, non-colliding draw for the local vortex. Drive PG_WindFrame
from the same 60 Hz clip clock. Never rotate the effect independently."""
import json,gzip,sys
from pathlib import Path
import unreal as u

def save_fx(src,base,receipt,preview=None):
    L=u.MaterialEditingLibrary
    E=u.EditorAssetLibrary
    tools=u.AssetToolsHelpers.get_asset_tools()
    dest=base+'/Guard/FX'
    data=json.loads((src/'FX/Wake.json').read_bytes())
    name='M_PG_Whirlwind' if preview is None else 'M_PG_Whirlwind_Take'
    path=dest+'/'+name
    mat=E.load_asset(path) if E.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided',True)
    L.delete_all_material_expressions(mat)
    def node(cls,x,y,**props):
        v=L.create_material_expression(mat,cls,x,y)
        for k,w in props.items():v.set_editor_property(k,w)
        return v
    uv=node(u.MaterialExpressionTextureCoordinate,-950,-250)
    time=node(u.MaterialExpressionTime,-950,-60)
    frame=(node(u.MaterialExpressionScalarParameter,-950,135,parameter_name='PG_WindFrame',default_value=-1.)
        if preview is None else node(u.MaterialExpressionCollectionParameter,-950,135,collection=preview,parameter_name='PG_WindFrame'))
    strength=node(u.MaterialExpressionScalarParameter,-950,340,parameter_name='PG_WindStrength',default_value=1.)
    lines=['float3 tint=float3(0,0,0);','float life=1.0;','int layer=(int)floor(StripUV.y*.5);']
    for n,(_,rgb,duration) in enumerate(data['layers']):
        lines.append('if(layer==%d){ tint=float3(%s);life=%.3f; }'%(n,','.join(map(str,rgb)),duration))
    lines.append("""
float now = InputFrame < 0.0 ? fmod(Seconds*60.0,141.0) : InputFrame;
float birth = StripUV.x*150.0;
float age = now-birth;
float crossV = saturate((StripUV.y-2.0*layer-.10)/.80);
float profile = saturate(4.0*crossV*(1.0-crossV));
float fade = saturate(1.0-age/life);
float envelope = smoothstep(24.0,31.0,birth)*(1.0-smoothstep(94.0,105.0,birth));
float value = smoothstep(-.12,.24,age)*fade*fade*profile*envelope;
if(layer==0) value *= (.50+.5*crossV);
return tint * value * Gain;
""")
    hlsl='\n'.join(lines)
    (src/'FX/Whirlwind.ush').write_text(hlsl,encoding='utf8')
    sh=node(u.MaterialExpressionCustom,-455,0,code=hlsl,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
            desc='PG blade wake: enter 60 Hz frame or leave negative for preview')
    pins={'StripUV':uv,'Seconds':time,'InputFrame':frame,'Gain':strength}
    inputs=[]
    for key in pins:
        item=u.CustomInput();item.set_editor_property('input_name',key);inputs.append(item)
    sh.set_editor_property('inputs',inputs)
    for pin,value in pins.items():
        if not L.connect_material_expressions(value,'',sh,pin):raise RuntimeError('missing '+pin)
    alpha=node(u.MaterialExpressionConstant,-280,270,r=1.)
    if not L.connect_material_property(sh,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('emissive')
    L.connect_material_property(alpha,'',u.MaterialProperty.MP_OPACITY)
    L.recompile_material(mat)
    E.set_metadata_tag(mat,'ActionFrame','PG_WindFrame = 60 * animation time, negative for standalone preview')
    if not E.save_loaded_asset(mat,False):raise RuntimeError(path)
    if preview is not None:return mat
    from ridge_boots_art_save import dynamic
    geom=json.loads(gzip.decompress((src/'FX/WakeMesh.json.gz').read_bytes()))
    shape=dynamic(geom)
    name='SM_PG_WhirlwindWake';path=dest+'/'+name
    util=u.GeometryScript_AssetUtils
    if E.does_asset_exist(path):
        mesh=E.load_asset(path)
        opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=[mat],
            new_material_slot_names=['PG_Whirlwind'],enable_recompute_normals=False,enable_recompute_tangents=True)
        _,status=util.copy_mesh_to_static_mesh(shape,mesh,opts,u.GeometryScriptMeshWriteLOD())
    else:
        opts=u.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=False,
            enable_recompute_tangents=True,enable_collision=False)
        mesh,status=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(shape,path,opts)
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('wake geometry')
    mesh.set_editor_property('static_materials',[u.StaticMaterial(material_interface=mat,material_slot_name='PG_Whirlwind')])
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    flags=sub.get_lod_build_settings(mesh,0);flags.set_editor_property('use_full_precision_u_vs',True)
    flags.set_editor_property('generate_lightmap_u_vs',False)
    sub.set_lod_build_settings(mesh,0,flags)
    advance=data.get('translation_baked',False)
    origin='fixed launch transform' if advance else 'mesh origin'
    E.set_metadata_tag(mesh,'Motion','Whirlwind, '+origin+', no collision or shadow, times are animation frames')
    if not E.save_loaded_asset(mesh,False):raise RuntimeError(path)
    desc=dict(mesh=mesh.get_path_name(),material=mat.get_path_name(),parameter='PG_WindFrame',fps=60,
              draw_sections=1,triangle_count=len(geom['triangles']),preview_frame=-1,
              start=24,end=125,collision=False,component_space=origin,spin_already_baked=True,translation_baked=advance)
    seq=E.load_asset(receipt['animations']['Whirlwind']['asset'])
    E.set_metadata_tag(seq,'PG_WindFX',json.dumps(desc))
    if not E.save_loaded_asset(seq,False):raise RuntimeError('save FX reference')
    print('PG_HB Whirlwind FX',desc,flush=True)
    return desc
