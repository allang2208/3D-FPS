"""Public free Fab texture sets. Retain provenance, not temporary delivery links."""
from pathlib import Path
import os, requests, zipfile,hashlib,json,shutil
root=Path(os.environ['WG_SOURCE'])/'Fab'
for key,uid in [('RosePlant','d129c083-e257-40e2-964e-97a3cb2f729c'),('RoseFlowers','76883aaa-5ae0-4203-b6df-af338f0c383e')]:
    folder=root/key
    folder.mkdir(parents=True,exist_ok=True)
    url='https://www.fab.com/i/listings/'+uid
    def get(link):
        r=requests.get(link,timeout=35)
        r.raise_for_status()
        return r.json()
    item=get(url)
    formats=get(url+'/asset-formats')
    fmt=next(f for f in formats if f['assetFormatType']['code']=='texture-set')
    entry=next(f for f in fmt['files'] if f['name'].endswith('_2k.zip'))
    zip_path=folder/Path(entry['name']).name
    if not zip_path.exists():
        r=requests.get(url+'/asset-formats/texture-set/files/'+entry['uid']+'/download-info',timeout=25)
        print(key,r.status_code)
        if not r.ok:continue
        delivery=r.json().get('downloadInfo',[])
        if not delivery:continue
        binary=next((f for f in delivery if f.get('type')=='binary'),delivery[0])
        with requests.get(binary['downloadUrl'],stream=True,timeout=90) as data:
            if not data.ok:print('file',data.status_code);continue
            with zip_path.open('wb') as f:shutil.copyfileobj(data.raw,f)
    with zipfile.ZipFile(zip_path) as archive:
        for obj in archive.infolist():
            if not obj.is_dir() and Path(obj.filename).suffix.lower() in ('.png','.jpg','.jpeg','.tga'):
                with archive.open(obj) as src,(folder/Path(obj.filename).name).open('wb') as dst:shutil.copyfileobj(src,dst)
    (folder/'source.json').write_text(json.dumps(dict(title=item['title'],publisher='Quixel Megascans',url='https://www.fab.com/listings/'+uid,source=zip_path.name,sha256=hashlib.sha256(zip_path.read_bytes()).hexdigest(),terms=item.get('licenses',[])),indent=2))
    print([f.name for f in folder.glob('*')])
