"""Protocol shared by the Windows submitter and Colab. No paths come from job JSON."""
import hashlib
import json
import re
import time
import uuid
from pathlib import Path

BRIDGE = "FPSGAME_Direct3DBridge"
ENGINE = "direct3d-v3-1.1"
WORKER_VERSION = "R3"
MV_REVISION = "e83a652b2301052b7113f83fd037c57f883fed78"
VIEWS = ("back","left","right","top","bottom")
INPUTS = ("image","mesh",*VIEWS)
FOLDERS = ("inbox","outbox","processed","failed","refs","config")
MAX_IMAGE = 24 * 1024 * 1024
MAX_MESH = 64 * 1024 * 1024
MAX_ARTIFACT = 320 * 1024 * 1024
ARTIFACTS = ("shape.glb", "coarse.glb", "cutout.png")
MESH_EXT = {".obj", ".ply", ".glb"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def new_id(multiview=False):
    # R2 watches mesh_*.json and would silently ignore extra views.
    return ("mv_" if multiview else "mesh_") + time.strftime("%Y%m%d_%H%M%S", time.gmtime()) + "_" + uuid.uuid4().hex[:12]


def job_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:mesh|mv)_\d{8}_\d{6}_[a-f0-9]{12}",value):
        raise ValueError("Invalid job ID")
    return value


def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def validate(job):
    job_id(job["job_id"])
    if job.get("engine") != ENGINE:
        raise ValueError("Wrong worker")
    for name,lo,hi in (("seed",0,2147483647),("target_faces",10000,4000000),
                       ("steps",1,50),("max_tokens",10000,240000)):
        if type(job[name]) is not int or not lo <= job[name] <= hi:
            raise ValueError(f"{name} must be {lo}..{hi}")
    if job["resolution"] not in (0,512,1024,1536) or type(job["resolution"]) is not int:
        raise ValueError("resolution: 0 (auto), 512, 1024 or 1536")
    if job.get("background") not in ("auto","alpha","keep"):
        raise ValueError("background: auto, alpha or keep")
    if job["job_id"].startswith("mv_") != any(job.get(k) is not None for k in VIEWS):
        raise ValueError("多视图任务编号和视角不匹配。")
    for name in INPUTS:
        allowed,limit=(MESH_EXT,MAX_MESH) if name=="mesh" else (IMAGE_EXT,MAX_IMAGE)
        item=job.get(name)
        if name!="image" and item is None:
            continue
        if not item or item["ext"] not in allowed or not re.fullmatch("[a-f0-9]{64}",item["sha256"]):
            raise ValueError(f"Invalid {name}")
        if type(item["bytes"]) is not int or not 0 < item["bytes"] <= limit:
            raise ValueError(f"{name} limit: {limit//1048576} MiB")
    return job


def make_job(image, mesh=None, *, views=None, resolution=0, seed=2026, steps=15,
             max_tokens=180000, target_faces=500000, background="auto"):
    def ref(p):
        return {"ext":p.suffix.lower(),"bytes":p.stat().st_size,"sha256":digest(p)} if p else None
    views=views or {}
    if set(views)-set(VIEWS):
        raise ValueError("视角仅支持 back/left/right/top/bottom，正面使用 image。")
    extras={name:ref(path) for name,path in views.items() if path is not None}
    return validate(dict(job_id=new_id(bool(extras)),engine=ENGINE,image=ref(image),mesh=ref(mesh),**extras,
                         resolution=resolution,seed=seed,steps=steps,max_tokens=max_tokens,
                         target_faces=target_faces,background=background))


def split_upload(images):
    if len(images)==1:
        return images[0],{}
    result={}
    for path in images:
        label=path.stem.lower().rsplit("_",1)[-1]
        if label not in ("front",*VIEWS) or label in result:
            raise ValueError("多视图要求文件名或末尾 _ 后为独立且不重复的 front/back/left/right/top/bottom。")
        result[label]=path
    if "front" not in result:
        raise ValueError("缺少 front 正面图。")
    return result.pop("front"),result


def filename(job, name):
    return job_id(job["job_id"]) + "_" + name + job[name]["ext"]


def write_json(path, data):
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".part")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(path)
