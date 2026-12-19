"""Update only the specified rows. Guard hashes, retain pre-change snapshots, preserve new records from other tasks."""
from pathlib import Path
import json,hashlib,re,datetime,os
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
data=project/'Content/ColdSteelData'
receipt=json.loads((job/'ue_import.json').read_text(encoding='utf8'))
if not receipt.get('complete'):raise RuntimeError('Waiting for asset import')
root=job/'BeforeCatalog'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
old='ue_nightjar_n9';pistol='ue_m1911';pit='ue_pit_viper2011'
def digest(x):return hashlib.sha256(x).hexdigest()
def mutate(file,group,change):
    path=data/(file+'.json')
    raw=path.read_bytes();s=raw.decode('utf-8-sig')
    nl='\r\n' if '\r\n' in s else '\n'
    node=json.loads(s);rows=node[group] if group else node
    key=lambda x:x['id']
    d={key(x):x for x in rows} if isinstance(rows,list) else rows
    changes=change(d)
    content={}
    for k,val in changes.items():
        if k in d and d[k]==val:continue
        if k not in d:
            if val is not None:content[k]=val
            continue
        # Match the top-level item, not the identical definition embedded in the object.
        if isinstance(rows,list):
            pat=r'(?m)^    \{\s*"id"\s*:\s*'+re.escape(json.dumps(k))+r'\s*,'
        else:
            pat=r'(?m)^'+('    ' if group else '  ')+re.escape(json.dumps(k))+r'\s*:\s*\{'
        hit=re.search(pat,s)
        if not hit:raise RuntimeError((file,k,'record span'))
        first=s.index('{',hit.start());oldval,end=json.JSONDecoder().raw_decode(s,first)
        if oldval!=d[k]:raise RuntimeError((file,k,'record mismatch'))
        if val is None:
            if s[end:end+1]==',':s=s[:hit.start()]+s[end+1:].lstrip('\r\n')
            else:
                cut=s[:hit.start()].rstrip()
                if not cut.endswith(','):raise ValueError(k)
                s=cut[:-1]+s[end:]
        else:
            indent='    ' if isinstance(rows,list) or group else '  '
            payload=(nl+indent).join(json.dumps(val,ensure_ascii=False,indent=2).splitlines())
            s=s[:first]+payload+s[end:]
    if content:
        if not group or not isinstance(rows,dict):raise RuntimeError('unexpected new records')
        start=re.search(r'(?m)^  "'+group+r'"\s*:\s*(?=\{)',s).end()
        end=json.JSONDecoder().raw_decode(s,start)[1]-1
        pos=len(s[:end].rstrip())
        payload=nl.join('  '+line for line in json.dumps(content,ensure_ascii=False,indent=2).splitlines()[1:-1])
        s=s[:pos]+','+nl+payload+s[pos:]
    json.loads(s)
    payload=(b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'')+s.encode('utf8')
    return path,raw,payload,list(changes)
def items(d):
    m=dict(d[pistol]);m.update(gunsmith_base_mag=7,fire_sound='/Game/Weapons/NightjarN9/R5/Audio/S_N9_Fire.S_N9_Fire',
        icon='Icons/ue_nightjar_n9.png',ue_icon='Icons/ue_nightjar_n9.png')
    return {pistol:m,old:None}
def weapons(d):
    result={}
    for k in (pistol,pit):
        info=d[k];base=dict(info['base'])
        if k==pistol:
            base.update(reload_time=142/60,empty_reload_time=178/60)
        else:
            base.update(reload_time=receipt['clips']['PitViper2011/Single/A_PitViper2011_reload'][1],
                        empty_reload_time=receipt['clips']['PitViper2011/Single/A_PitViper2011_reload_empty'][1])
        result[k]=dict(info,base=base)
    result[old]=None;return result
def assembly(d):
    o=dict(d['assemble_m1911'])
    a=json.loads((job.parent/'Nightjar_Game_20261217/Export/Assembly/parts.json').read_text(encoding='utf8'))
    o.update(body_position=a['body']['target'],body_mesh=a['body']['mesh'],parts=a['parts'])
    return {o['id']:o,'assemble_nightjar_n9':None}
def outfits(d):
    r={}
    for k,v in receipt['profiles'].items():
        if v['mesh']==v['source']:continue
        bind=dict(d[v['source']])
        bind.update(hide_source_materials=v['hide'],native_bare_arms=True)
        r[v['mesh']]=bind
    return r
all_changes=[mutate('items',None,items),mutate('combat-weapon-formulas',None,lambda d:{old:None}),
    mutate('gunsmith','weapons',weapons),mutate('gun-assembly','recipes',assembly),mutate('modular_outfits','profiles',outfits)]
root.mkdir(parents=True,exist_ok=False);record={}
for file,b,nextdata,ids in all_changes:
    if b==nextdata:continue
    (root/file.name).write_bytes(b)
    if file.read_bytes()!=b:raise RuntimeError('concurrent catalog change '+file.name)
    tmp=file.with_name(file.name+'.pistols-'+str(os.getpid())+'.tmp')
    with tmp.open('xb') as fp:fp.write(nextdata)
    os.replace(tmp,file)
    record[file.name]=dict(before=digest(b),after=digest(nextdata),keys=ids)
    (job/'catalog.json').write_text(json.dumps(dict(backup=str(root),records=record),indent=2),encoding='utf8')
    print('Installed',file.name,flush=True)
