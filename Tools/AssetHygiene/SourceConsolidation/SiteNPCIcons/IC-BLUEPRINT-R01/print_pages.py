"""Offline print engine for the registered 15 folio volumes, plus two contact sheets."""
import json,sys,os,hashlib,re
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import unquote,urlparse
from PIL import Image
root=Path(__file__).resolve().parent
def need(v,p):
    if not v:raise ValueError(str(p))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def local(p,h):
    f=root/p
    need(f.is_relative_to(root) and f.resolve()==f and f.is_file() and digest(f)==h,p)
    return f
def produce():
    spec=json.loads((root/'plan.json').read_bytes());log=[]
    localset=set();auth={}
    for url,row in spec['references'].items():
        p=local(row['file'],row['sha256'])
        auth[url]=p.as_uri()
        localset.add(p.resolve())
    used=set()
    def route(r):
        u=r.request.url
        if u.startswith('data:'):return r.continue_()
        p=Path(unquote(urlparse(u).path).lstrip('/')).resolve()
        if p in localset:
            used.add(p.relative_to(root).as_posix())
            return r.continue_()
        raise ValueError(u)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('FPS_EDGE','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'),headless=True,args=['--disable-gpu','--disable-background-networking','--no-first-run','--disable-extensions','--disable-component-update'])
        for series,group in spec['groups'].items():
            staged=root/'Products'/series;staged.mkdir(parents=True,exist_ok=True)
            text=local(group['file'],group['sha256']).read_text(encoding='utf-8')
            for url,img in auth.items():text=text.replace(url,img)
            need('http://' not in text.replace('http://www.w3.org/2000/svg','').replace('http://www.w3.org/1999/xlink','') and '<script' not in text.lower(),series)
            out=staged/(series+'.html')
            if not out.exists():out.write_text(text,encoding='utf8')
            need(out.read_text(encoding='utf8')==text,series)
            localset.add(out)
            isgrid=series.endswith('Icons')
            width,height=group['size'] if isgrid else (2048,1536)
            page=browser.new_page(viewport=dict(width=width,height=height),device_scale_factor=1 if isgrid else 1.5,service_workers='block')
            page.route('**/*',route)
            page.goto(out.as_uri(),wait_until='load')
            page.evaluate("async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,x=>x.decode()))}")
            pages=page.locator('.spread')
            need((isgrid and len(group['plates'])==1) or pages.count()==len(group['plates']),series)
            for i,v in enumerate(group['plates']):
                target=staged/(v['name']+'.png')
                if not target.exists():
                    if isgrid:page.screenshot(path=str(target),omit_background=True)
                    else:pages.nth(i).screenshot(path=str(target),timeout=90000)
                with Image.open(target) as im:
                    need(list(im.size)==group['size'],target)
                    d=hashlib.sha256(im.convert('RGBA').tobytes()).hexdigest()
                log.append(dict(series=series,name=v['name'],file=target.relative_to(root).as_posix(),sha256=digest(target),pixels=d,source=group['file']))
            print('Printed',series,len(group['plates']),flush=True)
            page.close()
        browser.close()
    (root/'Result.json').write_text(json.dumps(dict(products=log,reads=sorted(used)),ensure_ascii=False,indent=1),encoding='utf8')
if __name__=='__main__':produce()
