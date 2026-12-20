"""Build the S12K RD-01 game packages inside the isolated UE host."""
from pathlib import Path
import json, unreal as u
import mesh_io as io
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
sm=io.SM_SUB
packages=[]
limits={}
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save failed '+o.get_path_name())
    packages.append(o.get_path_name().split('.')[0])
    u.log('RD01 saved '+packages[-1])
    return o
def texture(group,key):
    name='T_RD01_'+group+'_'+key+'_4K'
    folder=base+'/Textures'
    task=u.AssetImportTask()
    task.filename=str(src/'Textures'/(name+'.png'))
    task.destination_path=folder
    task.destination_name=name
    task.automated=True
    task.replace_existing=True
    task.replace_existing_settings=True
    task.save=False
    A.import_asset_tasks([task])
    if not task.imported_object_paths:raise RuntimeError('Import '+name)
    t=E.load_asset(folder+'/'+name)
    cap=(4096 if key!='ORM' else 2048) if group=='Housing' else (1024 if key=='Emissive' else 2048)
    t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'NormalDX':'TC_NORMALMAP','ORM':'TC_MASKS'}.get(key,'TC_DEFAULT')))
    t.set_editor_property('srgb',key in ('BaseColor','Emissive'))
    t.set_editor_property('lod_group',getattr(u.TextureGroup,'TEXTUREGROUP_WEAPON_NORMAL_MAP' if key=='NormalDX' else 'TEXTUREGROUP_WEAPON'))
    t.set_editor_property('max_texture_size',cap)
    t.set_editor_property('never_stream',False)
    if key=='NormalDX':t.set_editor_property('flip_green_channel',False)
    limits[name]=cap
    return persist(t)
def material(label):
    folder=base+'/Materials'
    name='M_S12K_RD01_'+label
    m=E.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    def node(kind,**args):
        a=L.create_material_expression(m,getattr(u,'MaterialExpression'+kind),-500,0)
        for k,v in args.items():a.set_editor_property(k,v)
        return a
    def wire(a,b,pin='',output=''):
        if not L.connect_material_expressions(a,output,b,pin):raise RuntimeError(str(b)+' '+pin)
    def op(kind,a,b):
        t=node(kind);wire(a,t,'A');wire(b,t,'B');return t
    def plug(a,prop,output=''):
        if not L.connect_material_property(a,output,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(label+' '+prop)
    def value(c):return node('Constant',r=float(c))
    def rgb(r,g,b):return node('Constant3Vector',constant=u.LinearColor(r,g,b,1.))
    def sample(key):
        t=texture(label,key)
        kind={'NormalDX':'NORMAL','ORM':'MASKS'}.get(key,'COLOR')
        return node('TextureSample',texture=t,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    if label in ('Housing','Optics'):
        plug(sample('BaseColor'),'BASE_COLOR')
        orm=sample('ORM')
        for key,ch in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:plug(orm,key,ch)
        plug(sample('NormalDX'),'NORMAL')
        if label=='Optics':plug(op('Multiply',sample('Emissive'),value(10)),'EMISSIVE_COLOR')
    else:
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property('two_sided',False)
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if label=='Lens' else u.BlendMode.BLEND_ADDITIVE)
        if label=='Lens':
            # Closed optical glass. Thin AR tint, no scene-colour fetch or secondary scene capture.
            fres=node('Fresnel',base_reflect_fraction=.125,exponent=3.4)
            plug(op('Multiply',fres,value(.32)),'OPACITY')
            plug(rgb(.032,.22,.19),'EMISSIVE_COLOR')
        else:
            dist=op('Distance',node('TextureCoordinate'),node('Constant2Vector',r=.5,g=.5))
            def ramp(a,b):
                r=node('SmoothStep',const_min=a,const_max=b)
                wire(dist,r,'Value')
                return op('Subtract',value(1),r)
            core=ramp(.085,.15);halo=ramp(.075,.45)
            halo=op('Multiply',halo,op('Multiply',halo,halo))
            energy=op('Add',op('Multiply',core,rgb(5.56,.016,.004)),op('Multiply',halo,rgb(1.24,.0006,.0006)))
            plug(energy,'EMISSIVE_COLOR');plug(value(1),'OPACITY')
    L.layout_material_expressions(m)
    L.recompile_material(m)
    return persist(m)

def install(key,seed,Y,mats,names,sizes):
    obj=E.load_asset(seed[key])
    obj.modify()
    if sm.get_lod_count(obj)>1:sm.remove_lods(obj)
    if key=='optic':
        for name,loc in seed['spec']['sockets_ue_cm'].items():
            obj.find_socket(name).set_editor_property('relative_location',u.Vector(*loc))
    ns=obj.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled',False)
    obj.set_editor_property('nanite_settings',ns)
    obj.set_editor_property('allow_cpu_access',False)
    counts=[]
    for i in range(len(sizes)):
        dm=u.DynamicMesh()
        io.UVS.set_num_uv_sets(dm,1)
        enable=getattr(io.MATS,'enable_material_i_ds',None)
        if enable:enable(dm)
        nt=io.append_bin_to_dm(dm,Y/(key+str(i)+'.bin'),0)
        opt=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=False,
               replace_materials=(i==0),new_materials=mats,new_material_slot_names=names,emit_transaction=False)
        _,status=io.AU.copy_mesh_to_static_mesh(dm,obj,opt,u.GeometryScriptMeshWriteLOD(lod_index=i))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(key+' LOD '+str(i))
        cfg=sm.get_lod_build_settings(obj,i)
        for k,v in dict(generate_lightmap_u_vs=False,use_full_precision_u_vs=key=='optic' and i<=1,use_high_precision_tangent_basis=key=='optic' and i<=1,
                        remove_degenerates=False,recompute_normals=False,recompute_tangents=True).items():cfg.set_editor_property(k,v)
        sm.set_lod_build_settings(obj,i,cfg)
        counts.append(nt)
    obj.set_editor_property('static_materials',[u.StaticMaterial(material_interface=m,material_slot_name=n) for n,m in zip(names,mats)])
    if not sm.set_lod_screen_sizes(obj,sizes):raise RuntimeError('Screen sizes '+key)
    if sm.get_simple_collision_count(obj) or sm.get_convex_collision_count(obj):sm.remove_collisions(obj)
    persist(obj)
    return dict(triangles=counts,screen_sizes=sizes,materials={n:m.get_path_name() for n,m in zip(names,mats)})
def run(seed,X,Y):
    global base,src
    base=seed['base']
    src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/X.parent.name/'Model_R2'
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.Texture 0')
    mats=[material(k) for k in ['Housing','Optics','Lens','Reticle']]
    orig=json.loads((Y/'original.json').read_text('utf8'))
    rail=E.load_asset(orig['seat']['slots'][1][1])
    if not rail:raise RuntimeError('Saiga interface steel missing')
    seat=install('seat',seed,Y,[rail],['Saiga12K_InterfaceMetal'],[1.,.07,.027])
    sight=install('optic',seed,Y,mats,['Panoramic_Body','RD01_Optics','Panoramic_Glass','Panoramic_Reticle'],[1.,.072,.032,.012])
    record=dict(packages=packages,optic=sight,seat=seat,textures=limits,sockets=seed['spec']['sockets_ue_cm'])
    (Y/'saved.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    u.log('RD01 complete '+str(record['optic']['triangles'])+' '+str(record['seat']['triangles']))
