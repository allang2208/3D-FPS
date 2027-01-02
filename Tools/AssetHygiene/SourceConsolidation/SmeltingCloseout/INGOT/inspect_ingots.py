"""Read-only post-build comparison, run after Blender exits."""
from collections import Counter
from pathlib import Path
import hashlib,json,os,re,struct
import numpy as np
from compare import fbx, child, props, arr, expanded, source_payload, exact_reference
from rebuild import check, sha, load, CT, DATA, TIER, SMELT, ART, ROOT, STD, ALL

def corners(indices, triangles):
    """Prove each group of n-2 UE triangles covers one oriented FBX polygon.
    Adjacent concave platinum polygons sometimes have >=3 vertices in common.
    Test directed edge cancellation per polygon, never just set inclusion.
    """
    ends=np.flatnonzero(indices<0)+1
    starts=np.r_[0,ends[:-1]]
    flat=np.where(indices<0,~indices,indices)
    order=[]
    cursor=0
    for a,b in zip(starts,ends):
        row=flat[a:b].tolist()
        table={v:i+a for i,v in enumerate(row)}
        check(len(table)==len(row)>=3,'polygon vertices')
        edges=Counter()
        for tri in triangles[cursor:cursor+len(row)-2].tolist():
            local=[table[v] for v in tri]
            check(len(set(local))==3 and sum(p>q for p,q in zip(local,local[1:]+local[:1]))==1,local)
            order.extend(local)
            edges.update(zip(tri,tri[1:]+tri[:1]))
        reverse=Counter({(b,a):n for (a,b),n in edges.items()})
        check(edges-reverse==Counter(zip(row,row[1:]+row[:1])),('nonmatching boundary',cursor))
        check(max(edges.values())==1,'duplicate edge')
        cursor+=len(row)-2
    check(cursor==len(triangles) and len(order)==3*len(triangles),'unmatched triangles')
    return np.array(order),np.repeat(np.arange(len(ends)),ends-starts-2)

def inspect_mesh(f):
    name=f.stem
    common=name=='SM_Ingot'
    package=(SMELT/'Ingot' if common else TIER)/(name+'.uasset')
    obj,slots,settings=fbx(f)
    check(set(obj)=={name},name)
    geo,model=obj[name]
    tr=props(model)
    check(settings['UnitScaleFactor']==[100.] and settings['UpAxis']==[2] and settings['FrontAxis']==[1] and
          settings['FrontAxisSign']==[1] and settings['CoordAxisSign']==[-1],settings)
    check(np.allclose(tr.get('Lcl Translation',[0]*3),0) and np.allclose(tr.get('Lcl Scaling',[1]*3),1) and
          np.allclose(tr['Lcl Rotation'],[0,0,180],atol=1e-5,rtol=0),tr)
    ed,layout,bulk=source_payload(package)
    xyz=arr(geo,b'Vertices').reshape(-1,3)*[100,-100,100]
    check(xyz.shape==ed['Vertices__Position'].shape,'vertex count')
    pos=float(np.max(abs(xyz-ed['Vertices__Position'])))
    check(pos<=2e-6,pos)
    ix=arr(geo,b'PolygonVertexIndex')
    tri=ed['Triangles__VertexInstanceIndex']
    origin,face=corners(ix,ed['VertexInstances__VertexIndex'][tri])
    check(child(child(geo,b'LayerElementNormal'),b'MappingInformationType').props[0]==b'ByPolygonVertex',name)
    normals=expanded(geo,b'Normal')[origin]*[1,-1,1]
    ref=ed['VertexInstances__Normal'][tri.ravel()].astype('f8')
    cos=np.sum(normals*ref,axis=1)/np.linalg.norm(normals,axis=1)/np.linalg.norm(ref,axis=1)
    angle=float(np.degrees(np.arccos(np.clip(cos,-1,1))).max())
    normal=float(np.abs(normals-ref).max())
    check(angle<1e-4 and normal<1e-6,(angle,normal))
    ref_uv=ed['VertexInstances__TextureCoordinate'][tri.ravel()]
    if common:
        check(not any(n.id==b'LayerElementUV' for n in geo.elems) and not ref_uv.any(),'common UVs')
        uv=0.
    else:
        coords=expanded(geo,b'UV')[origin]
        coords[:,1]=1.-coords[:,1]
        uv=float(np.max(abs(coords-ref_uv)))
        check(uv<1e-6,uv)
    expected=layout['names']['PolygonGroups__ImportedMaterialSlotName']
    check(slots==expected and len(slots)==1,(slots,expected))
    ids=arr(child(geo,b'LayerElementMaterial'),b'Materials')
    check(np.array_equal(np.broadcast_to(ids,(int((ix<0).sum()),))[face],ed['Triangles__PolygonGroupIndex']),slots)
    refs=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',package.read_bytes()))
    (src,digest),=refs
    loc=Path(os.path.normpath(package.parent/src.decode()))
    out=dict(output=sha(f),name=name,package=package.relative_to(ROOT).as_posix(),packageSHA=sha(package),editorGeometry=bulk,
             positions=len(xyz),polygons=int((ix<0).sum()),faces=len(tri),corners=len(origin),windingExact=True,boundaryExact=True,
             materials=slots,materialByFaceExact=True,uvPresent=not common,sourceAtImport=src.decode(),importMD5=digest.decode(),
             maxError=dict(positionCm=pos,uv=uv,normalDegrees=angle,normalComponent=normal),
             outputMD5=hashlib.md5(f.read_bytes()).hexdigest())
    if common:
        check(loc==ROOT/'Saved/IngotPipeline/SM_Ingot.fbx',loc)
        out.update(restoredOriginalFBX=False,generatedBlend=sha(f.with_suffix('.blend')),
                   sourceStatus='Generated from the original procedural authoring script. No original FBX bytes used.')
    else:
        check(loc==ART/'Export'/f.name and hashlib.md5(loc.read_bytes()).hexdigest()==digest.decode(),loc)
        out.update(exact_reference(loc,obj,slots,settings))
    return out

def package_name(p):
    return '/Game/'+p.relative_to(CT).with_suffix('').as_posix()

def inspect(box,production):
    meshes={f.stem:inspect_mesh(f) for f in sorted((box/'Export').glob('*.fbx'))}
    check(set(meshes)=={'SM_Ingot','SM_Ingot_Platinum','SM_Ingot_Steel'},'models')
    names=load(DATA/'items.json')
    recipes=load(DATA/'smelting-recipes.json')['recipes']
    code=(ROOT/'Source/FPSGAME/Production/ProductionHarvestAssets.cpp').read_text(encoding='utf-8-sig')
    check('/Game/Items/Smelting/Ingot/MI_%s.MI_%s' in code and '/Game/Items/Smelting/Ore/MI_%s.MI_%s' in code,'pickup')
    ore_root=CT/'Items/EnhancementMaterials/enhancement_stone'
    stone=ore_root/'SM_enhancement_stone.uasset'
    check(package_name(stone) in code,'ore')
    dependencies={}
    def record(p):
        n=package_name(p)
        dependencies[n]=sha(p)
        return n
    def link(p,m):
        check(record(m).encode()+b'\0' in p.read_bytes(),(p,m))
        return record(p)
    for channel in ('Base_Color','Normal'):
        link(SMELT/'M_Ore_Tinted.uasset',ore_root/('T_enhancement_stone_0_'+channel+'.uasset'))
    record(stone)
    common=SMELT/'Ingot/SM_Ingot.uasset'
    link(common,SMELT/'Ingot/M_Ingot_Slot.uasset')
    routes={}
    for metal in ALL:
        item=metal+'Ingot'
        ore=metal+'_ore'
        icon=box/'Icons'/(item+'.png')
        current=DATA/names[item]['ue_icon']
        check(current==DATA/'Icons'/icon.name and icon.read_bytes()==current.read_bytes(),item)
        check(struct.unpack('>II',icon.read_bytes()[16:24])==(768,384),item)
        check(item in production['iconObjects'],item)
        package=current.with_suffix('.uasset')
        if package.is_file():
            check(hashlib.md5(icon.read_bytes()).hexdigest().encode() in package.read_bytes(),item)
            record(package)
        if metal in STD:
            key='SM_Ingot'
            mat=link(SMELT/'Ingot'/('MI_'+item+'.uasset'),SMELT/'M_Ingot.uasset')
        else:
            key='SM_Ingot_'+metal.title()
            package=TIER/(key+'.uasset')
            instance=TIER/('MI_Ingot_'+metal.title()+'.uasset')
            mat=link(instance,TIER/'M_MetalTier.uasset')
            link(package,instance)
            check(mat in code and names[item]['world_mesh'].split('.')[0]==package_name(package),item)
        mesh=record(CT/Path(meshes[key]['package']).relative_to('Content'))
        check(mesh in code and item in code,item)
        route=dict(mesh=mesh,material=mat,icon=names[item]['ue_icon'],iconSHA256=sha(icon))
        current_recipe=[r for r in recipes if r['output']['item']==item]
        if metal=='steel':
            check(not current_recipe,'recheck steel inclusion')
            route['usage']='legacy item, no furnace recipe'
        else:
            recipe,=current_recipe
            check(recipe['input']['item']==ore and ore in code,ore)
            ore_mat=link(SMELT/'Ore'/('MI_'+ore+'.uasset'),SMELT/'M_Ore_Tinted.uasset')
            route.update(recipe=recipe['id'],ore=ore,oreMesh=package_name(stone),oreMaterial=ore_mat,oreIcon=names[ore]['ue_icon'],
                         oreIconSHA256=sha(DATA/names[ore]['ue_icon']))
        routes[item]=route
    return dict(meshes=meshes,routes=routes,packages=dependencies,
                commonConsumers=[r['output']['item']for r in recipes if r['output']['item'] not in ('platinumIngot','sulfurCake')],
                catalogIcons='Six approved offline renders restored from the original PNGs. No rerender.')
