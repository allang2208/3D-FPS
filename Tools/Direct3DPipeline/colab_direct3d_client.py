"""FPSGAME image-to-mesh client. Reuse the installed Drive CLI and the project's deploy workflow."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

import httpx
from protocol import (BRIDGE, ENGINE, ARTIFACTS, MAX_ARTIFACT, VIEWS, digest, filename, job_id,
                      make_job, write_json)

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"MotionPipeline"))
import colab_motion_client as bridge

bridge.WORKER_PROFILES["direct3d"]={
    "drive_root":BRIDGE,"cache_file":"colab_direct3d.json","notebook":HERE/"colab_direct3d_worker.ipynb",
    "shortcut_name":"FPSGAME Colab 图生3D工坊.url","url_env":"COLAB_DIRECT3D_URL",
    "token_env":"COLAB_DIRECT3D_TOKEN","hint":"Open the Direct3D notebook and run all cells.",
}
bridge.set_worker_profile("direct3d")


def report(data):
    print(json.dumps(data,indent=2,ensure_ascii=False),flush=True)


def folder(parent,name,proxy):
    id_=bridge.gdrive_find_folder(name,parent_id=parent,proxy=proxy)
    if not id_:
        raise RuntimeError(f"Drive folder unavailable: {name}")
    return id_


def get_file(id_,dst,proxy):
    bridge.run_gdrive(["readonly","download",id_,"--out",str(dst)],proxy=proxy)


def live(proxy):
    try:
        cache=bridge.gdrive_sync_session(proxy)
    except Exception:
        cache=bridge.load_local_cache()
    session=cache.get("session",{})
    if session.get("engine")!=ENGINE:
        session={}
    age=None
    if session.get("updated_at"):
        age=round((datetime.now(timezone.utc)-datetime.fromisoformat(session["updated_at"])).total_seconds())
    url=session.get("tunnel_url","")
    if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com",url) or not cache.get("token"):
        url=""
    online=age is not None and -30<=age<100 and session.get("status") in ("online","busy")
    return cache,session,age,url if online else "",online


class Sender:
    def __init__(self,args):
        self.args=args
        self.proxy=bridge.detect_proxy(args.proxy)
        cache,self.session,self.age,url,self.online=live(self.proxy)
        self.root=cache.get("drive_root_id")
        self.notebook=cache.get("colab_url")
        self.http=None
        if url and not getattr(args,"drive",False):
            self.http=httpx.Client(base_url=url,headers={"Authorization":"Bearer "+cache["token"]},
                                   timeout=90,proxy=self.proxy,follow_redirects=False)
        self.outbox=None
        self.result_id=None

    def folder(self,name):
        if not self.root:
            self.root=folder(None,BRIDGE,self.proxy)
        return folder(self.root,name,self.proxy)

    def health(self):
        state=self.session
        if self.http:
            try:
                state=self.http.get("/health").raise_for_status().json()
            except httpx.HTTPError:
                self.http=None
        report({"engine":ENGINE,"online":self.online,"status":state.get("status","not_started"),
                "worker":state.get("worker","legacy"),"extra_views":state.get("extra_views",[]),
                "heartbeat_age_s":self.age,"gpu":state.get("gpu"),"resolution":state.get("default_resolution"),
                "stage":state.get("stage"),"channel":"https" if self.http else "drive",
                "colab_url":self.notebook})

    def submit(self):
        args=self.args
        if not self.online and not args.queue:
            raise RuntimeError("工坊还未在线。请先运行 Colab，或使用 --queue 将任务留在 Drive。")
        views={k:getattr(args,k) for k in VIEWS if getattr(args,k)}
        if views and not set(views).issubset(self.session.get("extra_views",[])):
            if not args.queue:
                raise RuntimeError("运行中的旧工坊无法处理多视图。请停止第 4 步，刷新后全部运行 R3。")
            self.http=None
        inputs=dict(image=args.image,mesh=args.mesh,**views)
        job=make_job(args.image,args.mesh,views=views,resolution=args.resolution,seed=args.seed,steps=args.steps,
                     target_faces=args.faces,max_tokens=args.max_tokens,background=args.background)
        jid=job["job_id"]
        print("job_id =",jid,flush=True)
        if self.http:
            try:
                with ExitStack() as handles:
                    uploads={n:(filename(job,n),handles.enter_context(p.open("rb")),"application/octet-stream")
                             for n,p in inputs.items() if p}
                    reply=self.http.post("/v1/jobs",data={"request_json":json.dumps(job)},files=uploads)
                    if reply.raise_for_status().json().get("job_id")==jid:
                        return jid
            except (httpx.HTTPError,ValueError):
                print("HTTPS 暂不可用，使用同一任务编号转交 Drive。",flush=True)
            self.http=None
        inbox=self.folder("inbox")
        refs=self.folder("refs")
        def upload(path,parent):
            if not bridge.gdrive_find_child(parent,path.name,proxy=self.proxy):
                bridge.run_gdrive(["mutate","upload",str(path),"--parent",parent],proxy=self.proxy)
        with tempfile.TemporaryDirectory() as td:
            for key,path in inputs.items():
                if path:
                    target=Path(td)/filename(job,key)
                    shutil.copyfile(path,target)
                    upload(target,refs)
            request=Path(td)/(jid+".json")
            write_json(request,job)
            upload(request,inbox)
        return jid

    def result_folder(self,jid):
        self.outbox=self.outbox or self.folder("outbox")
        self.result_id=self.result_id or bridge.gdrive_find_folder(jid,parent_id=self.outbox,proxy=self.proxy)
        return self.result_id

    def read_state(self,jid):
        if self.http:
            try:
                obj=self.http.get(f"/v1/jobs/{jid}").raise_for_status().json()
                if obj.get("status")!="queued":
                    return obj
            except (httpx.HTTPError,ValueError):
                self.http=None
        root=self.result_folder(jid)
        info=bridge.gdrive_find_child(root,"job.json",proxy=self.proxy) if root else None
        if not info:
            return {"status":"queued"}
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"job.json"
            get_file(info["id"],path,self.proxy)
            return json.loads(path.read_text(encoding="utf-8"))

    def receive(self,jid,meta):
        if meta.get("job_id")!=jid or meta.get("engine")!=ENGINE:
            raise ValueError("回执与请求不匹配")
        if jid.startswith("mv_"):
            expected=["front",*(n for n in VIEWS if meta["request"].get(n))]
            if len(expected)<2 or meta.get("views")!=expected:
                raise ValueError("多视图回执缺少请求中的视角，拒绝按多视图接收。")
        output=self.args.out.resolve()/jid
        output.mkdir(parents=True,exist_ok=True)
        files={f["name"]:f for f in meta["files"]}
        if set(files)!=set(ARTIFACTS):
            raise ValueError("回传清单不完整")
        for name,spec in files.items():
            if not 0 < spec["bytes"] <= MAX_ARTIFACT:
                raise ValueError("文件大小超限")
            dest=output/name
            if dest.exists():
                if digest(dest)==spec["sha256"]:
                    continue
                raise FileExistsError(f"已有不同内容，保留原件：{dest}")
            with tempfile.TemporaryDirectory(dir=output) as td:
                part=Path(td)/name
                if self.http:
                    try:
                        with self.http.stream("GET",f"/v1/jobs/{jid}/files/{name}") as r:
                            r.raise_for_status()
                            with part.open("wb") as out:
                                for chunk in r.iter_bytes():
                                    if out.tell()+len(chunk)>spec["bytes"]:
                                        raise ValueError("传输大小超限")
                                    out.write(chunk)
                    except httpx.HTTPError:
                        self.http=None
                if not part.exists() or digest(part)!=spec["sha256"]:
                    folder_id=self.result_folder(jid)
                    ref=bridge.gdrive_find_child(folder_id,name,proxy=self.proxy) if folder_id else None
                    if not ref:
                        return False
                    part=Path(td)/("drive_"+name)
                    get_file(ref["id"],part,self.proxy)
                if part.stat().st_size!=spec["bytes"] or digest(part)!=spec["sha256"]:
                    raise ValueError("文件校验不一致，请稍后用 fetch 重取")
                part.replace(dest)
        write_json(output/"job.json",meta)
        report({"folder":str(output),"mesh":str(output/"shape.glb"),"triangles":meta["triangles"],
                "resolution":meta["resolution"],"views":meta.get("views",["front"]),"elapsed":meta["elapsed"]})
        return True

    def wait(self,jid):
        deadline=time.monotonic()+self.args.timeout
        previous=None
        while time.monotonic()<deadline:
            try:
                data=self.read_state(jid)
                if data["status"]=="succeeded" and self.receive(jid,data):
                    return
            except RuntimeError as exc:
                detail=str(exc).lower()
                if not any(code in detail for code in ("rate_limit_exceeded","ratelimitexceeded","429")):
                    raise
                print(jid,"Drive 限流，稍后按同一编号继续接收。",flush=True)
                time.sleep(35)
                continue
            stage=data.get("stage",data["status"])
            if previous!=stage:
                print(jid,stage,flush=True)
                previous=stage
            if data["status"]=="failed":
                raise RuntimeError("工坊任务失败："+str(data.get("error","查看 Drive 中的 job.json")))
            time.sleep(4 if self.http else 25)
        raise RuntimeError("等待超时，可用 fetch "+jid+" 继续接收，勿重复提交。")


def main():
    p=argparse.ArgumentParser(description=ENGINE)
    p.add_argument("--proxy")
    sub=p.add_subparsers(dest="cmd",required=True)
    dep=sub.add_parser("deploy-notebook")
    dep.add_argument("--desktop-shortcut",action="store_true")
    dep.add_argument("--shortcut-path")
    dep.set_defaults(notebook=None)
    for name in ("health","sync-session"):
        sub.add_parser(name)
    gen=sub.add_parser("generate")
    gen.add_argument("--image","--front",type=Path,required=True,help="单图或多视图中的正面")
    for view in VIEWS:
        gen.add_argument("--"+view,type=Path,help="附加参考图，按扩展相机方向传入")
    gen.add_argument("--mesh",type=Path)
    gen.add_argument("--resolution",type=int,choices=[0,512,1024,1536],default=0)
    gen.add_argument("--steps",type=int,default=15)
    gen.add_argument("--seed",type=int,default=2026)
    gen.add_argument("--faces",type=int,default=500000)
    gen.add_argument("--max-tokens",type=int,default=180000)
    gen.add_argument("--background",choices=["auto","alpha","keep"],default="auto")
    gen.add_argument("--queue",action="store_true",help="只提交，不等待。允许工坊离线时排队。")
    fetch=sub.add_parser("fetch")
    fetch.add_argument("job",type=job_id)
    for parser in (gen,fetch):
        parser.add_argument("--out",type=Path,default=HERE.parents[1]/"Work"/"Direct3D"/"Received")
        parser.add_argument("--timeout",type=int,default=3600)
        parser.add_argument("--drive",action="store_true")
    args=p.parse_args()
    if args.cmd=="deploy-notebook":
        bridge.cmd_deploy_notebook(args)
        return
    sender=Sender(args)
    if args.cmd in ("sync-session","health"):
        sender.health()
        return
    if args.cmd=="generate":
        jid=sender.submit()
        if args.queue:
            return
    else:
        jid=args.job
    sender.wait(jid)


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        # Never echo Drive authentication diagnostics, tunnel URLs or bearer tokens.
        error=str(exc)
        if any(t in error.lower() for t in ("http","token","gdrive ","bearer","oauth")):
            error="Drive 或 HTTPS 请求未完成，请确认 Google Drive 登录与本机网络。"
        raise SystemExit(error) from None
