"""Legacy FBX static-mesh import for the dedicated BL01Art host. All source positions are already in their mounted frame."""
from pathlib import Path
import unreal as u, os, json
batch=Path(os.environ['BL01_BATCH']);src=Path(os.environ['BL01_SOURCE']);mode=os.environ['BL01_MODE']
base='/Game/Weapons/TacticalDevices20260913/BL01_R3'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Stage').resolve():raise RuntimeError('Use the BL01Art authoring host')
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
def graph(poly,T):
    name='M_BL01_'+('Polymer715' if poly else 'Graphite')
    folder=base+'/Materials'
    m=E.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    def node(cls,x,y):return M.create_material_expression(m,cls,x,y)
    def const(v,x,y):
        a=node(u.MaterialExpressionConstant,x,y);a.set_editor_property('r',v);return a
    def op(cls,a,b,x,y,pin=''):
        o=node(cls,x,y)
        if not M.connect_material_expressions(a,pin,o,'A') or not M.connect_material_expressions(b,'',o,'B'):raise RuntimeError('Expression inputs')
        return o
    def plug(a,key,pin=''):
        if not M.connect_material_property(a,pin,getattr(u.MaterialProperty,'MP_'+key)):raise RuntimeError('Material input '+key)
    def sample(key,y):
        a=node(u.MaterialExpressionTextureSample,-1260,y)
        a.set_editor_property('texture',T[key])
        sampler={'NormalDX':'NORMAL','ORM':'MASKS','ShellMask':'MASKS'}.get(key,'COLOR')
        a.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        return a
    plug(sample('BaseColor',-540),'BASE_COLOR')
    orm=sample('ORM',-235);plug(orm,'AMBIENT_OCCLUSION','R')
    if poly:
        mask=sample('ShellMask',85)
        for n,(channel,key,value) in enumerate([('G','ROUGHNESS',.56),('B','METALLIC',0.)]):
            lerp=node(u.MaterialExpressionLinearInterpolate,-500,50+n*190)
            lerp.set_editor_property('const_b',value)
            M.connect_material_expressions(orm,channel,lerp,'A');M.connect_material_expressions(mask,'R',lerp,'Alpha')
            plug(lerp,key)
    else:plug(orm,'ROUGHNESS','G');plug(orm,'METALLIC','B')
    plug(sample('NormalDX',415),'NORMAL')
    plug(op(u.MaterialExpressionMultiply,sample('Emissive',720),const(22.,-950,930),-535,744),'EMISSIVE_COLOR')
    M.layout_material_expressions(m);M.recompile_material(m);persist(m)
def surface():
    T={}
    for key in ('BaseColor','NormalDX','ORM','Emissive','ShellMask'):
        n='T_BL01_'+key+'_4K'
        t=task(src/'Textures'/(n+'.png'),base+'/Textures',n)
        t.set_editor_property('srgb',key in ('BaseColor','Emissive'))
        t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'NormalDX':'TC_NORMALMAP','ORM':'TC_MASKS','ShellMask':'TC_MASKS'}.get(key,'TC_DEFAULT')))
        t.set_editor_property('lod_group',getattr(u.TextureGroup,'TEXTUREGROUP_WEAPON_NORMAL_MAP' if key=='NormalDX' else 'TEXTUREGROUP_WEAPON'))
        t.set_editor_property('never_stream',False)
        if key=='NormalDX':t.set_editor_property('flip_green_channel',False)
        T[key]=t;persist(t)
    graph(False,T);graph(True,T)
def meshes():
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    defs=json.loads((src/'BL01_manifest.json').read_text(encoding='utf8'))['variants']
    for key,row in defs.items():
        n='SM_BL01_'+key
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh=True;opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False;opt.import_animations=False;opt.override_full_name=True
        d=opt.static_mesh_import_data;d.combine_meshes=True;d.auto_generate_collision=False;d.remove_degenerates=False;d.generate_lightmap_u_vs=False;d.build_nanite=False
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        paths=[src/p['file'] for p in row['files']]
        mesh=task(paths[0],base+'/Meshes',n,opt)
        for j,p in enumerate(paths[1:],1):
            if sm.import_lod(mesh,j,str(p))!=j:raise RuntimeError('LOD import '+str(p))
        if not sm.set_lod_screen_sizes(mesh,[1.,.061,.019]):raise RuntimeError('LOD distances '+n)
        mat=u.load_asset(base+'/Materials/M_BL01_'+('Polymer715' if key=='DanWesson715' else 'Graphite'))
        if not mat:raise RuntimeError('Missing material')
        for i in range(len(mesh.static_materials)):mesh.set_material(i,mat)
        for tag,loc in row['sockets_ue_cm'].items():
            socket=mesh.find_socket(tag)
            if not socket:
                socket=u.StaticMeshSocket(outer=mesh);socket.set_editor_property('socket_name',tag);mesh.add_socket(socket)
            socket.set_editor_property('relative_location',u.Vector(*loc))
        mesh.modify();persist(mesh)
        u.log('BL01_SAVED '+n)
for step,fn in (('surface',surface),('mesh',meshes)):
    if mode in (step,'all'):
        offset=len(packages)
        fn()
        (batch/(step+'.json')).write_text(json.dumps(packages[offset:],indent=2))
u.log('BL01_STAGE_DONE '+str(len(packages)))
