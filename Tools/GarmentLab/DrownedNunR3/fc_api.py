"""Translate GarmentCode panels into an editable local FashionCraft drafting project."""
import os,sys,json,subprocess
from pathlib import Path
root=Path(os.environ['GARMENTLAB']);out=Path(os.environ['DN_WORK']);dest=out/'Pattern'
source=Path(sys.argv[1]);stage=sys.argv[2]
log=(out/'Logs'/(stage+'.jsonl')).open('w',encoding='utf8')
p=subprocess.Popen([root/'apps/FashionCraft-0.2.9/fashioncraft-cli.exe','mcp','--headless','--documents',str(dest),'--project',str(source),'--sim-seconds','15'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(out/'Logs'/(stage+'.err')).open('w'),text=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW)
serial=0
def request(method,params,notify=False):
    global serial
    msg=dict(jsonrpc='2.0',method=method,params=params)
    if not notify: serial+=1;msg['id']=serial
    print(json.dumps(msg),file=p.stdin,flush=True)
    if notify:return
    while True:
        line=p.stdout.readline()
        if not line:raise RuntimeError('FashionCraft closed; see atelier.err')
        data=json.loads(line);print(line.rstrip(),file=log,flush=True)
        if data.get('id')==serial:break
    if 'error' in data:raise RuntimeError(data['error'])
    result=data['result']
    if result.get('isError'):raise RuntimeError((params.get('name'),result.get('content')))
    return result
def call(tool,**kwargs):
    return request('tools/call',dict(name=tool,arguments=kwargs))
try:
    request('initialize',dict(protocolVersion='2025-03-26',clientInfo=dict(name='FPSGarmentLab',version='3'),capabilities={}))
    request('notifications/initialized',{},True)
    for op in json.loads(Path(sys.argv[3]).read_text('utf8')):
        ret=call(**op)
        print(op['tool'],ret['content'][0]['text'][:320],flush=True)
finally:
    p.stdin.close();p.wait(timeout=25);log.close()
