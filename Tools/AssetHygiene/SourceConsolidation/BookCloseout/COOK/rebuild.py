"""BK-COOK-R01. Recreate on a new work root without loading UE or writing to the live sources."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
ID = "BK-COOK-R01"
GAME = ROOT / "Content/Building/CookingManual20261208"
PR = Path("F:/FPSGAMEData/ArtProduction")
SRC = PR / "SourceAssets/UI/CookingManual20261208"
TEX = PR / "CookingManual20261208/Textures"
SCRIPTS = ROOT / "Tools/CookingManual"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
MASTER = "CookingManual_Master.blend"
BINDING = "AlchemyManualBindingTangents.blend"
PBR = "author_cooking_manual_assets.py"
MESH = "author_cooking_manual_meshes.py"
IMAGES = "parchment tomato_eggs tomato_pork hunter_stew ingredients extra_items utensils crest crystal_dumplings flour".split()
FONT_NAMES = ["LXGWWenKai-Medium.ttf", "LXGWWenKai-Regular.ttf"]


def require(test, context):
    if not test:
        raise RuntimeError(str(context))


def sha(p):
    with p.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def write(p, info):
    with p.open("x", encoding="utf8") as fh:
        json.dump(info, fh, indent=2, ensure_ascii=False)


def sources():
    mapping = {name: SCRIPTS / name for name in (MESH, PBR)}
    mapping[BINDING] = ROOT / "SourceAssets/AlchemyManualBindingTangents20261016" / BINDING
    mapping[MASTER] = SRC / MASTER
    for k in IMAGES:
        mapping[k+".jpg"] = SRC / "RawIllustrations" / (k+".jpg")
    for f in FONT_NAMES:
        mapping[f] = ROOT / "Content/UI/CookingManual/Fonts" / f
    for name in ("dish_crystal_dumplings.ink.xz", "flour.ink.xz", "ink.json"):
        mapping[name] = HERE / name
    return mapping


def build_index():
    return dict(id=ID, blender=sha(BLENDER), inputs={
        k:dict(path=p.resolve().as_posix(),sha256=sha(p)) for k,p in sources().items()
    })


def prepare(job, stage, spec):
    permitted = {}
    for k, p in sources().items():
        if k == BINDING and stage == "official":
            continue
        dest = job / "Inputs" / k
        require(not dest.exists() and dest.resolve().is_relative_to(job),dest)
        shutil.copyfile(p,dest)
        require(sha(dest)==spec["inputs"][k]["sha256"],p)
        permitted[k]=sha(dest)
    # Drop the old raw-directory initializer and every old absolute path.
    # Keep the approved algorithms, skip the QA sheet and call production functions only.
    code = (job/"Inputs"/PBR).read_text(encoding="utf-8-sig")
    code = code[code.index("from __future__"):code.index("def build_qa_sheet(")]
    code = code[:code.index("REPO_ROOT =")] + (
        'SRC_ARCHIVE = Path.cwd() / "Inputs"\n'
        'TEX_DIR = Path.cwd() / "Textures"\n'
        'FONT_REG = SRC_ARCHIVE / "LXGWWenKai-Regular.ttf"\n'
        'FONT_MED = SRC_ARCHIVE / "LXGWWenKai-Medium.ttf"\n'
        'RAW_FILES = {k:SRC_ARCHIVE/(k+".jpg") for k in '+repr(IMAGES)+'}\n\n'
    ) + code[code.index("def seamless_value_noise("):]
    code = code[:code.index("    # Archive raw masters")] + code[code.index("    # A. Full-bleed"):]
    code = code.replace("TEX_DIR = Path.cwd() / \"Textures\"", "TEX_DIR = Path.cwd() / \"Foundation\"")
    require("BRAIN_DIR" not in code and "F:/" not in code and "C:/" not in code, "texture paths")
    (job/"textures.py").write_text(code,encoding="utf8")
    code = (job/"Inputs"/MESH).read_text(encoding="utf-8-sig")
    code = code[code.index("from __future__"):code.index('if __name__ == "__main__":')]
    code = code[:code.index("REPO_ROOT =")] + (
        'SRC_DIR = Path.cwd()\n'
        'EXP_DIR = SRC_DIR / "Export"\n'
        'TEX_DIR = SRC_DIR / "Textures"\n'
        'REF_BLEND = SRC_DIR / "Inputs" / "' + BINDING + '"\n\n'
    ) + code[code.index("def make_mat("):]
    code = code.replace("    audits = [audit_mesh", "    prepare_export()\n    audits = [audit_mesh")
    require(not re.search(r"[CDF]:[/\\]",code), "model paths")
    (job/"scene.py").write_text(code,encoding="utf8")
    shutil.copyfile(HERE/"worker.py",job/"worker.py")
    return permitted


def produce(job,stage):
    env={**os.environ, "BLENDER_USER_RESOURCES":str(job/"profile"),
         "PYTHONDONTWRITEBYTECODE":"1", "TEMP":str(job/"tmp"), "TMP":str(job/"tmp"),
         "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","USERPROFILE":str(job/"profile"),"HOME":str(job/"profile")}
    steps=[]
    for name, cmd in [
        ("textures",[sys.executable,"-I","-B","-X","utf8","worker.py","textures"]),
        ("scene",[str(BLENDER),"-b","--factory-startup","--disable-autoexec","--offline-mode","-t","2",
                  "--python-exit-code","3","--python",str(job/"worker.py"),"--",stage])
    ]:
        log=job/(name+".log")
        with log.open('xb') as out:
            result=subprocess.run(cmd, cwd=job, env=env, stdin=subprocess.DEVNULL, stdout=out,stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        print(name,result.returncode,flush=True)
        require(result.returncode==0,log)
        steps.append(dict(command=cmd,exitCode=result.returncode,trace=load(job/(name+"-trace.json"))))
    return steps


def run(stage, batch):
    require(ROOT==Path.cwd().resolve() and HERE==ROOT/"Tools/AssetHygiene/SourceConsolidation/BookCloseout/COOK",ROOT)
    require(stage in ("trial","official") and re.fullmatch("[a-zA-Z0-9_-]{1,40}",batch),batch)
    spec=load(HERE/"release.json")
    require(build_index()==spec,"approved inputs changed")
    initial=load(HERE/"inputs.json")
    require(initial["id"]==spec["id"] and initial["blender"]==spec["blender"],"Toolchain revision")
    require(initial["inputs"]=={k:v for k,v in spec["inputs"].items()
            if not k.startswith(("ink.","dish_crystal_dumplings.","flour.ink."))},"Raw source revision")
    job=ROOT/"Work/BookCook-01a2cd38"/batch
    require(job.resolve()==job,job)
    job.mkdir(parents=True,exist_ok=False)
    for sub in ("Inputs","Export","Textures","tmp","profile","Foundation"):
        (job/sub).mkdir()
    report=dict(id=ID,stage=stage,inputs=prepare(job,stage,spec),
                at=datetime.datetime.now().astimezone().isoformat(),path=job.as_posix(),
                accepted=spec,recipe={f:sha(job/f) for f in ("scene.py","worker.py","textures.py")},
                tools={f:sha(HERE/f) for f in ("rebuild.py","worker.py","compare.py","release.json","inputs.json")})
    report["steps"]=produce(job,stage)
    write(job/"run.json",report)
    from compare import verify
    verify(job)


if __name__=="__main__":
    sys.path.insert(0,str(HERE))
    run(*sys.argv[1:])
