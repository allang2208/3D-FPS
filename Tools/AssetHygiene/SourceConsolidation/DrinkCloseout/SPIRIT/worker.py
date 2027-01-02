"""Private texture/mesh worker. The audit process never runs in the production directory."""
import hashlib,json,os,sys,runpy
from pathlib import Path
here=Path.cwd().resolve()
if here.name not in ("Produce","Compare") or here.parents[3].name!="DrinkSC-01a2cd38":
    raise RuntimeError("Invalid work area")
python=Path(sys.executable).resolve().parent
allowed=[here,python,Path(sys.base_prefix).resolve(),Path(os.environ["TEMP"]).resolve(),Path(os.environ["BLENDER_USER_RESOURCES"]).resolve(),Path("C:/Windows/Fonts")]
if 'bpy' in sys.modules:
    import bpy
    allowed.insert(1, Path(bpy.app.binary_path).resolve().parent)
seen=set()
blocked=[]
def audit(event,args):
    if event in ("socket.connect","os.system","subprocess.Popen"):
        blocked.append(event)
        raise PermissionError(event)
    if event!="open" or not args or isinstance(args[0],int):return
    p=Path(os.fsdecode(args[0])).resolve()
    if not any(p.is_relative_to(a) for a in allowed):
        blocked.append(str(p))
        raise PermissionError(str(p))
    if p.is_relative_to(here) or p.parent==allowed[-1]:
        seen.add(str(p))
sys.addaudithook(audit)
task=sys.argv[-1]
if task!="profile":
    program=here/task
    if program.parent!=here or not program.name.endswith(".py"):raise ValueError(task)
    runpy.run_path(str(program),run_name="__main__")
    with (here/(task+".trace.json")).open("x",encoding="utf8")as stream:
        json.dump(dict(program=task,files=sorted(seen),blocked=blocked),stream)
    if blocked:raise RuntimeError(blocked)
if task=="profile" or task.startswith("author_"):
    import bpy
    def sig(v):return hashlib.sha256(json.dumps(v).encode()).hexdigest()
    def describe(p):
        bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False,use_scripts=False)
        if bpy.data.libraries:raise RuntimeError("external libraries")
        objects={}
        for obj in bpy.data.objects:
            if obj.type not in ("MESH","EMPTY"):continue
            record={"parent":obj.parent.name if obj.parent else None,"world":[list(r)for r in obj.matrix_world],
                    "collections":sorted(col.name for col in obj.users_collection)}
            if obj.type=="MESH":
                me=obj.data
                record.update(vertices=len(me.vertices),faces=len(me.polygons),materials=[m.name for m in me.materials],
                              xyz=sig([list(v.co)for v in me.vertices]),polygons=sig([(list(f.vertices),f.material_index,f.use_smooth)for f in me.polygons]),
                              uv={layer.name:sig([list(x.uv)for x in layer.data]) for layer in me.uv_layers})
            objects[obj.name]=record
        images={}
        for i in bpy.data.images:
            if i.source!="FILE":continue
            file=here/"Textures"/Path(i.filepath.removeprefix("//")).name
            if not file.is_file():raise ValueError(i.filepath)
            digest=hashlib.sha256(i.packed_file.data if i.packed_file else file.read_bytes()).hexdigest()
            if digest!=hashlib.sha256(file.read_bytes()).hexdigest():raise ValueError("packed image changed "+i.name)
            images[i.name]=[i.colorspace_settings.name,digest,bool(i.packed_file)]
            if here.name=="Produce" and not i.packed_file and not Path(bpy.path.abspath(i.filepath)).resolve().is_relative_to(here):
                raise ValueError("external image "+i.filepath)
        return dict(objects=objects,images=images,units=bpy.context.scene.unit_settings.scale_length)
    profiles={p.name:describe(p) for p in sorted(here.glob("*.blend"))}
    with (here/"profiles.json").open("x",encoding="utf8")as stream:
        json.dump(profiles,stream,indent=2)
