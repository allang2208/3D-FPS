"""Read pinned authors in a fresh, cache-independent work folder and compare after production."""
from pathlib import Path
import sys,os,json,datetime,hashlib,subprocess,re,shutil,array,types
here=Path(__file__).resolve().parent
root=here.parents[4]
content=root/'Content'
blender=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,detail):
    if not ok:raise ValueError(detail)
def checked(record):
    p=root/record['path']
    require(sha(p)==record['sha256'],p)
    return p
def save(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2)
def produce(tag,stage,batch):
    require(tag in ('CRYSTAL','METALS','SULFUR') and stage in ('trial','official') and re.fullmatch('[A-Za-z0-9_-]{1,38}',batch),'tag, stage or batch')
    index=here.parent/tag/'sources.json'
    spec=read(index)
    require(spec['id']=='SMT-'+tag+'-R01',index)
    parent=root/'Work/SmeltProducts-01a2cd38'/(tag+'-'+batch)
    work=parent/'isolated'
    require(not parent.exists() and work.resolve()==work,work)
    work.mkdir(parents=True)
    for p in [checked(x)for x in spec['authors']]+[here/'produce.py']:
        shutil.copyfile(p,work/p.name)
        require(sha(p)==sha(work/p.name),p)
    env=os.environ.copy()
    for k in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','TMP','TEMP','TMPDIR'):
        env[k]=str(work/'tmp')
    (work/'tmp').mkdir()
    env['PYTHONDONTWRITEBYTECODE']='1'
    with (parent/'blender.log').open('xb') as log:
        subprocess.run([str(blender),'-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','2','-P',str(work/'produce.py'),'--',tag],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,env=env)
    original=read(work/'source.json')
    print(tag,stage,str(original)[:275],flush=True)
    return work,original,spec,index

def layers(p):
    if 'io_scene_fbx' not in sys.modules:
        mod=types.ModuleType('io_scene_fbx')
        mod.__path__=[str(blender.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx']=mod
    from io_scene_fbx.parse_fbx import parse
    tree,fmt=parse(str(p))
    def child(obj,key):return next(t for t in obj.elems if t.id==key)
    def props(o):return {v.props[0].decode():[x.decode() if isinstance(x,bytes) else x for x in v.props[4:]] for v in child(o,b'Properties70').elems}
    objs=child(tree,b'Objects').elems
    me,=[q for q in objs if q.id==b'Geometry']
    out={}
    def walk(node,k):
        for j,v in enumerate(node.props):
            if isinstance(v,array.array):out[k+'#'+str(j)]=(len(v),hashlib.sha256(v.tobytes()).hexdigest())
        for j,v in enumerate(node.elems):walk(v,k+'/'+str(j)+v.id.decode())
    walk(me,'')
    global_settings=props(child(tree,b'GlobalSettings'))
    transforms=[{k:v for k,v in props(obj).items() if k.startswith(('Lcl ','PreRotation','Geometric'))}for obj in objs if obj.id==b'Model']
    return dict(layers=out,geometry=me.props[1].split(b'\0')[0].decode(),transforms=transforms,units={k:global_settings[k] for k in ('UnitScaleFactor','UpAxis','FrontAxis','CoordAxis')},materials=[q.props[1].split(b'\0')[0].decode()for q in objs if q.id==b'Material'])
def compare(work,spec):
    fs={}
    for x in spec['compare']:
        model=checked(x)
        a=layers(model)
        f=work/model.name
        b=layers(f)
        require(a==b,(model.name, [k for k in a if a[k]!=b[k]], [k for k in a['layers'] if a['layers'][k]!=b['layers'].get(k)]))
        fs[f.name]=dict(arrays=len(a['layers']),original=x,rebuilt=sha(f),**a)
    return fs

def ue_record(p,original):
    b=p.read_bytes()
    # Take only the registry entry. Old reimport receipts can coexist in editor data.
    match=re.search(rb'AssetImportData\x00.{4}\[\s*\{\s*"RelativeFilename"\s*:\s*"([^"]+)"[^\x00]{0,130}?"FileMD5"\s*:\s*"([0-9a-fA-F]{32})"',b,re.S)
    require(match,p)
    h=hashlib.md5(original.read_bytes()).hexdigest()
    require(h==match[2].decode().lower(),(p,h))
    return dict(path=p.relative_to(root).as_posix(),packageSHA256=sha(p),source=match[1].decode('utf8'),md5=h)
def run(tag,stage,batch):
    work,generated,spec,index=produce(tag,stage,batch)
    inputs={};tools={p.relative_to(root).as_posix():sha(p)for p in (here/'produce.py',Path(__file__).resolve(),index)}
    for section in ('authors','compare','entry','art'):
        for rec in spec[section]:
            p=checked(rec)
            inputs[p.resolve().as_posix()]=rec['sha256']
    def pin(p):
        h=sha(p)
        inputs[p.resolve().as_posix()]=h
        return h
    fbx=compare(work,spec)
    art={}
    ui=content/'ColdSteelData'
    recipes=read(ui/'smelting-recipes.json')['recipes']
    items=read(ui/'items.json')
    def deliver():
        output=work.parent/'maps'
        output.mkdir()
        for src in spec['art']:
            p=checked(src)
            dest=output/p.name
            shutil.copyfile(p,dest)
            require(sha(dest)==src['sha256'],p)
            if p.name.startswith('T_MagicCrystal'):
                game=content/'Items/Smelting/Ore'/p.name
            elif p.name=='sulfurmine_metals.png':
                game=content/'ColdSteelUI/OutpostUpgrades'/p.name
                require(pin(game)==sha(dest),game)
            else:
                game=ui/items[p.stem]['ue_icon']
                require(pin(game)==sha(dest),game)
            art[p.name]=ue_record(game.with_suffix('.uasset'),dest)
            pin(game.with_suffix('.uasset'))
    deliver()
    if tag=='CRYSTAL':
        require(generated['lodTriangles']==[3240,1554,712] and len(fbx)==3 and len(art)==6,generated)
        base=checked(spec['compare'][0])
        origin=ue_record(content/'Items/Smelting/Ore/SM_MagicCrystalOre.uasset',base)
    elif tag=='SULFUR':
        require(len(fbx)==2 and len(art)==2,tag)
        origin=ue_record(content/'Items/Smelting/Ingot/SM_SulfurCake.uasset',checked(spec['compare'][0]))
    else:
        require(generated['equal'] and len(generated['produced'])==3 and len(art)==5,tag)
        origin=dict(previewGeometry=sha(work/'RefiningGeometry.blend'),gameMesh='SM_Ingot')
    routes={}
    production=(root/'Source/FPSGAME/Production/ProductionHarvestAssets.cpp').read_text(encoding='utf-8-sig')
    def route(item,ore):
        require('TEXT("'+item+'")' in production,item)
        if item in ['steelIngot','platinumIngot']:
            prefix='Items/CraftingMaterialTiers20261026/'
            suffix='_Ingot_'+item.split('Ingot')[0].title()
            mesh=prefix+'SM'+suffix
            material=prefix+'MI'+suffix
        else:
            prefix='Items/Smelting/'+('Ore/'if ore else 'Ingot/')
            mesh=prefix+('SM_MagicCrystalOre'if ore else 'SM_SulfurCake'if item=='sulfurCake'else 'SM_Ingot')
            if ore and item!='magic_crystal_ore':mesh='Items/EnhancementMaterials/enhancement_stone/SM_enhancement_stone'
            material=prefix+'MI_'+item
        require('/Game/'+mesh in production,mesh)
        require('/Game/'+material in production or '/Game/'+prefix+'MI_%s.MI_%s' in production,material)
        ma=content/(material+'.uasset')
        if item in ('leadIngot','tungstenIngot'):
            require(b'/Game/Items/Smelting/Ingot/M_CastRefineryMetal' in ma.read_bytes(),ma)
        if items[item].get('world_mesh'):require(items[item]['world_mesh'].split('.')[0]=='/Game/'+mesh,item)
        return dict(mesh=mesh,material=material,meshSHA256=pin(content/(mesh+'.uasset')),materialSHA256=pin(ma),icon=items[item]['ue_icon'])
    for recipe in spec['recipes']:
        require(recipe in recipes,recipe)
        for k in ('input','output'):
            item=recipe[k]['item']
            routes[item]=route(item,k=='input')
    pre={}
    if tag=='METALS':
        g=root/'Source/FPSGAME'
        code=(g/'WorldGeneration/FluidPresentationSubsystem.cpp').read_text(encoding='utf-8-sig')
        scoped=code[code.index('void UFluidPresentationSubsystem::OnWorldBeginPlay'):code.index('TapMeshLoad=')]
        for needle in ['NM_DedicatedServer)return','Smelting->Catalog()','!Recipe.bCampfire','AddProduct(Recipe.Output)','AddProduct(TEXT("steelIngot"))','PickupMesh(Def,0)','PickupMaterial(Def)']:
            require(needle in scoped,needle)
        require('TapMeshLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Wants,' in code and 'TapMeshLoad->CancelHandle()' in code,tag)
        require('R.bCampfire=true' in (g/'Building/CampfireCooking.cpp').read_text(encoding='utf-8-sig'),tag)
        for path in ('FurnaceCasting.cpp','CastingRack.cpp'):
            require('ProductionHarvestAssets::PickupMaterial' in (g/'WorldGeneration'/path).read_text(encoding='utf-8-sig'),path)
        pre={k:route(k,False)for k in [v['output']['item']for v in recipes]+['steelIngot']}
        require(len(pre)==10 and {'leadIngot','tungstenIngot'}<=pre.keys(),pre.keys())
        pin(content/'Items/Smelting/Ingot/M_CastRefineryMetal.uasset')
    record=dict(id=spec['id'],stage=stage,passed=True,time=datetime.datetime.now().astimezone().isoformat(),
        inputs=dict(files=inputs),tools=tools,production=generated,importData=origin,fbx=fbx,images=art,products=routes,
        asyncPreload=pre,scope='离线重建和取用比对。使用正式原图，不渲染替代图片。未执行引擎、运行时和联网测试。')
    save(work.parent/'evidence.json',record)
    print('PASS',tag,stage,'fbx',len(fbx),'arrays',sum(x['arrays']for x in fbx.values()),'art',len(art),'preload',len(pre))
if __name__=='__main__':run(*sys.argv[1:])
