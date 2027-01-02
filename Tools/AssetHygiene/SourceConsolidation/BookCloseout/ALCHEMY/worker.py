"""Isolated book production only, invoked from rebuild.py."""
from __future__ import annotations
import ast
import json
import math
import os
from pathlib import Path
import sys
from collections import deque
from urllib.parse import quote, unquote, urlsplit

HERE = Path.cwd().resolve()
if HERE.parent.name!='BookAlch-01a2cd38' or HERE != Path(__file__).resolve().parent:
    raise RuntimeError('Run from rebuild.py')
SOURCE = HERE / 'inputs'
TEX_DIR = HERE / 'Textures'
mode = sys.argv[-1]
roots = [Path(sys.base_prefix).resolve(), Path(sys.executable).resolve().parent]
reads, writes, rejects = set(), set(), []
requests = []

def check(ok, message):
    if not ok:
        raise RuntimeError(message)

def audit(event,args):
    if event=='socket.connect' and mode=='plates' and args[1][0] in ('127.0.0.1','::1'):
        return # Windows asyncio socketpair for Playwright's pipe
    if event in ('socket.connect','os.system'):
        rejects.append(event)
        raise PermissionError(event)
    if event=='subprocess.Popen':
        import shlex
        driver=Path(args[0] or shlex.split(args[1],posix=False)[0].strip('"')).resolve()
        check(mode=='plates' and driver.name.lower()=='node.exe' and driver.is_relative_to(pwlib),driver)
    if event!='open' or not args or isinstance(args[0],int):
        return
    p=Path(os.fsdecode(args[0])).resolve()
    writable=bool(args[2] & (os.O_CREAT|os.O_WRONLY|os.O_RDWR|os.O_APPEND|os.O_TRUNC))
    if p.is_relative_to(HERE):
        (writes if writable else reads).add(p.relative_to(HERE).as_posix())
        if not writable or not p.is_relative_to(SOURCE):
            return
    if not writable and any(p.is_relative_to(r) for r in roots):
        return
    rejects.append(p.as_posix())
    raise PermissionError(p)

def install(file, functions, variables=(), cut=None, render=False):
    path=SOURCE/file
    text=path.read_text(encoding='utf-8-sig')
    if cut:
        text=text[:text.index(cut)]
    if render:
        # Normal studio plates only. The local page renderer may open no external resources.
        text=text.replace('headless=True)', 'headless=True, args=["--disable-background-networking","--no-first-run"])')
        text=text.replace('pg = ctx_p.new_page()', 'restrict(ctx_p)\n        pg = ctx_p.new_page()')
        text=text.replace('page = ctx.new_page()', 'restrict(ctx)\n            page = ctx.new_page()')
    tree=ast.parse(text,filename=str(path))
    tree.body=[x for x in tree.body if (isinstance(x,ast.FunctionDef) and x.name in functions)
                or (isinstance(x,ast.Assign) and getattr(x.targets[0],'id',None) in variables)]
    check(len(tree.body)==len(functions)+len(variables),[file, len(tree.body)])
    exec(compile(tree,str(path),'exec'),globals())

def restrict(context):
    context.set_offline(True)
    def local(route):
        u=urlsplit(route.request.url)
        path=Path(unquote(u.path.lstrip('/'))).resolve()
        if u.scheme!='file' or u.netloc or not path.is_relative_to(HERE):
            rejects.append(route.request.url)
            route.abort()
            return
        requests.append(path.relative_to(HERE).as_posix())
        route.continue_()
    context.route('**/*',local)

def trace(data):
    data.update(reads=sorted(reads), writes=sorted(writes), rejected=rejects, pageResources=sorted(set(requests)))
    (HERE/(mode+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    check(not rejects,rejects)

if mode=='plates':
    import numpy as np
    import cv2
    from PIL import Image,ImageDraw,ImageFilter,ImageFont
    import playwright
    from playwright.sync_api import sync_playwright
    pwlib=Path(playwright.__file__).resolve().parent
    roots.extend([pwlib,pwlib.parent/'pyee',pwlib.parent/'greenlet'])
    cv2.setNumThreads(2)
    sys.addaudithook(audit)
    sys.path.insert(0,str(SOURCE))
    import alchemy_ornaments as orn
    RAW_DIR=SOURCE/'RawIllustrations'
    SRC_DIR=SOURCE
    ICONS_DIR=SOURCE/'Icons'
    VELLUM_PNG=SOURCE/'Vellum.png'
    FONT_REG=SOURCE/'LXGWWenKai-Regular.ttf'
    FONT_MED=SOURCE/'LXGWWenKai-Medium.ttf'
    TMP_HTML=HERE/'markup'
    TMP_HTML.mkdir()
    REV_DIR=HERE/'tmp'
    EDGE_EXE=Path(r'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    install('author_alchemy_cover_preview.py',['run_textures'],['COVER_UV'])
    install('author_alchemy_manual_assets.py',['file_url','extract_etching_rgba','build_etchings','build_potion_plates','build_paper_and_decor_plates'],['POTION_IDS'],render=True)
    WORK_DIR=SOURCE/'SpringIrisEtching'
    install('author_calming_manual_plates.py',['smoothstep','compose_plates'],['PASS_COLOR','PASS_SHADE','PASS_NORMAL','PASS_DEPTH','OUT_IRIS','OUT_POTION'],cut='    # 3. Side-by-Side')
    check(PASS_DEPTH.is_relative_to(SOURCE) and PASS_DEPTH.is_file(),PASS_DEPTH)
    # Native image/font loaders bypass the Python open hook. Record their fixed, staged inputs.
    reads.update(p.relative_to(HERE).as_posix() for p in (PASS_DEPTH,FONT_REG,FONT_MED))
    print('paper+vectors',flush=True)
    build_paper_and_decor_plates()
    print('binding',flush=True)
    run_textures(RAW_DIR/'cover_emblem.jpg')
    print('etchings',flush=True)
    build_etchings()
    build_potion_plates()
    compose_plates()
    trace(dict(numpy=np.__version__,opencv=cv2.__version__,pillow=Image.__version__))
elif mode=='model':
    import bmesh,bpy
    from mathutils import Euler,Vector
    roots.append(Path(bpy.app.binary_path).parent)
    check(bpy.app.background,'Background required')
    sys.addaudithook(audit)
    install('author_alchemy_manual_meshes.py',['audit_mesh','export_one'])
    source=SOURCE/'AlchemyManualV2_Master.blend'
    reads.add(source.relative_to(HERE).as_posix())
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    check(not bpy.data.libraries,'External scene links')
    images={}
    detached=[]
    for im in list(bpy.data.images):
        if im.source=='FILE':
            images[im.name]=dict(file=Path(im.filepath).name,packed=bool(im.packed_file),users=im.users)
            if not im.packed_file:
                print('LINK',im.name,im.users,im.filepath,flush=True)
                # Discard unused inherited texture datablocks in memory only.
                check(im.users==0 and im.name.startswith('T_SpellbookPages_'), im.name)
                detached.append(im.name)
                bpy.data.images.remove(im,do_unlink=False)
    check(len(detached)==4,detached)
    check(all(im.packed_file for im in bpy.data.images if im.source=='FILE'),'External images')
    profiles={}
    for part in ('Closed','Binding','Bookmarks'):
        name='SM_AlchemyManualV2_'+part
        ob=bpy.data.objects[name]
        profiles[name]=audit_mesh(ob)
        export_one(ob,HERE/'Export'/(name+'.fbx'))
    trace(dict(blender=bpy.app.version_string,master=source.name,meshes=profiles,images=images,detached=detached,scale=bpy.context.scene.unit_settings.scale_length))
else:
    raise ValueError(mode)
