"""Read current shipping packages offline and compare the import contract and transfer sources."""
import ast,json,sys,hashlib,re,importlib.util
from pathlib import Path as P
base=P(__file__).resolve().parent
root=base.parents[4]
source=root/'SourceAssets'
cr=source/'WoodworkingCrystalBench'
v6=source/'WoodworkingBenchV6Controls20261013'
content=root/'Content'
live=content/'Building'/v6.name
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(x,why):
    if not x:raise ValueError(why)
def check():
    module=importlib.util.spec_from_file_location('bench_model',base/'rebuild.py')
    model=importlib.util.module_from_spec(module)
    module.loader.exec_module(model)
    contract=json.loads((cr/'export-contract.json').read_bytes())
    receipt=json.loads(model.PERF.read_bytes())
    patch,=[e for e in receipt['sm_screen_sizes']if e['package'].endswith('/SM_WoodworkingBenchBody')]
    need(patch['after_screen_sizes']==[1.,.55,.24] and patch['before_screen_sizes']==[1.,.45,.18],patch)
    start=(cr/'import_bench.py').read_text(encoding='utf-8-sig')
    fn,=[s for s in ast.parse(start).body if isinstance(s,ast.FunctionDef)and s.name=='create_bench']
    body=ast.unparse(fn)
    need("target = spec['screen_sizes']" in body and 'current != target' in body and
         'EDITOR.set_lod_screen_sizes(mesh, target)' in body and 'actual != target' in body and
         body.index('current != target')<body.index('import_asset_tasks') and
         body.index('actual != target')<body.index('save_loaded_asset'), 'import policy')
    need('ue_python_queue.require_ue_ticket' in start,'queue admission')
    launch=(cr/'publish.ps1').read_text(encoding='utf-8-sig')
    need(launch.index('Invoke-QueuedTask.ps1')<launch.index('Start-Process') and
         'contract_sha256' in launch and 'output_sha256' in launch and 'screen_sizes' in launch,'publication gate')
    meta={}
    for key in model.NAMES:
        p=live/(key+'.uasset')
        data=model.asset_metadata(p.read_bytes())
        need(data['lodScreen']==contract[key]['screen_sizes'] and data['location']==[86.5,0.,88.8],data)
        if key.endswith('Body'):
            need(sha(p)==patch['after_files'][0]['after_sha256'] and data['lodScreen']==patch['after_screen_sizes'],'December tuning')
        else:need(data['lodScreen']==[1.,.45,.18],'combined model')
        active=[cr/rel for rel in contract[key]['files']]
        need(len(active)==3 and all(f.is_file()and f.parent==cr/'GameReady'for f in active),key)
        meta[key]=dict(model=sha(p),thresholds=data['lodScreen'],pivot=data['location'],exports={x.name:sha(x)for x in active})
    blade=contract['SM_WoodworkingSawBlade']['files']
    active=[(cr/f).resolve(strict=True)for f in blade]
    need(active==[v6/'GameReady'/f'SM_WoodworkingSawBlade_LOD{i}.fbx'for i in range(3)],'V6 source')
    new=(cr/'author.py').read_text(encoding='utf-8-sig')
    need('WD-SAW-R01' in new and 'copyfile(' not in new and 'GAME.iterdir()' not in new,'output allowlist')
    return dict(id='WD-MODEL-R01',shipped=meta,blade={p.relative_to(root).as_posix():sha(p)for p in active},
                importProgram=sha(cr/'import_bench.py'),publisher=sha(cr/'publish.ps1'),contract=sha(cr/'export-contract.json'),
                correction=dict(source=model.PERF.as_posix(),before=patch['before_screen_sizes'],after=patch['after_screen_sizes']),
                offline=True,engineImport=False)
if __name__=='__main__':print(json.dumps(check(),ensure_ascii=False,indent=2))
