"""Read the UE 5.8 Win64 plain IoStore v8 directory, not just Stage's manifest."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
from struct import unpack_from

END = 0xffffffff


def require(ok, message):
    if not ok:
        raise ValueError(message)


def entries(toc):
    data = toc.read_bytes()
    def word(pos):
        return unpack_from('<I', data, pos)[0]
    require(data[:16] == b'-==--==--==--==-' and data[16] == 8, f'Unsupported IoStore header: {toc}')
    header, count, blocks, block_entry, methods, method_size, unit, dir_bytes, parts = unpack_from('<9I',data,20)
    if not dir_bytes:
        return
    require(header == 144 and block_entry == 12 and parts == 1 and not (data[80] & 6),
            f'Expected plain single-part Win64 QA data: {toc}')
    ucas = toc.with_suffix('.ucas')
    data_size = ucas.stat().st_size
    offsets = header + 12*count
    blocks_at = offsets + 10*count + 4*(word(84)+word(96))
    pos = blocks_at + blocks*block_entry + methods*method_size
    end = pos+dir_bytes
    require(unit > 0 and end <= len(data), f'Truncated directory: {toc}')

    def number():
        nonlocal pos
        require(pos+4<=end, 'Missing directory field')
        n=unpack_from('<i',data,pos)[0]
        pos+=4
        return n

    def string():
        nonlocal pos
        n=number()
        width=abs(n)*(2 if n<0 else 1)
        require(pos+width<=end, f'Bad directory name in {toc.name}')
        pos+=width
        return data[pos-width:pos].decode('utf-16le' if n<0 else 'utf8').rstrip('\0')

    def table(columns):
        nonlocal pos
        n=number()
        require(0<=n and pos+4*n*columns<=end, 'Invalid index array')
        rows=[unpack_from('<'+str(columns)+'I',data,pos+4*i*columns) for i in range(n)]
        pos+=4*n*columns
        return rows

    mount = string().replace('\\','/')
    dirs = table(4)
    files = table(3)
    string_count=number()
    names=[string() for _ in range(string_count)]
    require(pos==end, 'Unexpected directory trailer: '+toc.name)
    seen=set()
    items=set()
    todo=[(0,mount)] if dirs else []
    while todo:
        i,prefix=todo.pop()
        require(i < len(dirs) and i not in seen,'Invalid directory tree')
        seen.add(i)
        name,child,sibling,first=dirs[i]
        if sibling!=END: todo.append((sibling,prefix))
        if name!=END: prefix+=names[name]+'/'
        if child!=END: todo.append((child,prefix))
        while first!=END:
            require(first < len(files) and first not in items,'Invalid file table')
            items.add(first)
            name,first,chunk=files[first]
            path=prefix+names[name]
            require(chunk<count, 'Invalid chunk: '+path)
            if not path.lower().startswith('../../../fpsgame/content/'):continue
            if not path.lower().endswith(('.uasset','.umap')):continue
            package='/Game/'+path[len('../../../FPSGAME/Content/'):]
            entry=offsets+chunk*10
            start=int.from_bytes(data[entry:entry+5],'big')
            size=int.from_bytes(data[entry+5:entry+10],'big')
            kind=data[header+chunk*12+11]
            if kind!=1:continue  # bulk/optional data is not a package export
            require(size>0 and start+size<=blocks*unit,'Invalid export size: '+path)
            for idx in range(start//unit,(start+size-1)//unit+1):
                at=blocks_at+idx*block_entry
                off=int.from_bytes(data[at:at+5],'little')
                length=int.from_bytes(data[at+5:at+8],'little')
                require(length>0 and off+length<=data_size,'Missing payload range: '+path)
            yield package, size
    require(len(items)==len(files),'Unreachable directory entries: '+toc.name)


def check(release, report, inputs=None, prefix=''):
    evidence=release/'Evidence'
    native=inputs or evidence/'map-inputs.txt'
    lines=native.read_text(encoding='utf-8-sig').splitlines()
    required={s[1:]+('.umap' if s[0]=='@' else '.uasset') for s in lines if s.startswith(('@','+'))}
    require(any(p.endswith('.umap') for p in required) and any(p.endswith('.uasset') for p in required),
            'No current runtime maps or dependencies in native receipt')
    catalog={}
    tocs=sorted((release/'Windows/FPSGAME/Content/Paks').glob('*.utoc'))
    for toc in tocs:
        for key,size in entries(toc):
            catalog.setdefault(key.casefold(),[]).append((toc.name,size))
    # Named map checks above require .umap specifically. Other required
    # packages are allowed either an asset or a world export.
    pins={s[1:] for s in (evidence/'plan.txt').read_text(encoding='utf-8-sig').splitlines() if s.startswith('+')}
    runtime={s.strip() for s in (Path(__file__).resolve().parents[4]/'Config/Packaging/RequiredRuntimePackages.txt').read_text(encoding='utf-8-sig').splitlines()
             if s.strip() and not s.strip().startswith('#')}
    available={p.rsplit('.',1)[0] for p in catalog}
    missing_pins=sorted(p for p in pins|runtime if p.casefold() not in available)
    rows=[]
    missing=[]
    for name in sorted(required):
        hits=catalog.get(name.casefold(),[])
        if not hits:missing.append(name)
        rows.append((name,' | '.join(x for x,_ in hits),sum(n for _,n in hits)))
    report.mkdir(parents=True,exist_ok=True)
    with (report/(prefix+'containers.csv')).open('x',encoding='utf-8-sig',newline='') as out:
        csv.writer(out).writerows([('package','index','uncompressed_export_bytes'),*rows])
    maps={p:toc for p,toc,_ in rows if p.endswith('.umap')}
    info=dict(scope=lines[0],indexes=len(tocs),exports=len(catalog),maps=maps,
              dependencies=len(required)-len(maps),missing=missing,
              pins=len(pins),runtimePackages=len(runtime),missingPins=missing_pins)
    # Keep historical releases readable. New full builds carry the resolved
    # widget bindings in inputs.json and sign this result with map coverage.
    source=evidence/'inputs.json'
    if source.is_file():
        inputs=json.loads(source.read_text(encoding='utf-8-sig'))
        spec=inputs.get('villageUI')
        if spec is not None:
            from village_icon_check import verify as verify_village
            info['villageUI']=verify_village(release,spec,catalog)
        if 'interfaceArt' in inputs:
            from interface_art import verify as verify_interface
            info['interfaceArt']=verify_interface(release,inputs['interfaceArt'],catalog)
    with (report/(prefix+'containers.json')).open('x',encoding='utf8') as out:
        json.dump(info,out,indent=2)
    print('Indexes',len(tocs),'maps',len(maps),'resources',info['dependencies'],'missing',len(missing))
    if missing: raise ValueError('Missing exports: '+str(missing[:8]))
    if not pins or not runtime or missing_pins:raise ValueError('Missing release pins: '+str(missing_pins[:8]))
    return available


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--release',type=Path,required=True)
    ap.add_argument('--report',type=Path,required=True)
    ap.add_argument('--inputs',type=Path)
    args=ap.parse_args()
    check(args.release,args.report,args.inputs)
