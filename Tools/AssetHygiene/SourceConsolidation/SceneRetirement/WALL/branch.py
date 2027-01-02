"""Rebuild the offline wall-binding recipe and the scan fields used by the geometry writer.
No engine process, editor cache, previous working tree or backup is used as input.

From FPSGAME: python -B -X utf8 <this file> WALL|HEIGHT <new absolute subdirectory of Work>.
The result is a recipe, not an Unreal package. All authoring happens in an isolated child.
"""
from pathlib import Path
import ast, hashlib, json, os, shutil, subprocess, sys

WALL = Path('F:/FPSGAMEData/ArtProduction/HillsVillageRecovery/VillageFrameCost/WallMaterials-20261122030409')
HEIGHT = Path('F:/FPSGAMEData/ArtProduction/VillageStoneRelief/Geometry/20261120-210856-140')
IMAGES = ('T_LC_BasaltCliff_00A_Height', 'T_StoneSurface_02A_Height')
PRIVATE = Path('Input')
OUT = Path('Generated')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(p, value):
    with p.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def read(p):
    return json.loads(p.read_bytes())


def compile_constants(p, allowed, seed=None):
    """Read only local constants, name references and tuple/string concatenation."""
    values = dict(seed or {})
    def value(node):
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return value(node.left) + value(node.right)
        return ast.literal_eval(node)
    tree = ast.parse(p.read_text(encoding='utf-8-sig'))
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0], ast.Name):
            name = n.targets[0].id
            if name in allowed:
                values[name] = value(n.value)
    need(set(allowed) <= values.keys(), p.name)
    return tree, values


def wall():
    def info(n):
        return read(PRIVATE / (n + '.json'))
    _, mat = compile_constants(PRIVATE/'wall_material_sampling.py', ('FLAT', 'OFFSET', 'RESULT', 'FLAT_RELIEF'))
    tree, routing = compile_constants(PRIVATE/'apply_wall_material_sampling.py', ('ROOT','RELIEF','VARIANTS','LEVEL','FUNCTION','SHOPS','WALL_MESH'))
    asset, model = compile_constants(PRIVATE/'stone_relief_materials.py', ('SRC','DEST','ROLES'))
    need(model['DEST']==routing['RELIEF'], 'unexpected wall asset root')

    # Resolve the whitelist declared by the original writer without executing Unreal Python.
    declaration, = [n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '')=='FLAT_SOURCES']
    need(isinstance(declaration, ast.SetComp) and len(declaration.generators)==1 and isinstance(declaration.elt, ast.BinOp)
         and isinstance(declaration.elt.op, ast.Add) and declaration.elt.right.id==declaration.generators[0].target.id, 'wall whitelist layout')
    group = declaration.generators[0].iter.elts
    need(isinstance(group[0], ast.Starred) and group[0].value.id=='FLAT_RELIEF', 'flat grouping')
    parents = {ast.literal_eval(declaration.elt.left)+name for name in [*mat['FLAT_RELIEF'],*[ast.literal_eval(v)for v in group[1:]]]}
    extra, = [n.value.args[0] for n in tree.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
              and isinstance(n.value.func, ast.Attribute) and getattr(n.value.func.value,'id','')=='FLAT_SOURCES' and n.value.func.attr=='add']
    need(extra.left.id=='ROOT' and isinstance(extra.op, ast.Add), 'extra wall receiver')
    parents.add(routing['ROOT']+ast.literal_eval(extra.right))
    slots = info('bindings')
    instances = info('instances')
    bindings, variants, by_component, yards = [], {}, {}, []
    for component in slots:
        label = component['actor']
        mesh = component['mesh']
        key = (label, component['component'])
        yard = 'VillageYard.HouseMasonry' in component['tags']
        shop = label.startswith(routing['SHOPS']) and any(t in mesh.rsplit('/',1)[-1].lower() for t in routing['WALL_MESH'])
        if yard:
            yards.append(component)
        if not (shop or yard):
            continue
        for slot, source in enumerate(component['slots']):
            if source not in parents or instances[source]['scalar'].get('NormalGlobal_Intensity') != 0.0:
                continue
            variant = routing['VARIANTS'] + source.rsplit('/',1)[-1] + '_VillageWall'
            variants[source] = variant
            change = dict(actor=label, mesh=mesh, component=component['component'], slot=slot, source=source, variant=variant)
            bindings.append(change)
            item = by_component.setdefault(key, dict(actor=label, component=component['component'], mesh=mesh,
                                          count=component['count'], slots=list(component['slots'])))
            need(item['slots'][slot]==source,key)
            item['slots'][slot] = variant
    generated = dict(bindings=bindings, variants=variants)
    expected = info('authored')
    def sorted_rows(rows):
        return sorted(rows, key=lambda d:(d['actor'],d['component'],d['mesh'],d['slot']))
    need(sorted_rows(bindings)==sorted_rows(expected['bindings']) and variants==expected['variants'], 'slot or source mismatch')
    release = info('result')
    need(release['village_level']==routing['LEVEL'] and release['shop_variants']==variants and
         release['shop_slots_rebound']==len(bindings)==114 and release['shop_components_rebound']==len(by_component)==99, 'published slots')
    need(len(yards)==release['yard_tagged_components'] and sum(c['count'] for c in yards)==release['yard_tagged_instances'], 'yard consumers')
    save(OUT/'wall-overrides.json', dict(**generated, components=[by_component[k] for k in sorted(by_component)], yard=yards,level=routing['LEVEL']))

    # Reconstitute the two shared-projection recipes from the surveyed graph and the live authoring code.
    graphs = info('graphs')
    projections = {}
    rel = routing['RELIEF']
    required = {routing['FUNCTION'],routing['LEVEL'],*variants.values(),*(rel+v for v in mat['FLAT_RELIEF'])}
    for number in ('00','01'):
        texture = rel+'MF_VillageTextureSet'+number
        function = rel+'MF_ReliefProjection'+number
        required.update([texture,function])
        graph = graphs[texture]
        nodes = {k:r['ins'] for k,r in graph.items() if r['c']=='MaterialFunctionCall' and r['p'].get('material_function')==function}
        sizes = {v['Tile Size (cm)'][0]for v in nodes.values()}
        need(len(sizes)==1 and len(nodes)==3, texture)
        tex_nodes = {graph[v['Texture'][0]]['p']['parameter_name']:k for k,v in nodes.items()}
        prefix = 'TS'+number+'_'
        need(set(tex_nodes)=={prefix+r for r in ('RGB','Normal','BaseColor')},texture)
        layer = dict(projector=function, texture_set=texture, scalar=graph[next(iter(sizes))]['p']['parameter_name'], nodes=tex_nodes,
                     output=mat['RESULT'],input=mat['OFFSET'], producer=tex_nodes[prefix+'BaseColor'],
                     subscribers=[tex_nodes[prefix+r] for r in ('Normal','RGB')])
        projections[number] = layer
    fn, = [n for n in asset.body if isinstance(n,ast.FunctionDef) and n.name=='relief_mapping']
    code, = [ast.literal_eval(n.value)for n in fn.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='code']
    need('DistanceCm>=1150.0' in code and 'Texture2DSampleGrad' in code, 'current 1150 cm branch')
    with (OUT/'near-field-offset.hlsl').open('x', encoding='utf8', newline='\n') as f:
        f.write(code)
    # Retain authored depth, detail, scale and strength by instance, including the mortar exclusion.
    parameters = {}
    for role in model['ROLES']:
        instance = instances[rel+role]
        params = dict(parent=instance['parent'], flat=role in mat['FLAT_RELIEF'], layers=[])
        for number, projection in projections.items():
            prefix = 'TS'+number+'_'
            name = instance['textures'][prefix+'RGB'].rsplit('/',1)[-1]
            need(name.endswith('_RHAOM'),name)
            height = rel+name.removesuffix('_RHAOM')+'_Height_Relief'
            need(height==instance['textures']['VillageHeight'+number],name)
            params['layers'].append(dict(layer=number, height=height,depth_cm=instance['scalar']['VillageReliefCm'+number],
                                         tile_cm=instance['scalar'][projection['scalar']],strength=instance['scalar'][prefix+'NormalIntensity']))
        parameters[role] = params
    need(not parameters['MI_Main_Mortar_00A']['flat'],'mortar exclusion')
    need(set(expected['saved'])==required,'published package list')
    published = info('published')
    published_assets = {'/Game/'+k.rsplit('.',1)[0] for k in published}
    need(published_assets<=required and set(variants.values())<=published_assets and routing['LEVEL']in published_assets, 'release file set')
    need(all(info('sm6')[var]['source']==src for src,var in variants.items()),'compiled branch mapping')
    save(OUT/'wall-materials.json',dict(projections=projections,relief=parameters,switch=mat['FLAT'],shader='near-field-offset.hlsl',
       instances={variant:dict(parent=src,switch=True)for src,variant in variants.items()}, package_scope=sorted(required)))
    return dict(source_components=len(slots),rebound=len(bindings),consumers=len(by_component),variants=len(variants),
       yard_components=len(yards),yard_instances=sum(c['count']for c in yards),projections=len(projections),roles=len(parameters),
       writer_saved=len(required),published_packages=len(published),branch='Offline bindings from the saved village batch and current wall writer, no package republish.')


def height():
    import numpy as np
    from PIL import Image
    _, cfg = compile_constants(PRIVATE/'stone_relief_geometry.py',('HILLS','MASONRY','BAKERY','DEST','MATERIALS'))
    source = (PRIVATE/'stone_relief_geometry_bake.py').read_text(encoding='utf-8-sig')
    fn, = [node for node in ast.parse(source).body if isinstance(node,ast.FunctionDef) and node.name=='height_field']
    # Export to PNG was completed by the approved authoring batch. Use the actual numerical part of that
    # writer from the first image read through normalization, without importing Unreal or running its entry.
    index = next(i for i,x in enumerate(fn.body) if isinstance(x,ast.With))
    fn.body = fn.body[index:]
    fn.args.args.append(ast.arg(arg='out'))
    need(all(not isinstance(node,(ast.Import,ast.ImportFrom)) for node in ast.walk(fn)), 'unexpected import')
    env = dict(np=np, Image=Image, __builtins__=dict(float=float,RuntimeError=RuntimeError))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),'height_field','exec'),env)
    scans = read(PRIVATE/'parameters.json')
    need(tuple(scans)==cfg['MATERIALS'],'material roles')
    scales, maps, cache, files = {}, {}, {}, {}
    for material, item in scans.items():
        pair, tiling = [], []
        for layer in ('TS00','TS01'):
            label=item['textures'][layer+'_BaseColor'].rsplit('_',1)[0]+'_Height'
            need(label in IMAGES,label)
            pair.append(label)
            tiling.append(item['scales'][layer+'_Triplanar_TileSize'])
            if label in cache:
                continue
            name = label+'.png'
            with Image.open(PRIVATE/name,formats=['PNG'])as im:
                need(im.size==(4096,4096) and im.mode in ('I;16','I'),name)
                samples = np.asarray(im,dtype='<u2').copy()
            target = OUT/name
            with target.open('xb')as f:
                Image.fromarray(samples).save(f,format='PNG',compress_level=1)
            with Image.open(target,formats=['PNG'])as im:
                need(np.array_equal(np.asarray(im),samples),name)
            field = env['height_field'](label,target)
            need(field.shape==(64,64)and np.isfinite(field).all()and field.min()>=-1 and field.max()<=1, label)
            cache[label]=field
            with (OUT/(label+'.npy')).open('xb')as f:np.save(f,field,allow_pickle=False)
            need(np.array_equal(np.load(OUT/(label+'.npy'),allow_pickle=False),field),label)
            files[label]=dict(png=name,field=label+'.npy',size=[4096,4096],bits=16,
                pixels_le=hashlib.sha256(samples.tobytes()).hexdigest(),field64=hashlib.sha256(field.tobytes()).hexdigest())
        maps[material]=pair;scales[material]=tiling
    published=read(PRIVATE/'published.json')
    need(scales==published['scales'] and list(cache)==published['scans'],'original source names or scales changed')
    jobs=[]
    for rec in published['meshes']:
        src=rec['source'];name=src.rsplit('/',1)[-1]
        need(src==cfg['MASONRY']+name or src==cfg['BAKERY'],src)
        target=cfg['DEST']+name
        need(target==rec['destination'] and rec['moved_positions']>0,src)
        jobs.append(dict(source=src,output=target,complex_collision=rec['complex_collision'],simple_collision=rec['simple_collision'],
                         port_avoidance='HighPortal' in name,stone_chunk='StoneChunk' in name))
    need(len(set(x['source']for x in jobs))==len(jobs)==28,'geometry-scope')
    save(OUT/'stone-displacement.json',dict(scans=files,source_materials=maps,tile_cm=scales,mesh_targets=jobs))
    return dict(scans=files,roles=len(scales),mesh_targets=len(jobs),branch='16-bit scan recovery and production displacement fields. No UE tessellation or mesh rebake.')


def child(which):
    import numpy as np
    from PIL import Image, PngImagePlugin
    root=Path.cwd().resolve()
    paths=set()
    def audit(name,args):
        if name in ('subprocess.Popen','os.system','socket.connect'):
            raise RuntimeError(name)
        if name!='open' or not isinstance(args[0],(str,bytes)):
            return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):
            paths.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix).resolve()):
            raise PermissionError(p)
    sys.addaudithook(audit)
    OUT.mkdir()
    result=wall() if which=='WALL'else height()
    result.update(id=which, outputs={p.name:sha(p)for p in sorted(OUT.iterdir())}, gameplay=False)
    save(Path('result.json'),result)
    save(Path('reads.json'),sorted(paths))


def branch(which,out):
    root=Path(__file__).resolve().parents[5]
    need((root/'FPSGAME.uproject').is_file(),root)
    need(out.is_absolute()and out.resolve()==out and out.is_relative_to(root/'Work')and not out.exists(),out)
    tools=root/'Tools/WorldGeneration/VillageMasonry'
    if which=='WALL':
        inputs=[WALL/(x+'.json') for x in ['bindings','instances','graphs','authored','result','published','sm6']]
        inputs.extend(tools/x for x in ['wall_material_sampling.py','apply_wall_material_sampling.py','stone_relief_materials.py'])
    else:
        inputs=[HEIGHT/(x+'.png')for x in IMAGES]+[HEIGHT/'parameters.json',HEIGHT/'published.json']
        inputs.extend(tools/x for x in ['stone_relief_geometry_bake.py','stone_relief_geometry.py'])
    target=out/PRIVATE
    target.mkdir(parents=True)
    pins={}
    for p in inputs:
        need(p.is_file() and p.resolve()==p and not p.stat().st_file_attributes&1024,p)
        dest=target/p.name
        need(not dest.exists(),dest)
        pins[p.as_posix()]=sha(p)
        with p.open('rb')as a,dest.open('xb')as b:shutil.copyfileobj(a,b)
        need(sha(dest)==pins[p.as_posix()],dest)
    save(out/'inputs.json',pins)
    script=Path(__file__).resolve()
    with script.open('rb')as a,(out/'branch.py').open('xb')as b:shutil.copyfileobj(a,b)
    with (out/'production.log').open('xb')as f:
        q=subprocess.run([sys.executable,'-I','-B','-X','utf8','branch.py','_isolated',which],cwd=out,
                         env=dict(os.environ,TEMP=str(out),TMP=str(out),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),
                         stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    need(not q.returncode, (out/'production.log').read_text(encoding='utf8',errors='replace')[-680:])
    need({(PRIVATE/p.name).as_posix()for p in inputs}<=set(read(out/'reads.json')),'unread inputs')
    need(all(sha(p)==pins[p.as_posix()]==sha(target/p.name)for p in inputs),'input revision')
    print(which, len(pins), sha(out/'result.json'))


if __name__=='__main__':
    if sys.argv[1]=='_isolated':
        need(sys.argv[2]in ('WALL','HEIGHT'),'mode')
        child(sys.argv[2])
    else:
        need(sys.argv[1]in ('WALL','HEIGHT'),'mode')
        branch(sys.argv[1],Path(sys.argv[2]))
