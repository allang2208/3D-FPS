"""Export Transit working sets from the retained Release and SignFix4 catalogs.
Construct the standalone bank, materialize each route, and generate world-space station placement lists.
No engine process, previous Fix directories or fallback from archives."""
import sys,os,hashlib,json,math,collections,subprocess
from pathlib import Path
def require(v,msg):
    if not v:raise ValueError(msg)
def encode(v):return json.dumps(v,ensure_ascii=False,indent=2).replace('\n','\r\n').encode('utf8')
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('xb')as f:f.write(encode(v))
def load(p):return json.loads(p.read_bytes())
def build(root,scope):
    src=root/'Inputs'/scope;dest=root/'Export'/scope
    release=load(src/'published.json');proof=load(src/'production-readback.json')
    result={};usage=collections.Counter()
    for layer in ['source','map']:
        ref=src/(layer+'-after.json');data=load(ref)
        parts=data['modules'];table={m['id']:m for m in parts}
        require(len(table)==len(parts)==proof['modules_total']==42,scope)
        require('FacilityTransit'in table,scope)
        bank=data['facility_flow']['layout_bank']
        require(bank['contract_sha1']==release[layer+'_contract']and len(bank['entries'])==release['layout_count']==proof['layout_count']==120,scope)
        if layer=='source':
            write(dest/'bank-after.json',bank)
            require(sha(dest/'bank-after.json')==sha(src/'bank-after.json'),scope)
        else:require(bank['contract_sha1']==proof['map_contract_sha1'],scope)
        output=dest/layer;outlines=[];layouts=[]
        for module in parts:
            name=module['id'];require(Path(name).name==name and name not in ('.','..'),name)
            f=output/'Modules'/(name+'.json');write(f,module);outlines.append(f)
        for j,(name,route)in enumerate(bank['entries'].items()):
            require('|'.join(sorted('>'.join(pair)for pair in route['route_pairs'].values()))==name,name)
            stations=[];render=[]
            for item in route['pieces']:
                m=table[item['module']];usage[m['id']]+=1
                if m['id']!='FacilityTransit':continue
                stations.append(item)
                a=math.radians(item['yaw']);c=math.cos(a);s=math.sin(a)
                ox,oy,oz=item['origin']
                for part in m['parts']:
                    xyz=[u*v for u,v in zip(part['position'],item['scale'])]
                    x,y,z=xyz
                    render.append([part['mesh'],[round(ox+c*x-s*y,6),round(oy+s*x+c*y,6),round(oz+z,6)],item['yaw']+part.get('yaw',0),
                         [a*b for a,b in zip(part['scale'],item['scale'])],part.get('materials',[])])
            require(len(stations)==1 and len(render)==len(table['FacilityTransit']['parts']),name)
            f=output/'Routes'/('%03d.json'%j)
            write(f,dict(key=name,recipe=route));layouts.append(f)
            if layer=='map':
                # the transit transforms recur across seeds; store one instance list per distinct placement
                packed=encode(render);identifier=hashlib.sha256(packed).hexdigest()
                product=output/'Placements'/(identifier+'.json')
                if not product.exists():write(product,render)
                require(sha(product)==identifier,name)
                write(output/'Assembly'/f.name,dict(layout=name,group='FacilityTransit',placement=identifier,count=len(render)))
        data['modules']=[load(f)for f in outlines]
        nodes=[load(f)for f in layouts]
        data['facility_flow']['layout_bank']['entries']={x['key']:x['recipe']for x in nodes}
        out=dest/ref.name;write(out,data);require(sha(out)==sha(ref),out)
        result[layer]=dict(catalog=sha(out),modules=len(table),routes=len(nodes),parts=len(table['FacilityTransit']['parts']),contract=bank['contract_sha1'])
    result['bank']=sha(dest/'bank-after.json')
    result['module_usage']=usage
    result['placements']={f.name:sha(f) for f in sorted((dest/'map/Placements').glob('*.json'))}
    return result
def inside(root):
    seen=set()
    def guard(k,args):
        if k in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(k)
        if k!='open' or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    data={key:build(root,key)for key in ('Release','SignFix4')}
    write(root/'result.json',data);write(root/'reads.json',sorted(seen))
def main():
    if sys.argv[1]=='--inside':return inside(Path.cwd().resolve())
    require(sys.argv[1]=='TRANSIT',sys.argv[1])
    root=Path(sys.argv[2]).absolute()
    require(root.resolve()==root and not root.exists() and root.is_relative_to(Path.cwd().resolve()/'Work'),root)
    inputs={};p=Path('F:/FPSGAMEData/ArtProduction/DungeonFacility')
    for scope in ('Release','SignFix4'):
        for n in ['published.json','production-readback.json','source-after.json','map-after.json','bank-after.json']:
            src=p/('TransitToneR6'+scope+'-20261202')/n
            require(src.resolve()==src,src);f=root/'Inputs'/scope/n;f.parent.mkdir(exist_ok=True,parents=True)
            with f.open('xb')as w:w.write(src.read_bytes())
            inputs[src.as_posix()]=sha(f);require(sha(f)==sha(src),src)
    write(root/'inputs.json',inputs)
    with (root/'run.py').open('xb')as f:f.write(Path(__file__).read_bytes())
    subprocess.run([sys.executable,'-I','-B','-X','utf8','run.py','--inside'],cwd=root,check=True)
    require({'Inputs/'+s+'/'+n.name for s in ('Release','SignFix4')for n in (root/'Inputs'/s).iterdir()}<=set(load(root/'reads.json')),'missing inputs')
    print('reconstructed',list(load(root/'result.json')))
if __name__=='__main__':main()
