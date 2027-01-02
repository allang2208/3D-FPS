"""Offline effect source exporter. Does not import Unreal or load an old host."""
import argparse, ast, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / 'index.json').read_bytes())

def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def write(f, value):
    f.parent.mkdir(exist_ok=True, parents=True)
    with f.open('xb') as stream:
        stream.write((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())

def text(f):
    return f.read_text('utf-8-sig')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--project', type=Path, default=HERE.parents[3])
    parser.add_argument('--blender', type=Path, default=os.environ.get('BLENDER_EXE','blender'))
    parser.add_argument('--art-python', type=Path, default=os.environ.get('FPSGAME_ART_PYTHON',sys.executable))
    args = parser.parse_args()
    base = args.project.absolute()
    dest = args.destination.absolute()
    if dest.exists() or dest.resolve()!=dest or base.resolve()!=base:
        raise ValueError('Choose a new directory without reparse points')
    if any(dest.is_relative_to((base/p).resolve()) for p in ['SourceAssets','Content','Tools','Source']) or dest.is_relative_to(base/'Content') or dest.is_relative_to(base/'SourceAssets'):
        raise ValueError('Use an isolated work directory')
    dest.mkdir(parents=True)
    kind=SPEC['kind']
    trees={}
    bundle={}
    for rel,sha in SPEC['inputs'].items():
        x=base/rel
        if x.resolve()!=x and not (
            rel=='Content/ColdSteelData/enhancement.json' and x.resolve()==(base/'Content').resolve()/'ColdSteelData/enhancement.json'):
            raise ValueError(rel)
        if digest(x)!=sha:
            raise ValueError('Review revised source: '+rel)
        if rel in SPEC['authoring']:
            tree=ast.parse(text(x))
            trees[rel]=tree
            # All calls with arguments, including graph wiring inside loops and functions.
            calls=[(a.lineno,ast.unparse(a)) for a in ast.walk(tree) if isinstance(a,ast.Call)]
            bundle[rel]={'operations':sorted(calls), 'instructions':ast.unparse(tree)}
        if x.suffix.lower()=='.hlsl':
            body=text(x).strip()+'\n'
            target=dest/'Shaders'/x.name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(body.encode())
    if kind==11:
        build_arrows(dest,trees)
    elif kind==12:
        for part,depth in [('Drop',0.65),('Mist',2.0)]:
            name='Bleed'+part+'.hlsl'
            body=text(dest/'Shaders'/name)
            recipe={'base':'M_BleedBurst'+part,'depthFadeCm':depth,
                'vertexChannels':['R','G','B','Alpha','Age','Variation'],
                'opacity':['DepthFade',body], 'emissive':['EyeAdaptationInverse','return float3(R,G,B)*lerp(1,.78,saturate(Age));'],
                'outputs':['MP_EMISSIVE_COLOR','MP_OPACITY','MP_FRONT_MATERIAL']}
            write(dest/(part+'.material.json'),recipe)
    elif kind==13:
        build_fire(dest,trees)
    elif kind==14:
        write(dest/'Resident.material.json',{'M_ResidentFocusOutline':{
            'shader': text(dest/'Shaders/resident_outline.hlsl'), 'replacePin':['Yellow','ResidentStencil'],
            'priority':31,'blendable':False},'M_ResidentShopHighlightResponse':{
            'shader':text(dest/'Shaders/shop_highlights.hlsl'),'domain':'post-process','position':'before depth of field',
            'pins':['SceneInput','ResidentId','VisibleDepth','ResidentDepth','EyeExposure','VisibleResidentSlots']}})
    elif kind==15:
        write(dest/'Tracer.material.json',[
            {'edition':n,'parent':n-1,'name':'M_BallisticTracer'+s,'shader':text(dest/'Shaders'/('Tracer'+s+'.hlsl'))}
            for n,s in [(13,'VisibleV13'),(14,'FineV14')]])
    elif kind in (16,17):
        project=dest/'Local'
        for rel,sha in SPEC['inputs'].items():
            if rel in SPEC['authoring'] or Path(rel).suffix=='.ps1':
                continue
            target=project/rel
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(base/rel,target)
            if digest(target)!=sha: raise ValueError('Input changed: '+rel)
        if kind==16:
            root=project/'SourceAssets/AzureDragon20261004'
            programs=['ClawV10/author_textures.py','ClawV10/author_scale_detail.py','HudV10/author_hud.py']
            model='ClawV10/author_fab_claw.py'
        else:
            root=project/'SourceAssets/Dealer20261004'
            programs=['author_art.py','AudioV3/author_audio.py']
            model='author_model.py'
        # Generated assets stay in the new workspace. Rendering and UE publishing are excluded.
        for rel in programs:
            command = sys.executable
            env = os.environ.copy()
            if rel=='author_art.py':
                import fontTools
                command = str(args.art_python)
                env['FPSGAME_FONTTOOLS'] = str(Path(fontTools.__file__).resolve().parents[1])
            subprocess.run([command,'-I','-B',str(root/rel)],cwd=project,check=True,env=env)
        blender=str(args.blender)
        subprocess.run([blender,'--background','--factory-startup','--disable-autoexec','-t','3','--python-exit-code','1','--python',str(root/model)],cwd=project,check=True)
        if kind==16:
            (dest/'Shaders/HudLayout.hlsl').write_bytes((text(root/'HudV10/HudLayout.hlsl').strip()+'\n').encode())
    write(dest/'authoring.json',{'edition':SPEC['id'],'nodes':bundle,'shared':SPEC['shared'],'consumers':SPEC['consumers']})

def equations(nodes, namespace):
    # The isolated expression subset contains literals, variables, joins and conditionals only.
    allowed=(ast.Module,ast.Assign,ast.If,ast.IfExp,ast.Tuple,ast.Constant,ast.Name,ast.Load,ast.Store,ast.Dict,
        ast.List,ast.FormattedValue,ast.JoinedStr,ast.BinOp,ast.Add,ast.Subscript,ast.Compare,ast.Eq)
    mod=ast.Module(body=nodes,type_ignores=[])
    if not all(isinstance(n,allowed)for n in ast.walk(mod)):
        raise ValueError('Review the new expression format')
    exec(compile(mod,'<effect-equations>','exec'),{'__builtins__':{}},namespace)

def types():
    return dict(FLOAT='float', VEC2='float2', VEC3='float3', POSITION='position', COLOR='float4')

def build_arrows(dest,trees):
    t=next(t for k,t in trees.items()if 'ColdMist'in k)
    body=next(a.body for a in t.body if isinstance(a,ast.FunctionDef)and a.name=='layer')
    def value(a):
        return isinstance(a,ast.Assign)and isinstance(a.targets[0],ast.Name)and a.targets[0].id
    equations_start=next(i for i,a in enumerate(body)if value(a)=='seed')
    equations_end=next(i for i,a in enumerate(body)if value(a)=='common')
    rates=next(a for a in body if value(a)=='count')
    for burst in (False,True):
        layers={}
        for mist,name in [(True,'ColdVeil'),(False,'FloatingWhiteMotes')]:
            ns=dict(types(),mist=mist,burst=burst)
            equations([rates]+body[equations_start:equations_end+1],ns)
            common=ns['common']
            layers[name]={'burst':burst,'count':int(ns['count']),'spawn':{'Particles.Lifetime':('float',ns['life']),**common},'update':common}
        write(dest/('NS_ArrowColdBurst.json' if burst else 'NS_ArrowColdMist.json'),layers)
    shaders=[a.value for a in ast.walk(t)if isinstance(a,ast.Constant)and isinstance(a.value,str)and a.value.startswith(('float2 p=','return C*'))]
    write(dest/'M_ArrowWhiteMotes.json',shaders)
    t=next(t for k,t in trees.items()if 'WarmFire'in k)
    calls=[ast.unparse(a)for a in ast.walk(t)if isinstance(a,ast.Call) and isinstance(a.func,ast.Name)and a.func.id in ('put','setdata')]
    source=next(ast.literal_eval(a.value)for a in t.body if value(a)=='SOURCE')
    write(dest/'NS_ElementalArrowFire.json',{'derive':source,'layers':calls,'revision':'20261109-v2'})

def build_fire(dest,trees):
    t=next(t for k,t in trees.items()if k.endswith('author_torch_campfire.py'))
    t2=next(t for k,t in trees.items()if k.endswith('apply_visibility_fix.py'))
    def start(a):
        return isinstance(a,ast.Assign)and isinstance(a.targets[0],ast.Name)and a.targets[0].id
    params=next(i for i,a in enumerate(t.body)if start(a)=='seed')
    body=next(a.body for a in t.body if isinstance(a,ast.For)and 'layers.items()'in ast.unparse(a.iter))
    first=next(i for i,a in enumerate(body)if start(a)=='size')
    last=next(i for i,a in enumerate(body)if start(a)=='values')
    ns=types()
    equations(t.body[params:params+4],ns)
    final={}
    for name,v in ns['layers'].items():
        block=dict(ns,name=name,params=v)
        equations(body[first:last+2],block)
        final[name]={'spawn':block['values'],'rate':v['rate']}
    changes=[[ast.literal_eval(k)for k in a.value.args[:4]]for a in t2.body if isinstance(a,ast.Expr)and isinstance(a.value,ast.Call)and ast.unparse(a.value.func)=='put']
    final['Fire'].update(rate=float(changes[0][-1][7:-1]),visibility=changes,fadeCm=4,eyeAdaptationInverse=1.0,emissiveGain=0.12)
    final['Smoke']['fadeCm']=8
    write(dest/'NS_CampfireTorchFire.json',final)

if __name__=='__main__':
    main()
