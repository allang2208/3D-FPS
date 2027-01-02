"""Rebuild WD-CORE-R01 offline from six editable scenes, two original shader recipes and the approved icon masters."""
from pathlib import Path
import ast,datetime,hashlib,json,os,re,shutil,struct,subprocess,sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/WoodCore-01a2cd38'
LIB=HERE.parents[1]
RACK=LIB/'CampfireFoodCloseout/RACK'
WEAPON=LIB/'WeaponCloseout'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
CONTENT=ROOT/'Content'
UI=CONTENT/'ColdSteelData'
ART=ROOT/'SourceAssets'
BASE=ART/'WoodCoreMaterials20261026'
TIER=ART/'CraftingMaterialTiers20261026'
CODE=ROOT/'Source/FPSGAME/Building'
ID='WD-CORE-R01'
sys.path[:0]=[str(RACK),str(WEAPON)]
from compare import fbx,child,arr,props,expanded,corners,exact_reference,source_payload

def need(value,why):
    if not value:
        raise ValueError(why)

def load(p):
    return json.loads(p.read_bytes())

def write(p,v):
    with p.open('x',encoding='utf8') as f:
        json.dump(v,f,indent=2,ensure_ascii=False)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def package(name):
    need(name.startswith('/Game/Items/'),name)
    return CONTENT/(name.split('.')[0][6:]+'.uasset')

def package_name(file):
    return '/Game/'+file.relative_to(CONTENT).with_suffix('').as_posix()

def source_paths():
    """Only six wood records are selected from the shared crafting material authoring suite."""
    rows={}
    for branch,source,folder,material,shader in (
        ('WoodCores',BASE,'WoodCores20261026','M_WoodCore','wood_core_surface.hlsl'),
        ('CraftingMaterialTiers',TIER,TIER.name,'M_WoodTier','wood_surface.hlsl')):
        for spec in load(source/('cores.json' if source==BASE else 'materials.json')):
            if not spec['id'].startswith('wood_core_'):continue
            key=spec['key']
            mesh='SM_WoodCore_'+key
            stem=mesh if source==TIER else 'WoodCore_'+key
            rows[spec['id']]=dict(spec=spec,branch=branch,source=source,mesh=mesh,
                master=source/'Blends'/(stem+'.blend'),approved=source/'Export'/(mesh+'.fbx'),
                png=source/'Icons'/(spec['id']+'.png'),shader=source/shader,
                parent=CONTENT/'Items'/folder/(material+'.uasset'))
    need(len(rows)==6,rows.keys())
    return rows

def inventory(rows):
    files={UI/'wood-cores.json',UI/'woodworking-recipes.json',ART/'WoodworkingSurfaceV2_20261026/stock_surface.hlsl',
           BASE/'cores.json',TIER/'materials.json',ROOT/'Tools/AssetPipeline/collection_icon_orientation.py'}
    for family in ('WoodCores','CraftingMaterialTiers'):
        files.update(ROOT/'Tools'/family/f for f in ('author_models.py','author_ue.py'))
    for kind in ('Materials','System','Job','WorldView'):
        files.add(CODE/('Woodworking'+kind+'.cpp'))
    entries=load(UI/'items.json')
    lookup=load(UI/'wood-cores.json')['cores']
    need({c['item']for c in lookup}==set(rows),'wood core catalog')
    for core in lookup:
        ident=core['item'];row=rows[ident];entry=entries[ident]
        files.update(row[k] for k in ('master','approved','png','parent','shader'))
        files.update(row['source']/n for n in ('model-authoring.json','ue-authoring.json','installation.json'))
        icon=UI/entry['ue_icon']
        files.update((package(entry['world_mesh']),package(core['material']),icon))
        if icon.with_suffix('.uasset').is_file():files.add(icon.with_suffix('.uasset'))
    fields=('id','name','ue_icon','world_mesh','stack_max','maxStack','grid_w','grid_h')
    return dict(id=ID,files={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)},
        items={k:{field:entries[k][field] for field in fields}for k in rows},
        blender=sha(BLENDER))

def shader_from_recipe(script,base,name):
    # Replay only the literal wood substitutions, never the mixed UE importer.
    tree=ast.parse(script.read_bytes())
    sequence=[]
    for node in sorted((n for n in ast.walk(tree)if isinstance(n,ast.Assign)),key=lambda n:n.lineno):
        if len(node.targets)!=1 or getattr(node.targets[0],'id',None)!=name:continue
        expr=node.value;ops=[]
        while isinstance(expr,ast.Call) and getattr(expr.func,'attr',None)=='replace':
            a,b=expr.args
            ops.append((ast.literal_eval(a),ast.literal_eval(b)))
            expr=expr.func.value
        if ops:
            need(getattr(expr,'id',None)==name,script)
            sequence.extend(reversed(ops))
    need(sequence,script)
    for old,new in sequence:
        need(old in base,old)
        base=base.replace(old,new)
    return base

def produce(rows,job):
    isolated=job/'isolated'
    (isolated/'Blends').mkdir(parents=True)
    for row in rows.values():
        p=row['master']
        shutil.copyfile(p,isolated/'Blends'/p.name)
        need(sha(p)==sha(isolated/'Blends'/p.name),p)
    shutil.copyfile(HERE/'produce.py',isolated/'produce.py')
    tmp=job/'private';tmp.mkdir()
    env=os.environ.copy()
    for key in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','TEMP','TMP','TMPDIR'):
        env[key]=str(tmp)
    env['PYTHONDONTWRITEBYTECODE']='1'
    with (job/'blender.log').open('xb')as log:
        subprocess.run([str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3',
                    '--python-exit-code','2','-P',str(isolated/'produce.py')],cwd=isolated,
                    env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    icons=job/'Icons';icons.mkdir()
    for row in rows.values():
        shutil.copyfile(row['png'],icons/row['png'].name)
    shared=(ART/'WoodworkingSurfaceV2_20261026/stock_surface.hlsl').read_text(encoding='utf-8-sig')
    for family,var,name in [('WoodCores','shader','wood_core_surface.hlsl'),('CraftingMaterialTiers','wood','wood_surface.hlsl')]:
        s=shader_from_recipe(ROOT/'Tools'/family/'author_ue.py',shared,var)
        with (job/name).open('x',encoding='utf8',newline='\n')as f:f.write(s)
    return load(isolated/'geometry.json')

def mesh_check(f,ref,target,geo):
    meshes,slots,settings=fbx(f)
    need(set(meshes)=={f.stem}and slots==[geo['material']],f)
    result=exact_reference(ref,meshes,slots,settings)
    result['reference']=ref.relative_to(ROOT).as_posix()
    need(result['exactArrays']==11,result)
    mesh,model=meshes[f.stem]
    tr=props(model)
    need(settings['UnitScaleFactor']==[100.] and settings['UpAxis']==[2] and settings['FrontAxis']==[1],f)
    need(np.allclose(tr.get('Lcl Scaling',[1]*3),1) and np.allclose(tr.get('Lcl Translation',[0]*3),0)
         and np.allclose(tr['Lcl Rotation'],[0,0,180],atol=1e-5,rtol=0),tr)
    e,l,bulk=source_payload(target)
    xyz=arr(mesh,b'Vertices').reshape(-1,3)*[100,-100,100]
    need(len(xyz)==geo['vertices']==len(e['Vertices__Position']),f)
    ids=arr(mesh,b'PolygonVertexIndex')
    order,face,_=corners(ids,e,f.stem,xyz)
    tri=e['Triangles__VertexInstanceIndex'].ravel()
    uv=expanded(mesh,b'UV')[order];uv[:,1]=1-uv[:,1]
    normal=expanded(mesh,b'Normal')[order]*[1,-1,1]
    col=child(mesh,b'LayerElementColor')
    color=arr(col,b'Colors').reshape(-1,4)[arr(col,b'ColorIndex')[order]]
    ids=arr(child(mesh,b'LayerElementMaterial'),b'Materials')
    need(slots==l['names']['PolygonGroups__ImportedMaterialSlotName'] and
         np.array_equal(np.broadcast_to(ids,(geo['polygons'],))[face],e['Triangles__PolygonGroupIndex']),slots)
    need(np.array_equal(color>.5,e['VertexInstances__Color'][tri]>.5),'surface role')
    err={label:float(np.max(np.abs(a-b)))for label,a,b in (
        ('positionCm',xyz,e['Vertices__Position']),('uv',uv,e['VertexInstances__TextureCoordinate'][tri]),
        ('normal',normal,e['VertexInstances__Normal'][tri]),('color',color,e['VertexInstances__Color'][tri]))}
    need(err['positionCm']<=2e-6 and err['uv']<=1e-6 and err['normal']<=1e-6 and err['color']<.009,err)
    (src,digest),=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',target.read_bytes()))
    need(Path(os.path.normpath(target.parent/src.decode('utf8')))==ref and hashlib.md5(ref.read_bytes()).hexdigest()==digest.decode(),f)
    return dict(**result,outputSHA256=sha(f),importMD5=digest.decode(),ueBulkSHA256=bulk,
                vertices=len(xyz),polygons=geo['polygons'],triangles=len(tri)//3,maxError=err,
                endGrainMaskExact=True,orientedTriangles=True,materialByTriangleExact=True,slots=slots)

def material_check(row,job,mesh,mi):
    spec=row['spec']
    parent=row['parent']
    program=(job/row['shader'].name).read_text(encoding='utf-8')
    need(program==row['shader'].read_text(encoding='utf-8-sig') and program.strip().encode() in parent.read_bytes(),parent)
    b=mi.read_bytes()
    need(package_name(mi).encode()+b'\0' in mesh.read_bytes()and package_name(parent).encode()+b'\0' in b,mi)
    if row['source']==BASE:
        params={'GrainScale':'grain','SpiritGlow':'glow','RoughnessOffset':'rough',
                'WoodDark':'low','WoodLight':'high'}
    else:
        params={'GrainScale':'grain','WarpScale':'warp','BaseRoughness':'roughness',
                'TintDark':'low','TintLight':'high'}
    # Parameter signatures supplement the byte-pinned instances and validated package links.
    for name,key in params.items():
        value=spec[key]
        encoded=struct.pack('<4f',*value,1.0) if isinstance(value,list) else struct.pack('<f',value)
        need(name.encode()+b'\0' in b and encoded in b,(mi,key))
    saved=load(row['source']/'ue-authoring.json')['saved_assets']
    installed=load(row['source']/'installation.json')['installed_assets']
    for p in (parent,mi,mesh):
        obj=package_name(p)+'.'+p.stem
        need(obj in saved and obj in installed,obj)
    return dict(parent=package_name(parent),parentSHA256=sha(parent),shader=row['shader'].name,
                codeSHA256=hashlib.sha256(program.encode()).hexdigest(),shaderMatchesSavedPackage=True,
                instance=package_name(mi),instanceSHA256=sha(mi),parameterSignatures={k:spec[v]for k,v in params.items()})

def consumers():
    recipes=load(UI/'woodworking-recipes.json')['recipes']
    active=[x['id'] for x in recipes if not x.get('metal_count')]
    other=[x['id'] for x in recipes if x.get('metal_count')]
    need(set(active)=={'woodwork_bow','woodwork_bow_woodsteel','woodwork_staff'},active)
    need(set(other)=={'woodwork_bow_frontier_compound','woodwork_wooden_buckler'},other)
    points={
        'WoodworkingMaterials.cpp':['ColdSteelData/wood-cores.json','Recipe->MetalCount>0?MetalCatalog:CoreCatalog',
             'if(HasPendingJob())return Job().Core','Job().PaidMaterials'],
        'WoodworkingSystem.cpp':['LoadCores()','TEXT("wood.start")'],
        'WoodworkingJob.cpp':['Pending.Core=Core()','Pending.MaterialBonus=MaterialBonus()'],
        'WoodworkingWorldView.cpp':['StockMaterial=TSoftObjectPtr<UMaterialInterface>(Core->Material)']}
    sites={}
    for name,terms in points.items():
        lines=(CODE/name).read_text(encoding='utf-8-sig').splitlines()
        sites[name]={term:[i for i,line in enumerate(lines,1)if term in line] for term in terms}
        need(all(sites[name].values()),sites[name])
    return dict(freshWoodcoreRecipes=active,newMetalRecipes=other,respectPaidCoreAndMaterials=True,locations=sites)

def run(stage,label):
    need(stage in ('trial','official')and re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',label),'stage or label')
    job=WORK/label
    need(not job.exists() and job.resolve()==job and Path.cwd()==ROOT,job)
    rows=source_paths()
    pins=load(HERE/'inputs.json')
    need(pins==inventory(rows),'Review changed input before rebuilding')
    files={str((ROOT/p).resolve().as_posix()):h for p,h in pins['files'].items()}
    helpers=[HERE/'produce.py',HERE/'rebuild.py',HERE/'inputs.json',RACK/'compare.py',WEAPON/'blocks.py',WEAPON/'mesh_layers.py']
    tools={p.relative_to(ROOT).as_posix():sha(p)for p in helpers}
    geometry=produce(rows,job)
    reports={}
    data=load(UI/'wood-cores.json')
    need(data['core_count']==1 and len(data['cores'])==6,'core slots')
    for c in data['cores']:
        ident=c['item']
        row=rows[ident]
        spec=row['spec']
        item=pins['items'][ident]
        need(item['id']==ident and item['name']==c['name']==spec['name']and c['damage_bonus']==spec['bonus'],ident)
        need((item['grid_w'],item['grid_h'],item['stack_max'],item['maxStack'])==(2,1,20,20),ident)
        model=geometry[row['mesh']]
        receipt,=[x for x in load(row['source']/'model-authoring.json')if x['id']==ident]
        need(receipt['mesh']==row['mesh'] and model['sizeCM']==receipt['dimensions_cm']==[30,7,5],receipt)
        need(model['polygons']==receipt['polygons']and model['vertices']==receipt['vertices'],receipt)
        need(model['redCorners']>0 and model['nodes']>0 and model['links']>0,ident)
        need(model['alpha'] and model['camera']=='ORTHO' and model['resolution']==[768,384],ident)
        mesh=package(item['world_mesh']);mi=package(c['material'])
        need(mesh.stem==row['mesh']and mi.stem=='MI_WoodCore_'+spec['key'],ident)
        fb=mesh_check(job/'isolated/Export'/row['approved'].name,row['approved'],mesh,model)
        mat=material_check(row,job,mesh,mi)
        ico=job/'Icons'/row['png'].name
        current=UI/item['ue_icon']
        pixels=ico.read_bytes()
        need(pixels==current.read_bytes() and pixels[:8]==b'\x89PNG\r\n\x1a\n' and
            struct.unpack('>IIBB',pixels[16:26])==(768,384,8,6),ico)
        iconpack=current.with_suffix('.uasset')
        png=dict(current=item['ue_icon'],size=model['resolution'],sha256=sha(ico),sameBytes=True)
        if iconpack.is_file():
            digest=hashlib.md5(pixels).hexdigest()
            need(digest.encode()in iconpack.read_bytes(),iconpack)
            png.update(package=package_name(iconpack),importMD5=digest,packageSHA256=sha(iconpack))
        reports[ident]=dict(name=c['name'],branch=row['branch'],damageBonus=c['damage_bonus'],
            gameMesh=item['world_mesh'],packageSHA256=sha(mesh),authored=model,fbx=fb,material=mat,icon=png)
    need(pins==inventory(rows) and all(sha(ROOT/n)==h for n,h in tools.items()),'input drift')
    out=dict(id=ID,stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
        inputs=dict(files=files,items=pins['items'],blender=pins['blender']),tools=tools,
        cores=reports,consumers=consumers(),totalArrays=sum(v['fbx']['exactArrays'] for v in reports.values()),
        ueRun=False,runtimeTested=False,rendered=False,
        scope='六个可编辑母版分别导出，离线重制木纹着色器并核对实物。图标从定稿原图复取。保留既有工件、联机逻辑及共用供体。')
    write(job/'evidence.json',out)
    print(ID,stage,len(reports),out['totalArrays'],job/'evidence.json')

if __name__=='__main__':
    run(*sys.argv[1:])
