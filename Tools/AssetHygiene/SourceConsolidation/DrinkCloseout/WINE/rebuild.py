"""Run in a fresh per-drink folder. Compare only after the worker processes finish."""
import os
import json
import hashlib
from pathlib import Path
import sys
import re

ROOT = Path(__file__).resolve().parent
ROLE = 'WINE'
TASK = 'IT-DRINK-' + ROLE + '-R01'
ASSET = 'BaifeiWine_20261202'
SCRIPT = 'author_baifei_wine.py'
PBR = 'make_baifei_textures.py'
MASTER = 'BaifeiWine_Authored.blend'
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')


def check(test, message):
    if not test:
        raise RuntimeError(str(message))


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, payload):
    with path.open('x', encoding='utf8') as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def worker(mode):
    import runpy

    check(ROOT == Path.cwd().resolve() and ROOT.parent.name == 'DrinkBW-01a2cd38', ROOT)
    roots = {Path(sys.base_prefix).resolve(), Path(sys.executable).resolve().parent}
    fonts = Path('C:/Windows/Fonts').resolve()
    if mode == 'textures':
        import numpy
        import PIL.Image, PIL.ImageDraw, PIL.ImageFont, PIL.ImageFilter
    else:
        import bpy
        check(bpy.app.background and Path(bpy.app.binary_path).resolve() == BLENDER, 'Wrong Blender')
        roots.add(BLENDER.parent)
    reads, outputs, blocked = set(), set(), []

    def validate(event, args):
        if event in ('subprocess.Popen','os.system','socket.connect'):
            blocked.append(event)
            raise PermissionError(event)
        if event != 'open' or not args or isinstance(args[0], int):
            return
        path = Path(os.fsdecode(args[0])).resolve()
        writing = bool(args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_APPEND|os.O_TRUNC))
        if path.is_relative_to(ROOT):
            (outputs if writing else reads).add(path.relative_to(ROOT).as_posix())
        elif not writing and mode == 'textures' and path.is_relative_to(fonts):
            reads.add(path.as_posix())
        elif writing or not any(path.is_relative_to(b) for b in roots):
            blocked.append(str(path))
            raise PermissionError(str(path))
    sys.addaudithook(validate)
    if mode == 'textures':
        runpy.run_path(str(ROOT / PBR), run_name='__main__')
        result = dict(numpy=numpy.__version__, pillow=PIL.__version__)
    else:
        recipe = runpy.run_path(str(ROOT / 'production.py'))
        if mode == 'trial':
            recipe['main']()
        elif mode == 'official':
            bpy.ops.wm.open_mainfile(filepath=str(ROOT/MASTER), load_ui=False, use_scripts=False)
            check(not bpy.data.libraries, 'External Blender links')
            # The author added a studio world after the FBX exports and before saving.
            # Work only on the cold-loaded private scene, never on the original file.
            check(bpy.context.scene.world is not None and bpy.context.scene.world.name=='WineStudio','Unexpected studio')
            bpy.context.scene.world = None
            for im in bpy.data.images:
                if im.source == 'FILE':
                    check(im.packed_file is not None, im.filepath)
            meshes = {}
            for role in ['Shell','Cap','Liquid','Full']:
                name = 'SM_BaifeiWine_' + role
                obj = bpy.data.objects[name]
                obj.hide_set(False)
                obj.hide_viewport = False
                bpy.context.view_layer.update()
                meshes[name] = recipe['export_with_ucx'](obj)
            save(ROOT/'manifest.json', dict(meshes=meshes))
        else:
            raise ValueError(mode)
        imgs = {im.name:dict(packed=hashlib.sha256(im.packed_file.data).hexdigest(),
                             colorspace=im.colorspace_settings.name)
                for im in bpy.data.images if im.source == 'FILE'}
        result = dict(images=imgs, blender=bpy.app.version_string, unit=bpy.context.scene.unit_settings.scale_length,
                      export_world=bpy.context.scene.world.name if bpy.context.scene.world else 'none',
                      source='parametric' if mode=='trial' else MASTER,
                      objects={ob.name:dict(vertices=len(ob.data.vertices), faces=len(ob.data.polygons),
                          uv=[l.name for l in ob.data.uv_layers], slots=[m.name for m in ob.data.materials],
                          matrix=[list(row) for row in ob.matrix_world])
                         for ob in bpy.data.objects if ob.type=='MESH'})
    result.update(reads=sorted(reads), writes=sorted(outputs), blocked=blocked)
    save(ROOT/(mode+'-trace.json'), result)
    check(not blocked, blocked)


def create_index(src):
    fonts = {name for name in re.findall(r'WIN_FONTS / "([^"]+)"',(src/PBR).read_text(encoding='utf8'))}
    return dict(id=TASK, authorRoot='SourceAssets/'+ASSET,
                inputs={p:sha(src/p) for p in (PBR,SCRIPT,MASTER)},
                fonts={name:sha(Path('C:/Windows/Fonts')/name) for name in sorted(fonts)},
                blender=sha(BLENDER), schema=1)


def run(stage, batch):
    import subprocess
    import shutil
    import datetime
    project = Path.cwd().resolve()
    check(ROOT == project/'Tools/AssetHygiene/SourceConsolidation/DrinkCloseout'/ROLE, ROOT)
    check(re.fullmatch('[A-Za-z0-9_-]{1,32}',batch) and stage in ('trial','official'), 'stage batch')
    spec = load(ROOT/'entry.json')
    src = project/spec['authorRoot']
    check(src == project/'SourceAssets'/ASSET and src.resolve() == src, src)
    check(create_index(src) == spec,'Input revision differs')
    job = project/'Work/DrinkBW-01a2cd38'/(ROLE+'-'+batch)
    check(job.resolve()==job, job)
    job.mkdir(parents=True,exist_ok=False)
    for sub in ('tmp','profile'):
        (job/sub).mkdir()
    for p in (PBR,SCRIPT) + ((MASTER,) if stage == 'official' else ()):
        check((src/p).resolve()==src/p,p)
        shutil.copyfile(src/p,job/p)
        check(sha(job/p)==spec['inputs'][p],p)
    shutil.copyfile(ROOT/'rebuild.py',job/'worker.py')
    # Only the production segment is allowed. Drop both external image roots and renderer functions.
    program = (job/SCRIPT).read_text(encoding='utf8')
    program = program[:program.index('ICON_DIR = ')] + program[program.index('OUTER_PROFILE = '):]
    program = program[:program.index('def aim(')] + program[program.index('def main()'): ]
    program = program[:program.index('    cam = setup_studio()')] + program[program.index('    bpy.ops.wm.save_as_mainfile'):]
    check(not any(x in program for x in ('render.render','D:\\','F:\\','QA_DIR','ICON_DIR')), 'unredirected path')
    (job/'production.py').write_text(program,encoding='utf8')
    env = dict(os.environ,TEMP=str(job/'tmp'),TMP=str(job/'tmp'),BLENDER_USER_RESOURCES=str(job/'profile'),
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    steps = []
    for action, cmd in [
        ('textures',[sys.executable,'-I','-B','-X','utf8','worker.py','--run','textures']),
        (stage,[str(BLENDER),'-b','-t','1','--factory-startup','--offline-mode','--disable-autoexec',
                '--python-exit-code','7','--python',str(job/'worker.py'),'--','--run',stage])]:
        with (job/(action+'.log')).open('xb') as f:
            p = subprocess.run(cmd,cwd=job,stdout=f,stderr=subprocess.STDOUT,env=env,
                    creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        print(TASK, action, p.returncode, flush=True)
        check(p.returncode==0,job/(action+'.log'))
        steps.append(dict(cmd=cmd,exit=p.returncode,trace=load(job/(action+'-trace.json'))))
    check(create_index(src) == spec, 'Inputs changed during build')
    report = dict(id=TASK, stage=stage, at=datetime.datetime.now().astimezone().isoformat(), inputs=spec,
                  script=sha(ROOT/'rebuild.py'),production=sha(job/'production.py'),
                  directory=job.as_posix(), steps=steps)
    save(job/'build.json',report)
    compare(src,job,report)


def inspect_fbx(p):
    import types
    import array
    import collections
    import numpy as np
    if 'io_scene_fbx' not in sys.modules:
        pkg = types.ModuleType('io_scene_fbx')
        pkg.__path__ = [str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
        sys.modules['io_scene_fbx'] = pkg
    from io_scene_fbx.parse_fbx import parse
    scene, version = parse(str(p))
    objects = next(x for x in scene.elems if x.id == b'Objects')
    name = {x.props[0]:(x.id,*x.props[1:]) for x in objects.elems}
    name[0] = (b'root',)
    connections = next(x for x in scene.elems if x.id == b'Connections')
    edges = [(c.props[0],name[c.props[1]],name[c.props[2]],*c.props[3:]) for c in connections.elems]
    arrays, constants = {}, []
    def visit(x,key):
        for j,prop in enumerate(x.props):
            ref = key+':'+str(j)
            if isinstance(prop,array.array):
                arrays[ref] = np.asarray(prop)
            else:
                constants.append((ref,prop))
        count = collections.Counter()
        for c in x.elems:
            visit(c,key+'/'+c.id.decode()+'#'+str(count[c.id]))
            count[c.id]+=1
    for i, obj in enumerate(objects.elems):
        if obj.id in [b'Model',b'Geometry',b'Material',b'NodeAttribute']:
            for j,child in enumerate(obj.elems):
                visit(child,obj.id.decode()+str(i)+'/'+child.id.decode()+'#'+str(j))
    units=next(x for x in scene.elems if x.id==b'GlobalSettings')
    visit(units,'globals')
    return (version,list(name.values()),edges,constants), arrays


def compare(src,job,report):
    import numpy as np
    from PIL import Image
    generated = load(job/'manifest.json')
    approved = load(src/'manifest.json')
    check(generated['meshes'].keys()==approved['meshes'].keys() and len(approved['meshes'])==4, 'mesh list')
    if report['stage']=='trial':
        check(all(generated[k]==v for k,v in approved.items() if k not in ('meshes','renders')), 'parameters')
    info = report['steps'][1]['trace']
    check(len(info['objects'])==4 and info['unit']==1.0,'scene')
    check(info['export_world']=='none' and all(not v['trace']['blocked'] for v in report['steps']), 'isolation')
    image_inputs={}
    files = {f.name:f for f in (src/'Textures').glob('*.png')}
    check(files.keys()=={p.name for p in (job/'Textures').glob('*.png')}, 'texture list')
    for name,p in files.items():
        f=job/'Textures'/name
        equal=sha(p)==sha(f)
        check(equal, 'Regenerated PBR file is not byte-identical: '+name)
        with Image.open(p) as im, Image.open(f) as made:
            check(im.size==made.size and im.mode==made.mode and im.tobytes()==made.tobytes(),name)
            image_inputs[name]=dict(reference=sha(p),built=sha(f),size=im.size,encoding=im.mode,byteExact=equal)
    check(set(info['images'])==set(files),'Missing packed image')
    for name,v in info['images'].items():
        check(image_inputs[name]['built']==v['packed'],name)
    comparisons={}
    for name, spec in approved['meshes'].items():
        candidate=generated['meshes'][name]
        check({**candidate,'file':spec['file']}==spec, (name,candidate,spec))
        ref,produced=src/'Export'/(name+'.fbx'),job/'Export'/(name+'.fbx')
        a,values = inspect_fbx(ref)
        b,trial = inspect_fbx(produced)
        check(a==b, ('structure',name,[(i,str(next(((j,k) for j,k in zip(x,y) if j!=k),None))[:250]) for i,(x,y) in enumerate(zip(a,b)) if i and x!=y]))
        check(values.keys()==trial.keys(),name)
        changes=[]
        for k,r in values.items():
            v=trial[k]
            if not np.array_equal(r,v):
                changes.append([k,len(r),len(v),float(np.max(np.abs(r-v))) if r.shape==v.shape else None])
        check(not changes, (name,changes[:20]))
        comparisons[name]=dict(source=sha(ref),generated=sha(produced),arrays=len(values),
                               arraysExact=len(values),structureEqual=True,definition=spec)
    report.update(passed=True,fbx=comparisons,textureFiles=image_inputs,
                  numericArrays=sum(v['arrays'] for v in comparisons.values()),
                  textureBytesExact=sum(v['byteExact'] for v in image_inputs.values()),
                  ueRun=False,iconRendered=False)
    save(job/'evidence.json',report)
    print(job/'evidence.json',report['numericArrays'], report['textureBytesExact'])

if __name__ == '__main__':
    if '--run' in sys.argv:
        worker(sys.argv[-1])
    else:
        run(*sys.argv[1:])
