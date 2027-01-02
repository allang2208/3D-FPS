"""Materialize two flat display meshes and the two approved bakery placement lists."""
from pathlib import Path
import numpy as np
import sys,json,hashlib,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blocks,mesh_layers,bakery_oven_details,bakery_furnish
def require(cond,detail):
    if not cond:raise ValueError(detail)
def write(path,v):
    with path.open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,indent=2)
def read(path):
    b=path.read_bytes()
    h,=blocks.blocks(b)
    raw=b''.join(blocks.decode(b,h))
    a,layout=mesh_layers.parse(raw)
    require(b''.join(mesh_layers.chunks(a))==raw,path)
    tri=a['Triangles__VertexInstanceIndex']
    xyz=a['Vertices__Position'][a['VertexInstances__VertexIndex'][tri]]
    uv=a['VertexInstances__TextureCoordinate'][tri]
    normals=a['VertexInstances__Normal'][tri]
    groups=a['Triangles__PolygonGroupIndex']
    require(np.isfinite(xyz).all()and np.isfinite(uv).all()and np.isfinite(normals).all(),path)
    materials=sorted(set(s.decode()for s in re.findall(rb'/Game/Items/Consumables/\w+/Materials/M_\w+',b)))
    require(len(materials)==1 and not groups.any(),path)
    return xyz,uv,normals,dict(material=materials[0],slots=layout['names']['PolygonGroups__ImportedMaterialSlotName'],faces=len(tri),bulk=hashlib.sha256(raw).hexdigest())
def turn(pts):
    return pts[:,:,[2,1,0]]*np.array([-1,1,1],np.float32)
def current_layout():
    # Only replay the two pure placement recipes. No level or UE module is loaded.
    import ast, math
    path=Path('apply_bakery_upgrade_r2.py')
    tree=ast.parse(path.read_bytes())
    fn,=[node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=='update_bakery_in_place']
    placements=[]
    def record(role,path,at,size,yaw=0.,**kwargs):
        if path.endswith(('CounterBread','CounterBaguette')):
            placements.append(dict(role=role,path=path,at=at,size=size,yaw=yaw))
    env=dict(math=math,DEST_FIX='',place_exact=lambda *a,**kw:None,place_sized=record)
    nodes=[]
    for node in tree.body+fn.body:
        if isinstance(node,ast.Assign):
            names={n.id for n in ast.walk(node) if isinstance(n,ast.Name)and isinstance(n.ctx,ast.Store)}
            if names and names<={'HILLS','BAKERY_FURN','COUNTER_X','COUNTER_Y','COUNTER_HEIGHT','LOFT_Z','cab_x','cab_y','bk_x','bk_y'}:
                nodes.append(node)
        if isinstance(node,ast.FunctionDef) and node.name in ('cooling_board','bread_basket'):nodes.append(node)
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and getattr(node.value.func,'id',None) in ('cooling_board','bread_basket'):nodes.append(node)
        if isinstance(node,ast.For) and 'Baking' in ast.get_source_segment(path.read_text(encoding='utf-8-sig'),node):
            if all(isinstance(v,ast.Expr)and isinstance(v.value,ast.Call) and getattr(v.value.func,'id',None)=='place_sized'for v in node.body):
                nodes.append(node)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),env)
    return placements
def run():
    # The approved import_props.py consumes render data, with half-precision UVs.
    script=Path('import_props.py').read_text(encoding='utf-8-sig')
    for text in ('u.Rotator(pitch=90)','GeometryScriptLODType.RENDER_DATA','mesh_api.remove_collisions(target)','new_materials=[s.material_interface for s in donor.static_materials]'):
        require(text in script,text)
    items=json.loads(Path('items.json').read_bytes())
    tables=json.loads(Path('scene_search_loot.json').read_bytes())['pools']
    out=dict(products={},display=[],oven=[])
    for name,what in [('Bread','bread'),('Baguette','baguette_bread')]:
        p=Path('SM_'+name+'.uasset')
        xyz,uv,normal,orig=read(p)
        require(items[what]['world_mesh'].split('.')[0].endswith('/'+p.stem),what)
        np.savez('SM_BakeryCounter'+name+'.npz',xyz=turn(xyz),uv=uv.astype(np.float16),normals=turn(normal))
        weights=[(pool['id'],e['weight']) for pool in tables for e in pool['entries']if e['id']==what]
        require(weights and len(set(k[0]for k in weights))==len(weights),what)
        out['products'][what]=dict(origin=orig,loot=weights,definition=items[what])
    def collect(group):
        def place(role,path,at,size,rotation,*other):
            if path.endswith(('CounterBread','CounterBaguette')):
                out[group].append(dict(role=role,path=path,at=at,size=size,yaw=rotation))
        return place
    bakery_furnish.build_furnishings(collect('display'))
    bakery_oven_details.build_oven_details(collect('oven'))
    out['current']=current_layout()
    require([q for q in out['current'] if q['role'].startswith('Baking')]==out['oven'],'oven placement')
    write(Path('placed.json'),out)
if __name__=='__main__':run()
