"""Shared isolated production runner for the porcelain and can editions. Run via their rebuild.py."""
from pathlib import Path
import datetime, hashlib, json, os, re, shutil, subprocess, sys
import PIL, numpy as np
from PIL import Image

LIB = Path(__file__).resolve().parents[1]
ROOT = LIB.parents[3]
WORK = ROOT / "Work/DrinkSC-01a2cd38"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
RECIPE = {
    "SPIRIT": ("Chongtian_20261202","author_chongtian.py","make_chongtian_textures.py","Chongtian_Master.blend"),
    "CRAFT": ("DalishiCraft_20261202","author_dalishi_craft.py","make_dalishi_textures.py","DalishiCraft_Master.blend")
}


def check(v, what):
    if not v:
        raise RuntimeError(str(what))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2,sort_keys=True)


def stage_inputs(tag,base):
    _,author,tex,master=RECIPE[tag]
    names=[author,tex,master]
    if tag=="SPIRIT":
        names.append("Chongtian_Authored.blend")
    return dict(id="IT-DRINK-"+tag+"-R01",folder=base.relative_to(ROOT).as_posix(),
                fingerprints={name:sha(base/name) for name in names},blender=sha(BLENDER),
                python=sys.version.split()[0],numpy=np.__version__,pillow=PIL.__version__)


# After opening the isolated copy of the accepted master, rebind all images to private textures.
OPEN = '''
    bpy.ops.wm.open_mainfile(filepath=str(Path.cwd() / "Master" / "{master}"), load_ui=False,use_scripts=False)
    if bpy.data.libraries:
        raise RuntimeError("Unexpected linked library")
    for image in bpy.data.images:
        if image.source == "FILE":
            file = Path.cwd() / "Textures" / Path(image.filepath.removeprefix("//")).name
            if not file.is_file():
                raise RuntimeError(image.name)
            image.filepath = str(file)
    bpy.context.view_layer.update()
'''
BOTTLE = '''
    o = bpy.data.objects
    body, front_lbl, back_lbl, cap, liquid, ribbon_mount, ucx_body, ucx_cap = [
        o[n] for n in ("Chongtian_PorcelainBody","Chongtian_FrontLabel","Chongtian_BackLabel",
        "Chongtian_Cap","Chongtian_Liquid","Empty_RibbonMount","UCX_Chongtian_Body","UCX_Chongtian_Cap")]
    ribbon_parts = [o[n] for n in ("Ribbon_NeckCollar","Ribbon_KnotCross","Ribbon_Tail_Left","Ribbon_Tail_Right")]
'''


# The can master was saved *after* the exporter used a centimetre scale and
# returned the mesh to metres. Repeating that round trip blindly adds error.
PREPARE_CAN = '''
    reset_scene()
    recipe = build_can_mesh()
    raw = [tuple(v.co) for v in recipe.data.vertices]
    faces = [(tuple(p.vertices), p.material_index) for p in recipe.data.polygons]
    recipe.data.transform(Matrix.Scale(100.0, 4))
    recipe.data.transform(Matrix.Scale(0.01, 4))
    expected = [tuple(v.co) for v in recipe.data.vertices]
'''
RECOVER_CAN = '''
    can_obj, = [o for o in bpy.data.objects if o.type=="MESH"]
    if expected != [tuple(v.co) for v in can_obj.data.vertices]:
        raise ValueError("Current bottle differs from the authored metric round trip")
    if faces != [(tuple(p.vertices), p.material_index) for p in can_obj.data.polygons]:
        raise ValueError("Current topology or material assignment differs from the approved recipe")
    for vert,value in zip(can_obj.data.vertices,raw):
        vert.co = value
    can_obj.data.update()
'''


def production_copy(tag, mode, author, tex):
    _,_,_,master = RECIPE[tag]
    code = author.read_text(encoding="utf-8-sig")
    text = tex.read_text(encoding="utf-8-sig")
    code = code[code.index("from __future__"):];text=text[text.index("from __future__"):]
    code = re.sub(r'(?m)^(QA_DIR|REVIEW_DIR|ICON_OUT) = Path\(.+\)$',r'\1 = Path.cwd() / "unused"',code)
    icon_name = "liquor_chongtian.png" if tag=="SPIRIT" else "beer_dalishi.png"
    code=code.replace('ICON_OUT = Path.cwd() / "unused"','ICON_OUT = Path.cwd() / "unused" / "'+icon_name+'"')
    if tag=="SPIRIT":
        code=code[:code.index("    # Hide collision proxies")]+"\nmain()\n"
        if mode=="official":
            code = (code[:code.index("    clear_scene()",code.index("def main()"))]
                    + OPEN.format(master=master)+ BOTTLE + code[code.index("    # Verify minimum ribbon"):])
    else:
        text=re.sub(r'(?m)^OUT_DIR = Path\(.+\)$','OUT_DIR = Path.cwd() / "Textures"',text)
        code=re.sub(r'(?m)^OUT = Path\(.+\)$','OUT = Path.cwd()',code)
        code = code[:code.index("def main():")]
        code += '\ndef main():\n'
        if mode=="trial":
            # Blender's FBX exporter takes ambient material colour from the studio world.
            # Preserve that input while omitting every camera and render operation.
            code+='    reset_scene()\n    can_obj = build_can_mesh()\n'
            code+='    for light in setup_studio_lighting():\n        bpy.data.objects.remove(light,do_unlink=True)\n'
        else:
            code+=PREPARE_CAN+OPEN.format(master=master)+RECOVER_CAN
        code+='    export_ue_fbx(can_obj)\nmain()\n'
    code=code.replace('bpy.ops.wm.save_as_mainfile(', 'bpy.context.preferences.filepaths.file_preview_type="NONE"; bpy.ops.wm.save_as_mainfile(')
    check(not re.search(r'[A-Za-z]:[\\/]',code+text.replace("C:\\Windows\\Fonts","")), "Unexpected production path")
    return code,text


def execute(tag, mode, label):
    check(mode in ("trial","official") and re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',label),label)
    check(Path.cwd().resolve()==ROOT and WORK.resolve()==WORK,(ROOT,WORK))
    folder,author,tex,master=RECIPE[tag]
    base=ROOT/"SourceAssets"/folder
    entry=LIB/tag/"entry.json"
    expected=stage_inputs(tag,base)
    if mode=="official" or entry.exists():
        check(load(entry)==expected,entry)
    job=WORK/label/tag/mode
    check(job.resolve()==job and not job.exists(),job)
    production=job/"Produce"
    production.mkdir(parents=True)
    audit=job/"Compare"
    audit.mkdir()
    (job/"tmp").mkdir()
    (job/"profile").mkdir()
    code,text=production_copy(tag,mode,base/author,base/tex)
    (production/author).write_text(code,encoding="utf-8")
    (production/tex).write_text(text,encoding="utf-8")
    worker=LIB/"SPIRIT"/"worker.py"
    shutil.copyfile(worker,production/worker.name)
    if mode=="official":
        dest=production/"Master"/master
        dest.parent.mkdir()
        shutil.copyfile(base/master,dest)
        check(sha(dest)==expected["fingerprints"][master],master)
    env={**os.environ,"CHONGTIAN_SKIP_RENDER":"1","TEMP":str(job/"tmp"),"TMP":str(job/"tmp"),
        "USERPROFILE":str(job/"profile"),"HOME":str(job/"profile"),
        "PYTHONDONTWRITEBYTECODE":"1","PYTHONNOUSERSITE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1",
        "BLENDER_USER_RESOURCES":str(job/"profile")}
    b=[str(BLENDER),"-b","-t","1","--factory-startup","--disable-autoexec","--offline-mode",
       "--python-exit-code","13","--python"]
    commands=[]
    def run(name,cmd,cwd):
        with (job/(name+".log")).open("xb") as f:
            p=subprocess.run(cmd,env=env,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,
                             creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        print(tag,mode,name,p.returncode,flush=True)
        check(p.returncode==0,job/(name+".log"))
        commands.append(dict(command=cmd,exitCode=p.returncode))
    run("textures",[sys.executable,"-I","-B","-X","utf8",str(production/worker.name),tex],production)
    run("export",b+[str(production/worker.name),"--",author],production)
    # Verification runs only after the authoring processes have exited.
    shutil.copyfile(worker,audit/worker.name)
    for p in base.glob("*.blend"):
        shutil.copyfile(p,audit/p.name)
    shutil.copytree(production/"Textures",audit/"Textures")
    run("scene",b+[str(audit/worker.name),"--","profile"],audit)
    check(stage_inputs(tag,base)==expected,"production changed during build")
    detail=dict(**expected,stage=mode,at=datetime.datetime.now().astimezone().isoformat(),
                authorSource="parameterized" if mode=="trial" else master,commands=commands,
                isolatedPrograms={p.name:sha(p) for p in production.glob("*.py")},
                access=[load(production/(name+".trace.json")) for name in (author,tex)])
    save(job/"production.json",detail)
    return job
