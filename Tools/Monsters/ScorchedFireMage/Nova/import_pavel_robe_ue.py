"""Import Pavel's separate Jason world garment and bind the hem and capelet.
This stage never modifies the donor body, shared robe or their LOD policy."""
import json
import os
import sys
from pathlib import Path
import unreal as u

ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(ROOT/'Tools'/'ObservatoryScholarSet20261208'))
from import_os_set_ue import (A,E,L,S,G,SET_GAME,node,wire,set_mat_usage,persist,read_mesh_json,
                              filter_omit_slots,build_dm_from_json,append_slot_to_dm)
SRC=Path(os.environ['PAVEL_MASTER'])
OUT=Path(os.environ['PAVEL_AUTHOR_OUT'])
FOLDER=SET_GAME+'/Robe/Jason/Pavel'
NAME='SK_Pavel_ScholarRobe_A'
PKG=FOLDER+'/'+NAME


def capelet_material():
    # The two tiers, edges and lining belong to one Chaos-bound section. PBR
    # materials are selected by the UV island; no UV seams across a triangle.
    name='M_Pavel_ScholarCapelet_A'
    path=FOLDER+'/'+name
    mat=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name,FOLDER,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    for usage in (u.MaterialUsage.MATUSAGE_SKELETAL_MESH,u.MaterialUsage.MATUSAGE_CLOTHING):
        set_mat_usage(mat,usage,True)

    def custom(x,y,desc,code,typ,inputs):
        pins=[]
        for n in inputs:
            arg=u.CustomInput()
            arg.set_editor_property('input_name',n)
            pins.append(arg)
        op=node(mat,u.MaterialExpressionCustom,x,y,description=desc,inputs=pins,output_type=typ,code=code)
        for n,v in inputs.items():
            src,pin=v if isinstance(v,tuple) else (v,'')
            wire(src,op,n,pin)
        return op

    uv=node(mat,u.MaterialExpressionTextureCoordinate,-1520,0)
    types=u.CustomMaterialOutputType
    coords=custom(-1300,0,'Fabric coordinates',
        'return float2(TC.x - (TC.x > 15.0 ? 16.0 : (TC.x > 7.0 ? 8.0 : 0.0)),TC.y);',types.CMOT_FLOAT2,{'TC':uv})
    prop=u.MaterialProperty
    smp=u.MaterialSamplerType
    for row,(tex,kind,target) in enumerate((('BC',smp.SAMPLERTYPE_COLOR,prop.MP_BASE_COLOR),
                                            ('N',smp.SAMPLERTYPE_NORMAL,prop.MP_NORMAL),
                                            ('ORM',smp.SAMPLERTYPE_MASKS,None))):
        pins={'TC':uv}
        for i,(label,src) in enumerate([('ShellWool','IndigoWool'),('Inside','TaupeWaistcoat'),('Gilt','Embroidery')]):
            obj=E.load_asset(f'{SET_GAME}/Textures/T_OS_{src}_{tex}')
            if not obj:
                raise RuntimeError('Missing scholar texture '+src+' '+tex)
            sample=node(mat,u.MaterialExpressionTextureSample,-1030,row*750+i*245,texture=obj,sampler_type=kind)
            wire(coords,sample,'UVs')
            pins[label]=(sample,'RGB')
        mix=custom(-635,row*750+85,'Capelet '+tex,
            'return TC.x>15.0 ? Gilt : (TC.x>7.0 ? Inside : ShellWool);',types.CMOT_FLOAT3,pins)
        if target is not None:
            L.connect_material_property(mix,'',target)
        else:
            for i,(expr,attr) in enumerate([('Pack.x',prop.MP_AMBIENT_OCCLUSION),
                  ('clamp(Pack.y,0.16,0.98)',prop.MP_ROUGHNESS),
                  ('TC.x>15.0 ? Pack.z : 0.',prop.MP_METALLIC),
                  ('TC.x>15.0 ? 0.28 : (TC.x>7.0 ? 0.18 : 0.16)',prop.MP_SPECULAR)]):
                value=custom(-350,row*750+i*140,'Cloth response','return '+expr+';',types.CMOT_FLOAT1,{'TC':uv,'Pack':mix})
                L.connect_material_property(value,'',attr)
    errors=L.recompile_material(mat)
    if errors:
        raise RuntimeError('Capelet shading failed '+str(list(errors)))
    persist(mat)
    print('PAVEL_A_CAPE_MATERIAL',path,flush=True)
    return mat


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    E.make_directory(FOLDER)
    material=capelet_material()
    data,digest=read_mesh_json(SRC/'PavelRobe_A.json')
    path=SRC/'PavelCloth_A.json'
    template=E.load_asset('/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base')
    policy=E.load_asset(SET_GAME+'/Robe/DA_OS_Robe_LODPolicy')
    slots=data['material_slots']
    mats=[]
    for slot in slots:
        if slot=='RobeStole':
            mats.append(material)
        else:
            source={'RobeSkirt':'Skirt','RobeSimulationProxy':'TaupeWaistcoat',
                    'StoleSimulationProxy':'TaupeWaistcoat'}.get(slot,slot.removeprefix('OS_'))
            mats.append(E.load_asset(SET_GAME+'/Materials/M_OS_'+source))
    if not policy or not template or not all(mats):
        raise RuntimeError('Missing Jason or scholar robe dependency')
    asset=E.load_asset(PKG) if E.does_asset_exist(PKG) else A.duplicate_asset(NAME,FOLDER,template)
    native,_=G.copy_mesh_from_skeletal_mesh(template,u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0))
    asset.set_editor_property('physics_asset',None)
    asset.set_editor_property('lod_settings',None)
    asset.set_editor_property('post_process_anim_blueprint',None)
    lods=S.get_lod_count(asset)
    if lods>1:
        S.remove_lods(asset,list(range(lods-1,0,-1)))
    build=S.get_lod_build_settings(asset,0)
    build.set_editor_property('use_full_precision_u_vs',True)
    build.set_editor_property('recompute_normals',False)
    S.set_lod_build_settings(asset,0,build)
    write=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,
        new_material_slot_names=slots,enable_recompute_normals=False,enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    simplify=u.GeometryScriptSimplifyMeshOptions(preserve_vertex_positions=True,allow_seam_smoothing=False,allow_seam_splits=False)
    proxies={'RobeSimulationProxy','StoleSimulationProxy'}
    for li,limit in enumerate((39000,24000,10500)):
        skip=proxies|{'RobeStole','OS_AgedBrass'} if li==0 else proxies
        geo=build_dm_from_json(filter_omit_slots(data,skip),native_dm=native,with_weights=True)
        if geo.get_triangle_count()>limit:
            u.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(geo,limit,simplify)
        u.GeometryScript_MeshRepair.compact_mesh(geo)
        if li==0:
            for section in ('OS_AgedBrass','RobeStole','RobeSimulationProxy','StoleSimulationProxy'):
                append_slot_to_dm(geo,data,section,native)
        print('PAVEL_A_LOD',li,geo.get_triangle_count(),flush=True)
        _,result=G.copy_mesh_to_skeletal_mesh(geo,asset,write,u.GeometryScriptMeshWriteLOD(lod_index=li))
        if result!=u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError('Cannot write LOD '+str(li))
    asset.set_editor_property('lod_settings',policy)
    for li in range(3):
        build=S.get_lod_build_settings(asset,li)
        build.set_editor_property('use_full_precision_u_vs',True)
        build.set_editor_property('recompute_normals',False)
        S.set_lod_build_settings(asset,li,build)
    if not u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(asset,str(path)):
        raise RuntimeError('Pavel robe cloth binding failed')
    cloths=[c.get_name() for c in asset.get_editor_property('mesh_clothing_assets')]
    if len(cloths)!=2:
        raise RuntimeError('Both the skirt and the capelet need their own cloth asset')
    E.set_metadata_tag(asset,'Pavel.Selection','Nova A | R15-v02 R8-v04')
    persist(asset)
    receipt=dict(mesh=asset.get_path_name(),material=material.get_path_name(),cloth=cloths,source=str(SRC),
        source_sha256=digest,collision=str(path),runtime_tested=False)
    (OUT/'robe.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print('PAVEL_A_ROBE_SAVED',PKG,cloths,flush=True)


if __name__=='__main__':
    main()
