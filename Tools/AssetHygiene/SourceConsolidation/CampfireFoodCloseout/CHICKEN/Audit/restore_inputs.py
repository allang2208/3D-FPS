"""Inspect the saved UE 5.8 editor layers and recover the exact imported JPEG sources without a UE process."""
from pathlib import Path
import sys,hashlib,re,os,json
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
LIB=HERE.parents[2]/'WeaponCloseout'
sys.path.insert(0,str(LIB))
import blocks,mesh_layers
TAGS={'CHICKEN':'ChickenLeg20261014','RIBS':'LambRibs20261014','SAUSAGE':'Sausage20261014','LAMB':'LargeLamb20261014'}
def require(x,reason):
    if not x:raise ValueError(reason)
def digest(b):return hashlib.sha256(b).hexdigest()
def spec(b):
    entries=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([^"]+)"',b))
    path,signature=next(iter(entries))
    require(len(entries)==1,'Ambiguous import')
    return path.decode('utf8'),signature.decode().lower()
def extract(b):
    h,=blocks.blocks(b)
    return b''.join(blocks.decode(b,h))
def load(p):return json.loads(p.read_bytes())
def save(p,x):
    with p.open('x',encoding='utf-8')as f:json.dump(x,f,indent=2,ensure_ascii=False)
def run(tag,label):
    require(ROOT==Path.cwd() and tag in TAGS and re.fullmatch('[a-zA-Z0-9_-]{1,42}',label),'Run from FPSGAME')
    dest=ROOT/'Work/RoastAudit-01a2cd38'/(tag+'-'+label)
    require(not dest.exists()and dest.resolve()==dest,dest)
    dest.mkdir(parents=True)
    original=ROOT/'Content/Items/Consumables'/TAGS[tag]
    history=ROOT/'SourceAssets'/('RawChickenLeg20261014' if tag=='CHICKEN'else TAGS[tag])/'source-sha256.json'
    published=load(history)if history.is_file()else {}
    report={}
    layers=[]
    for stage in ('Raw','Roasted'):
        folder=original/stage
        mesh,=folder.glob('SM_*.uasset')
        mat,=folder.glob('M_*.uasset')
        data=mesh.read_bytes()
        source,expected=spec(data)
        old=Path(os.path.normpath(mesh.parent/source))
        known=old.exists()
        if known:
            require(hashlib.md5(old.read_bytes()).hexdigest()==expected,old)
        require(known==(tag=='CHICKEN'and stage=='Raw'),(stage,old))
        raw=extract(data)
        e,layout=mesh_layers.parse(raw)
        require(b''.join(mesh_layers.chunks(e))==raw,'Non-reversible editor chunk')
        layers.append(e)
        tri=e['Triangles__VertexInstanceIndex']
        ii=e['VertexInstances__VertexIndex'][tri]
        have=[e['Vertices__Position'],e['VertexInstances__Normal'],e['VertexInstances__TextureCoordinate']]
        require(all(np.isfinite(arr).all() for arr in have)and ii.min()>=0 and ii.max()<len(have[0]),mesh)
        tex={}
        for image in sorted(folder.glob('T_*.uasset')):
            source_bytes=image.read_bytes()
            path,importmd=spec(source_bytes)
            if stage=='Roasted':
                pixels=extract(source_bytes)
                require(pixels.startswith(b'\xff\xd8')and Path(path).suffix.lower()=='.jpg',path)
                target=dest/Path(path).name
                with target.open('xb') as output:output.write(pixels)
                require(target.read_bytes()==pixels,target)
                from PIL import Image
                with Image.open(target)as im:
                    width,height=im.size
                    im.verify()
                require(width==height==4096,(width,height))
            else:
                src=Path(os.path.normpath(image.parent/path))
                pixels=src.read_bytes()
            require(hashlib.md5(pixels).hexdigest()==importmd,path)
            if Path(path).name in published:
                require(published[Path(path).name].lower()==digest(pixels),path)
            tex[image.stem]=dict(path=path,recordedMD5=importmd,exact=True,sha256=digest(pixels),bytes=len(pixels),
                  packageHash=digest(source_bytes),input='editor JPEG' if stage=='Roasted'else 'retained PNG',
                  boundName=image.stem.encode() in mat.read_bytes())
        require(len(tex)==(5 if stage=='Roasted' else 3),tex)
        report[stage]=dict(package=mesh.relative_to(ROOT).as_posix(),sha256=digest(data),recordedFilename=source,recordedMD5=expected,
          recordedSHA256=published.get(Path(source).name),originalExists=known,
          sourceState='retained-exact' if known else 'cache-missing-rebuilt-separately',
          meshDescriptionSHA256=digest(raw),vertices=len(have[0]),triangles=len(ii),corners=int(ii.size),slots=layout['names']['PolygonGroups__ImportedMaterialSlotName'],
          meshRoundTrip=True,material=mat.stem,materialHash=digest(mat.read_bytes()),textures=tex)
        require(mat.stem.encode()in data and mesh.read_bytes()==data,mesh)
    same={k:np.array_equal(layers[0][k],layers[1][k]) for k in ('Vertices__Position','VertexInstances__Normal','VertexInstances__TextureCoordinate','Triangles__VertexInstanceIndex','VertexInstances__VertexIndex')}
    if tag!='CHICKEN':
        require(all(same.values())and report['Raw']['meshDescriptionSHA256']==report['Roasted']['meshDescriptionSHA256'],same)
        require(report['Raw']['recordedMD5']==report['Roasted']['recordedMD5'],tag)
    result=dict(id='CF-'+tag+'-R01',assets=report,common=same,arraysRepacked=True,ueWrite=False,
        toolchain={q.relative_to(ROOT).as_posix():digest(q.read_bytes())for q in [Path(__file__),LIB/'blocks.py',LIB/'mesh_layers.py']})
    save(dest/'Sources.json',result)
    print(tag,report['Roasted']['triangles'],sum(1 for a in report['Roasted']['textures'].values()if a['exact']),flush=True)
if __name__=='__main__':run(*sys.argv[1:])
