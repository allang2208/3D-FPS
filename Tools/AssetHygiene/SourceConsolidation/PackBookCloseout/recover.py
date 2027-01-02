"""Recover approved EM / AN branches into a new workspace only. No UE or catalog publication."""
from pathlib import Path
from datetime import datetime
import hashlib, json, os, sys, subprocess, types, array, re, struct, shutil
from collections import Counter
import numpy as np
from PIL import Image, ImageChops, ImageStat

BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def read(p):
    return json.loads(p.read_bytes())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):
    with p.open('x',encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
def need(v,detail):
    if not v:raise ValueError(detail)
def generate(work,kind,blender=BLENDER):
    out = work.resolve()
    project = out/'Project'
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','BLENDER','FPS_','ENGINEERING_'))}
    (out/'Temp').mkdir(exist_ok=True)
    env.update(BLENDER_USER_RESOURCES=str(out/'User'),TEMP=str(out/'Temp'),TMP=str(out/'Temp'),PYTHONDONTWRITEBYTECODE='1')
    calls=[]
    def run(*argv):
        cmd=list(map(str,argv))
        n=len(calls)+1
        log=out/f'{kind}-{n}.log'
        started=datetime.now().isoformat()
        with log.open('xb') as f:
            subprocess.run(cmd,env=env,cwd=project,stdout=f,stderr=subprocess.STDOUT,check=True)
        calls.append(dict(started=started,end=datetime.now().isoformat(),command=cmd,log=sha(log)))
    def blender_run(p,*args):
        run(blender,'-b','--factory-startup','--disable-autoexec','-t','8','--python-exit-code','1','-P',p,'--',*args)
    kit=project/'Tools/Items'
    if kind=='pack':
        d=out/'Pack'
        need(not d.exists(),d)
        x=kit/'EngineeringMaterials'
        run(sys.executable,'-B','-I',x/'surfaces.py',d)
        blender_run(x/'model.py',d)
        blender_run(x/'review.py',d,d/'Icons','icon')
    elif kind=='book':
        d=out/'Notebook'
        need(not d.exists(),d)
        run('powershell.exe','-NoProfile','-NonInteractive','-File',kit/'AfternoonNotebook/make.ps1','-OutputRoot',d,'-Python',sys.executable,'-Blender',blender)
    else:raise ValueError(kind)
    save(out/(kind+'.json'),calls)

def fbx(path):
    # Use Blender's binary reader. Do not resolve image paths or load embedded scripts.
    if 'io_scene_fbx' not in sys.modules:
        addon = types.ModuleType('io_scene_fbx')
        addon.__path__ = [str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx'] = addon
    from io_scene_fbx.parse_fbx import parse
    doc,version=parse(str(path))
    nodes={n.id:n for n in doc.elems}
    names={0:'Root'}
    arrays,attributes={},[]
    def walk(node,key):
        for j,value in enumerate(node.props):
            if isinstance(value,array.array):
                arrays[f'{key}:{j}']=np.asarray(value)
            else:
                attributes.append((key,j,node.props_type[j],value))
        for n,child in enumerate(node.elems):
            walk(child,key+'/'+child.id.decode()+'@'+str(n))
    walk(nodes[b'GlobalSettings'],'global')
    for j,ob in enumerate(nodes[b'Objects'].elems):
        names[ob.props[0]]=(ob.id,*ob.props[1:])
        if ob.id in (b'Model',b'Geometry',b'Material',b'NodeAttribute'):
            for n,child in enumerate(ob.elems):
                walk(child,str(j)+'/'+child.id.decode()+'@'+str(n))
    links=[(x.props[0],names[x.props[1]],names[x.props[2]],*x.props[3:]) for x in nodes[b'Connections'].elems]
    return (version,list(names.values()),links,attributes),arrays

def compare_model(source, rebuilt, meta):
    approved = read(source/meta)
    need(approved==read(rebuilt/meta),meta)
    result=[]
    for lod in approved['lods']:
        name = lod.get('fbx') or lod['file']
        p,q=source/name,rebuilt/name
        fixed,a=fbx(p)
        new,b=fbx(q)
        need(fixed==new and a.keys()==b.keys() and len(a)>0, name+' FBX layout')
        diffs={}
        counts={}
        for key,x in a.items():
            y=b[key]
            field=key.split('/')[-1].split('@')[0]
            need(x.dtype==y.dtype and x.shape==y.shape, key)
            if not np.array_equal(x,y):
                error=float(np.max(np.abs(x.astype('f8')-y)))
                need(error<={'Normals':2e-6,'Tangents':1e-5,'Binormals':1e-5}.get(field,0),(q,key,error))
                diffs[key]=error
            counts[key]={'count':int(x.size),'reference':hashlib.sha256(x.tobytes()).hexdigest(),
                         'produced':hashlib.sha256(y.tobytes()).hexdigest()}
        result.append(dict(file=name,triangles=lod['triangles'],reference=sha(p),generated=sha(q),
                           layout=True,arrays=counts,maxComponentDifferences=diffs))
    need(len(result)==3,meta)
    maps={p.name:sha(p) for p in (source/'Textures').glob('*.png')}
    need(len(maps)==3 and maps=={p.name:sha(p) for p in (rebuilt/'Textures').glob('*.png')},'PBR mismatch')
    icon,=list((source/'Icons').glob('*.png'))
    icon2=rebuilt/'Icons'/icon.name
    with Image.open(icon) as a,Image.open(icon2) as b:
        need(a.size==b.size==(512,512) and a.mode==b.mode=='RGBA','icon dimensions')
        diff=ImageChops.difference(a,b)
        delta=[high for low,high in diff.getextrema()]
        sums=ImageStat.Stat(diff).sum
        need(delta[3]==0 and max(delta)<=1 and sum(sums)<=500,('icon mismatch',delta,sums))
    return dict(geometry=approved,fbx=result,maps=maps,icon=dict(maxError=delta,totalError=sums,
                 approved=sha(icon),generated=sha(icon2)))

def usage(out, project, modes):
    """Derive the current item relationships from explicit catalog entries and C++ consumers."""
    data=project/'Content/ColdSteelData'
    catalog=read(data/'items.json')
    scope=out/'Usage'
    scope.mkdir()
    result={}
    for kind in modes:
        pack=kind=='pack'
        item='engineering_materials' if pack else 'afternoon_notebook'
        pins={'UI/ColdSteelPickupConsumable.cpp':['engineering_materials' if pack else 'IsAfternoonNotebook']}
        if pack:
            pins.update({'Items/EngineeringMaterials.h':['engineering_materials'],
                'UI/ColdSteelWarehouseRules.h':['EngineeringMaterials::Id','return Item.StackMax'],
                'UI/ColdSteelProfileLoading.cpp':['EngineeringMaterials::Id','I.StackMax = TargetStack'],
                'WorldGeneration/VillageWorkshopPayment.cpp':['EngineeringMaterials::Id','Quote.Packs','Item.bIncineratorAmmo','ColdSteelWarehouse::Place','ColdSteelCompartment::Place'],
                'UI/SSiegeWorkshopMarket.cpp':['engineering_materials.png','MissingPacks']})
        else:
            pins.update({'Items/PortableJournal.h':['afternoon_notebook'],
                'UI/AfternoonNotebookReader.cpp':['SM_EquipmentDraft_Open','CookingManualArtwork::Paper','IsLocalController','ColdSteelData/AfternoonNotebook'],
                'UI/ColdSteelProfileItems.cpp':['UAfternoonNotebookReader::Open'],
                'UI/ColdSteelInventoryPopup.cpp':['IsAfternoonNotebook'],
                'UI/ColdSteelShopModel.cpp':['afternoon_notebook','IsAfternoonNotebook'],
                'Building/CookingManualArtwork.h':['T_CookingManual_Paper']})
        reg={'item':catalog[item],'sources':{}}
        if pack:reg['pickupBounds']=read(data/'folio-pickup-bounds.json')[item]
        for file,tags in pins.items():
            raw=(project/'Source/FPSGAME'/file).read_bytes()
            lines=raw.decode('utf-8-sig').splitlines()
            reg['sources'][file]={'sha256':hashlib.sha256(raw).hexdigest(),
                'lines':{key:[{'line':i,'source':line.strip()} for i,line in enumerate(lines,1)
                              if key in line] for key in tags}}
        save(scope/(kind+'.json'),reg)
    for f in sorted(scope.glob('*.json')):
        raw=read(f)
        data=raw['item']
        pack=f.stem=='pack'
        need([data['grid_w'],data['grid_h']]==[2,2],data['id'])
        need(data['maxStack']==data['stack_max']==(5 if pack else 1),data['id'])
        need(data['icon']=='Icons/'+data['id']+'.png',data['id'])
        need(all(matches for v in raw['sources'].values() for matches in v['lines'].values()),f)
        result[data['id']]={'grid':[data['grid_w'],data['grid_h']],'limit':data['maxStack'],
            'startingCount':data['stack'],'worldMesh':data['world_mesh'],'icon':data['icon'],
            'bindings':{k:{n:[x['line'] for x in v]for n,v in link['lines'].items()}
                        for k,link in raw['sources'].items()},'evidence':sha(f)}
    save(out/'usage.json',result)
    return result

TASKS = ('EM-PACK-R01','EM-IMPORT-R01','EM-USE-R01','AN-BIND-R01','AN-PAGES-R01','AN-PUBLISH-R01')
def pages(root):
    # Independent catalog with one insertion anchor. No read of a real user profile.
    project=root/'Project'
    data=project/'Content/ColdSteelData'
    data.mkdir(parents=True,exist_ok=True)
    catalog=data/'items.json'
    seed={"cooking_manual":{"id":"cooking_manual"}}
    save(catalog,seed)
    tool=project/'Tools/Items/AfternoonNotebook/publish.py'
    source=project/'SourceAssets/AfternoonNotebook'
    r1=source/'20261226-R1'
    out=data/'AfternoonNotebook'
    def run(*args):
        proc=subprocess.run([sys.executable,'-B','-I',str(tool),*map(str,args)],cwd=project,
                            check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        return proc.stdout.decode('utf8','replace').strip()
    first=run('--first-edition','--restore-icon')
    entries=sorted((source/'Entries').glob('*.json'))
    results={p.stem:run('--page',p) for p in entries}
    expected={f.name:sha(f) for f in list((r1/'Pages').glob('*.json'))+entries}
    need(len(expected)==12, 'Incorrect R1 text edition')
    for base,plate in (('front','Cover'),('20261226-01-choice','Coffee'),('20261226-02-blue','Afternoon'),('20261226-03-dragon','WhiteDragon')):
        expected[base+'.png']=sha(r1/'Artwork'/(plate+'.png'))
    need({p.name:sha(p) for p in out.iterdir()}==expected,'Page or art drift')
    need(read(catalog)=={**seed,'afternoon_notebook':read(r1/'item.json')},'Notebook registration')
    icon=data/'Icons/afternoon_notebook.png'
    need(sha(icon)==sha(r1/'Icons'/icon.name),'Notebook icon')
    return dict(first=first,added=results,files=expected,catalog=read(catalog),icon=sha(icon))

def references(root, mode):
    base=root/'Project'
    if mode=='pack':
        icon='engineering_materials.png'
        script=base/'Tools/Items/EngineeringMaterials/recover_icon.py'
        source=root/'Icon'/icon
        dest=base/'Content/ColdSteelData/Icons'/icon
        subprocess.run([sys.executable,'-B','-I',str(script),'--source',str(source),'--destination',
                        str(dest),'--restore-missing'],cwd=base,check=True)
        need(sha(dest)==sha(source),'V2 icon recovery')
        return {'icon':sha(dest)}
    return pages(root)

def checkout(destination, editions, project, production, branch):
    root=destination.resolve()
    need(not os.path.lexists(destination) and destination.absolute()==root,'Choose a new path without redirects')
    for p in [project/'Content',project/'Tools',project/'SourceAssets',production]:
        need(not root.is_relative_to(p.resolve()),'Do not publish to production')
    root.mkdir(parents=True)
    loaded={}
    for task in TASKS:
        if task.startswith('EM') and branch=='book' or task.startswith('AN') and branch=='pack':
            continue
        spec=read(editions/(task+'.json'))
        need(spec['id']==task,task)
        for row in spec['inputs']:
            logical=Path(row['path'])
            relative=Path(row['output'])
            need(not any(q.is_absolute() or '..' in q.parts for q in (logical,relative)),row)
            src=(production if row['root']=='items' else project)/logical
            need(row['root'] in ('items','project') and not (root/relative).exists(),row)
            raw=src.read_bytes()
            need(hashlib.sha256(raw).hexdigest()==row['sha256'],src)
            q=root/relative
            q.parent.mkdir(exist_ok=True,parents=True)
            with q.open('xb')as f:f.write(raw)
            need(sha(q)==row['sha256'],q)
            loaded[relative.as_posix()]=row['sha256']
    save(root/'inputs.json',loaded)
    return root

def check(work,project,production,branches):
    result={'inputs':read(work/'inputs.json'),'source':str(work),'branches':{}}
    for kind in branches:
        pack=kind=='pack'
        source=production/'EngineeringMaterials/20261212-V2' if pack else project/'SourceAssets/AfternoonNotebook/20261226-R1'
        rebuilt=work/('Pack' if pack else 'Notebook')
        item=compare_model(source,rebuilt,'authoring.json' if pack else 'geometry.json')
        if pack:
            glb='SM_EngineeringMaterials.glb'
            need(sha(source/glb)==sha(rebuilt/glb),'Exchange GLB')
            item['glb']=sha(rebuilt/glb)
        item['authoring']=read(work/(kind+'.json'))
        item['publication']=references(work,kind)
        result['branches'][kind]=item
    save(work/'result.json',result)
    return result

def run():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--only',choices=('pack','book','both'),default='both')
    parser.add_argument('--items',type=Path,default=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items'))
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[4]
    editions=project/'SourceAssets/ProductionMasters_20261228/PackBookEditions'
    out=checkout(args.output,editions,project,args.items,args.only)
    branches=['pack','book'] if args.only=='both' else [args.only]
    for mode in branches:
        generate(out,mode)
    usage(out,project,branches)
    check(out,project,args.items,branches)
    print('Independent rebuild:',out/'result.json')

if __name__=='__main__':
    run()
