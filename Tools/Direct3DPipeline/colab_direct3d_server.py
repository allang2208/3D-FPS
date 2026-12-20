"""Single-GPU private Direct3D session. Drive is the durable queue and result store."""
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from bootstrap import HOME, CODE, MODELS
from protocol import (ENGINE, FOLDERS, ARTIFACTS, INPUTS, VIEWS, WORKER_VERSION, MV_REVISION, validate, job_id, filename,
                      write_json, digest)

ROOT=Path(os.environ["DIRECT3D_ROOT"])
SESSION=ROOT/"session.json"
SID=uuid.uuid4().hex
IDLE=int(os.environ.get("DIRECT3D_IDLE_MIN","45"))*60
PORT=8771
stop=threading.Event()
guard=threading.Lock()
state={"engine":ENGINE,"worker":WORKER_VERSION,"extra_views":VIEWS,
       "session_id":SID,"status":"loading","tunnel_url":"","job_id":None}
TOKEN=""
api_server=None
tunnel=None


def utc():
    return datetime.now(timezone.utc).isoformat()


def heartbeat():
    while not stop.is_set():
        try:
            write_json(SESSION,{**state,"updated_at":utc()})
        except OSError:
            print("Drive 心跳暂不可写，20 秒后重试。",flush=True)
        stop.wait(20)


def verified_copy(src,dst,meta):
    if not src.is_file() or src.stat().st_size!=meta["bytes"]:
        return False
    shutil.copyfile(src,dst)
    return digest(dst)==meta["sha256"]


def api():
    global api_server,tunnel,TOKEN
    from fastapi import FastAPI, Header, HTTPException, Depends, Form, UploadFile, File
    from fastapi.responses import FileResponse
    import uvicorn
    key=ROOT/"config"/"token.txt"
    TOKEN=key.read_text().strip() if key.exists() else ""
    if len(TOKEN)<32:
        TOKEN=secrets.token_urlsafe(40)
        key.write_text(TOKEN)
    def auth(authorization:str=Header(default="")):
        if not secrets.compare_digest(authorization.encode(),("Bearer "+TOKEN).encode()):
            raise HTTPException(401,"authentication required")
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,dependencies=[Depends(auth)])
    @app.get("/health")
    def health():
        return {k:v for k,v in state.items() if k!="tunnel_url"}
    @app.post("/v1/jobs")
    def submit(request_json:str=Form(...),image:UploadFile=File(...),mesh:UploadFile|None=File(None),
               back:UploadFile|None=File(None),left:UploadFile|None=File(None),
               right:UploadFile|None=File(None),top:UploadFile|None=File(None),bottom:UploadFile|None=File(None)):
        try:
            if len(request_json)>4096:
                raise ValueError()
            job=validate(json.loads(request_json))
        except (KeyError,ValueError,TypeError):
            raise HTTPException(400,"invalid task") from None
        jid=job["job_id"]
        with guard:
            if not (ROOT/"outbox"/jid/"job.json").exists() and not (ROOT/"inbox"/(jid+".json")).exists():
                for name,upload in dict(image=image,mesh=mesh,back=back,left=left,right=right,top=top,bottom=bottom).items():
                    if not job.get(name):
                        continue
                    info=job[name]
                    path=ROOT/"refs"/filename(job,name)
                    if upload is None or upload.size!=info["bytes"]:
                        raise HTTPException(400,"missing upload")
                    temp=path.with_suffix(".upload")
                    with temp.open("wb") as f:
                        shutil.copyfileobj(upload.file,f)
                    if digest(temp)!=info["sha256"]:
                        raise HTTPException(400,"inconsistent upload")
                    temp.replace(path)
                write_json(ROOT/"inbox"/(jid+".json"),job)
        return {"job_id":jid}
    @app.get("/v1/jobs/{jid}")
    def status(jid:str):
        path=ROOT/"outbox"/job_id(jid)/"job.json"
        if not path.is_file():
            return {"status":"queued"}
        return json.loads(path.read_text())
    @app.get("/v1/jobs/{jid}/files/{name}")
    def fetch(jid:str,name:str):
        if name not in ARTIFACTS:
            raise HTTPException(404)
        path=HOME/"jobs"/job_id(jid)/name
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)
    api_server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=PORT,log_level="warning",access_log=False))
    threading.Thread(target=api_server.run,daemon=True).start()
    for _ in range(80):
        if api_server.started:
            break
        time.sleep(.1)
    if not api_server.started:
        print("HTTPS 未启动，保留 Drive 队列。",flush=True)
        return
    tunnel=subprocess.Popen([str(HOME/"cloudflared"),"tunnel","--url",f"http://127.0.0.1:{PORT}",
                             "--no-autoupdate"],stderr=subprocess.STDOUT,stdout=subprocess.PIPE,text=True)
    def update():
        for line in tunnel.stdout:
            url=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com\b',line)
            if url:
                state["tunnel_url"]=url.group()
                print("已开启本次会话的认证 HTTPS 通道。",flush=True)
        state["tunnel_url"]=""
    threading.Thread(target=update,daemon=True).start()


def process(path,engine):
    jid=job_id(path.stem)
    out=ROOT/"outbox"/jid
    receipt=out/"job.json"
    out.mkdir(exist_ok=True)
    if receipt.exists():
        old=json.loads(receipt.read_text())
        if old.get("status") in ("failed","succeeded"):
            path.replace(ROOT/("failed" if old["status"]=="failed" else "processed")/path.name)
            return False
    local=HOME/"jobs"/jid
    local.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    meta={"engine":ENGINE,"worker":WORKER_VERSION,"job_id":jid,"started":utc(),"session_id":SID,"gpu":engine.gpu,
          "model_revisions":{k:v[1] for k,v in MODELS.items()},"code":CODE,"status":"running"}
    def progress(stage):
        state.update(status="busy",job_id=jid,stage=stage)
        meta.update(stage=stage,updated_at=utc())
        write_json(receipt,meta)
        print(jid,stage,flush=True)
    try:
        if path.stat().st_size>4096:
            raise ValueError("任务描述过大")
        job=validate(json.loads(path.read_text(encoding="utf-8")))
        if job["job_id"]!=jid:
            raise ValueError("任务编号不匹配")
        meta["request"]=job
        paths={}
        if jid.startswith("mv_"):
            meta["code"]={**CODE,"visualbruno/ComfyUI-Direct3D-V3":MV_REVISION}
        for name in INPUTS:
            if not job.get(name):
                continue
            src=ROOT/"refs"/filename(job,name)
            dest=local/(name+job[name]["ext"])
            if not verified_copy(src,dest,job[name]):
                if time.time()-path.stat().st_mtime < 180:
                    return False  # DriveFS can expose the small request before its attachments.
                raise ValueError("图片或粗模未同步完整，请重新提交。")
            paths[name]=dest
        progress("accepted")
        details=engine.build(job,paths,local,progress)
        artifacts=[]
        for name in ARTIFACTS:
            src=local/name
            temp=out/(name+".part")
            shutil.copyfile(src,temp)
            temp.replace(out/name)
            artifacts.append({"name":name,"bytes":src.stat().st_size,"sha256":digest(src)})
        meta.update(status="succeeded",stage="done",files=artifacts,**details)
    except Exception as exc:
        engine.release()
        reason="显存不足，请降低分辨率或 max_tokens。" if "out of memory" in str(exc).lower() else str(exc)[:400]
        meta.update(status="failed",error=f"{type(exc).__name__}: {reason}")
    meta.update(finished=utc(),elapsed=round(time.monotonic()-start,2))
    write_json(receipt,meta)
    path.replace(ROOT/("processed" if meta["status"]=="succeeded" else "failed")/path.name)
    print(jid,meta["status"],meta.get("error",""),flush=True)
    state.update(status="online",stage="idle",job_id=None)
    return True


def main():
    global api_server
    lock=(HOME/"worker.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    for folder in FOLDERS:
        (ROOT/folder).mkdir(parents=True,exist_ok=True)
    if SESSION.is_file():
        active=json.loads(SESSION.read_text())
        if active.get("status") in ("online","busy","loading") and time.time()-SESSION.stat().st_mtime<75:
            raise RuntimeError("已有 Direct3D 会话。若刚中断，请等 75 秒后再启动。")
    hb=threading.Thread(target=heartbeat,daemon=True)
    hb.start()
    try:
        from engine import Engine
        engine=Engine()
        state.update(gpu=engine.gpu,default_resolution=engine.default_size)
        if os.environ.get("DIRECT3D_PRELOAD")=="1":
            print("预载 Direct3D",engine.default_size,flush=True)
            engine.prepare(engine.default_size)
        if os.environ.get("DIRECT3D_HTTPS")=="1":
            api()
        state.update(status="online",stage="idle")
        print(ENGINE,WORKER_VERSION,engine.gpu,"单图与多视图已就绪。停止单元即可退出。",flush=True)
        last=time.monotonic()
        while time.monotonic()-last<IDLE:
            pending=[p for p in (ROOT/"inbox").glob("*.json") if p.name.startswith(("mesh_","mv_"))]
            for p in sorted(pending,key=lambda p:p.stem.split("_",1)[1]):
                try:
                    if process(p,engine):
                        last=time.monotonic()
                except (OSError,ValueError) as exc:
                    print("Drive 队列暂不可用：",type(exc).__name__,flush=True)
            time.sleep(3)
        print("已达到设定空闲时间，结束工坊任务循环。",flush=True)
    except KeyboardInterrupt:
        print("已停止。",flush=True)
    finally:
        stop.set()
        if api_server:
            api_server.should_exit=True
        if tunnel and tunnel.poll() is None:
            tunnel.terminate()
        hb.join(timeout=3)
        write_json(SESSION,{**state,"status":"offline","tunnel_url":"","updated_at":utc()})


if __name__=="__main__":
    main()
