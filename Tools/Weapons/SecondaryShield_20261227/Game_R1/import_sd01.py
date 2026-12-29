"""Legacy FBX static-mesh import for the dedicated SD01Art host. All source positions are already in their mounted frame."""
from pathlib import Path
import unreal as u, os, json
batch=Path(os.environ['SD01_BATCH']);src=Path(os.environ['SD01_SOURCE']);mode=os.environ['SD01_MODE']
base='/Game/Weapons/TacticalDevices20260913/SD01_R2'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('Use the SD01Art authoring host')
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary;M=u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.Texture 0')
packages=[]
def persist(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save failed '+o.get_path_name())
    packages.append(o.get_path_name().split('.')[0])
def task(fn,d,n,opt=None):
    item=u.AssetImportTask();item.filename=str(fn);item.destination_name=n;item.destination_path=d
    item.automated=True;item.replace_existing=True;item.replace_existing_settings=True;item.save=False
    if opt:
        item.options=opt;item.factory=u.FbxFactory()
    A.import_asset_tasks([item])
    if not item.imported_object_paths:raise RuntimeError('Import '+str(fn))
    o=u.load_asset(d+'/'+n)
    if not o:raise RuntimeError(str(item.imported_object_paths))
    return o

def graph(seat,T):
    folder=base+'/Materials'
    name='M_SD01_MachinedSeat_4K' if seat else 'M_SD01_Graphite_4K'
    m=E.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    def node(kind,x=0,y=0):return M.create_material_expression(m,getattr(u,'MaterialExpression'+kind),x,y)
    def param(name,default):
        p=node('ScalarParameter');p.set_editor_property('parameter_name',name);p.set_editor_property('default_value',default);return p
    def wire(a,b,port,src=''):
        if not M.connect_material_expressions(a,src,b,port):raise RuntimeError('Wire '+port)
    def plug(a,prop,pin=''):
        if not M.connect_material_property(a,pin,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError('Plug '+prop)
    def sample(key):
        a=node('TextureSample')
        a.set_editor_property('texture',T[key])
        sampler={'NormalDX':'NORMAL','ORM':'MASKS','FieldMask':'MASKS'}.get(key,'COLOR')
        a.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        return a
    def expr(name,code,inputs):
        q=node('Custom');q.set_editor_property('description',name);q.set_editor_property('code',code)
        q.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        fields=[]
        for k,_ in inputs:
            field=u.CustomInput();field.set_editor_property('input_name',k);fields.append(field)
        q.set_editor_property('inputs',fields)
        for k,src in inputs:wire(src,q,k)
        return q
    m.set_editor_property('two_sided',False)
    orm=sample('ORM');bc=sample('BaseColor')
    plug(orm,'AMBIENT_OCCLUSION','R');plug(orm,'METALLIC','B')
    wet=node('LinearInterpolate');wet.set_editor_property('const_b',.135)
    wire(orm,wet,'A','G');wire(param('WeaponWetness',0.),wet,'Alpha');plug(wet,'ROUGHNESS')
    plug(sample('NormalDX'),'NORMAL')
    if seat:plug(bc,'BASE_COLOR')
    else:
        field=sample('FieldMask')
        dyn=[('Field',field),('Charge',param('ShieldCharge',1.)),('Danger',param('DangerRed',0.))]
        plug(expr('Cut sapphire and charge windows',"""
float glass=saturate(Field.r);
float led=step(0.16,Field.b);
float fill=step(Field.b-0.31,saturate(Charge));
float3 tint=lerp(float3(0.05,0.46,1),float3(1,0.046,0.021),saturate(Danger));
float3 c=lerp(Paint.rgb,lerp(Paint.rgb,float3(1,0.035,0.022)*max(Paint.b,0.06),Danger)*lerp(0.31,1.0,Charge),glass);
return lerp(c,lerp(float3(.012,.018,.027),tint*.54,fill),led);
""",[('Paint',bc)]+dyn),'BASE_COLOR')
        plug(expr('Charge and warning emitters',"""
float3 tint=lerp(float3(.04,.46,1.),float3(1.,.025,.012),saturate(Danger));
float3 core=lerp(Glow.rgb,tint*Glow.b,saturate(Danger))*lerp(.08,1.,Charge);
return lerp(core,tint*(.38*step(Field.b-.31,saturate(Charge))),step(.16,Field.b));
""",[('Glow',sample('Emissive'))]+dyn),'EMISSIVE_COLOR')
    M.layout_material_expressions(m);M.recompile_material(m);persist(m)

def arc():
    # Reuse the R6 material generator, not the AKM asset. Keep the ADS aperture,
    # hit flash and break indicators while thinning the secondary lattice.
    import ast
    source=Path(os.environ['SD01_PROJECT'])/'SourceAssets/AKM/BlackFalconR6/UEImport/import_r6_and_shield_ue.py'
    tree=ast.parse(source.read_text(encoding='utf-8-sig'))
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('wire','build_gun_shield_material')]
    class FaintArc(ast.NodeTransformer):
        def visit_Constant(self,n):
            if not isinstance(n.value,str):return n
            if n.value=='M_AKM_GunShield_Arc':n.value='M_SD01_Arc'
            if 'float3 colDeepBlue' in n.value:
                n.value=n.value.replace('0.008, 0.165, 0.840','0.056, 0.307, 0.665').replace('0.065, 0.720, 1.000','0.22, 0.645, 0.90')
                n.value=n.value.replace('hexField1P * 0.14','hexField1P * 0.061').replace('innerRail3P * 0.24','innerRail3P * 0.07')
                n.value=n.value.replace('return float4(finalEmissive, finalOpacity);',"""
float impact = saturate(max(hf, red*.82));
float alpha = lerp(lerp(.54,.47,fpFactor),.83,impact);
return float4(finalEmissive * lerp(.75,.94,impact), finalOpacity*alpha);
""")
            return n
    def create(folder,name,cls,factory):
        return E.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else A.create_asset(name,folder,cls,factory)
    ns=dict(ue=u,ASSETS=E,GRAPH=M,SHIELD_DIR=base+'/Materials',save_asset=persist,ensure_asset=create)
    exec(compile(FaintArc().visit(tree),str(source),'exec'),ns)
    ns['build_gun_shield_material'](E.load_asset('/Game/Weapons/AKMBlackFalcon/R6/Surface/T_BF_Crystal_R6_Fracture'))

def surface():
    for seat in (False,True):
        T={}
        for key in ('BaseColor','NormalDX','ORM')+(() if seat else ('Emissive','FieldMask')):
            n='T_SD01_'+('Seat_' if seat else '')+key+'_4K'
            t=task(src/'Textures'/(n+'.png'),base+'/Textures',n)
            t.set_editor_property('srgb',key in ('BaseColor','Emissive'))
            t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'NormalDX':'TC_NORMALMAP','ORM':'TC_MASKS','FieldMask':'TC_MASKS'}.get(key,'TC_BC7')))
            t.set_editor_property('lod_group',getattr(u.TextureGroup,'TEXTUREGROUP_WEAPON_NORMAL_MAP' if key=='NormalDX' else 'TEXTUREGROUP_WEAPON'))
            t.set_editor_property('never_stream',False)
            if key=='NormalDX':t.set_editor_property('flip_green_channel',False)
            T[key]=t;persist(t)
        graph(seat,T)
    arc()
    name='tactical_secondary_shield'
    icon=task(batch/(name+'.png'),'/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms',name)
    icon.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    icon.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    icon.set_editor_property('srgb',True);persist(icon)
def meshes():
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    defs=json.loads((src/'SD01_manifest.json').read_text(encoding='utf8'))['variants']
    for key,row in defs.items():
        n='SM_SD01_'+key
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh=True;opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False;opt.import_animations=False;opt.override_full_name=True
        d=opt.static_mesh_import_data;d.combine_meshes=True;d.auto_generate_collision=False;d.remove_degenerates=True;d.generate_lightmap_u_vs=False;d.build_nanite=False
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        paths=[src/p['file'] for p in row['files']]
        if mode=='finish':
            mesh=E.load_asset(base+'/Meshes/'+n)
        else:
            mesh=task(paths[0],base+'/Meshes',n,opt)
            for j,p in enumerate(paths[1:],1):
                if sm.import_lod(mesh,j,str(p))!=j:raise RuntimeError('LOD import '+str(p))
        for j in range(4):
            cfg=sm.get_lod_build_settings(mesh,j)
            for flag,value in {'remove_degenerates':True,'use_full_precision_u_vs':True,
                    'use_high_precision_tangent_basis':True,'recompute_normals':False,
                    'use_mikk_t_space':True,'recompute_tangents':True}.items():
                cfg.set_editor_property(flag,value)
            sm.set_lod_build_settings(mesh,j,cfg)
        if not sm.set_lod_screen_sizes(mesh,[1.,.105,.047,.019]):raise RuntimeError('LOD distances '+n)
        if len(mesh.static_materials)!=2:raise RuntimeError('Unexpected material slots '+n)
        for i,slot in enumerate(mesh.static_materials):
            label=str(slot.get_editor_property('material_slot_name')).lower()
            mesh.set_material(i,u.load_asset(base+'/Materials/'+('M_SD01_MachinedSeat_4K' if 'seat' in label or (i==1 and 'graphite' not in label) else 'M_SD01_Graphite_4K')))
        for tag,loc in row['sockets_ue_cm'].items():
            socket=mesh.find_socket(tag)
            if not socket:
                socket=u.StaticMeshSocket(outer=mesh);socket.set_editor_property('socket_name',tag);mesh.add_socket(socket)
            socket.set_editor_property('relative_location',u.Vector(*loc))
        # Keep the authored near levels. Distant adapter-heavy variants use
        # the reduction applied to the existing level, not a new LOD0 chain.
        if mode!='finish':
            import sys
            sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'SessionCloseout_20261229'))
            from sd_far import fit_far
            fit_far(sm,mesh)
        mesh.modify();persist(mesh)
        u.log('SD01_SAVED '+n)
for step,fn in (('surface',surface),('mesh',meshes)):
    if mode in (step,'all') or (step=='mesh' and mode=='finish'):
        offset=len(packages)
        fn()
        (batch/(step+'.json')).write_text(json.dumps(packages[offset:],indent=2))
u.log('SD01_STAGE_DONE '+str(len(packages)))
