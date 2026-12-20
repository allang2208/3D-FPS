"""Publish only T8-owned packages and atomically merge T8 keys into the current catalog."""
from pathlib import Path
import os,json,hashlib,shutil,sys
stage=Path(os.environ['T8_HOST']);job=stage.parent
folder=Path('Content/Dungeons/HedgeMaze/CanopyRestR2')
cold=json.loads((stage/'readback.json').read_text())
if not cold['SM_CR2_Rest']['nanite'] or cold['SM_CR2_Rest']['convex']<3:raise RuntimeError('incomplete hero')
oak=cold['SM_CR2_Oak']
if len(oak['levels'])!=4 or min(oak['uvs'])<4 or len(oak['materials'])!=2:raise RuntimeError('oak LOD material or UV binding')
cat=Path('Content/ColdSteelData/hedgemaze_catalog.json')
raw=cat.read_bytes()
doc=json.loads(raw)
s=raw.decode('utf8')
nl='\r\n' if '\r\n' in s else '\n'
s=s.replace('\r\n','\n')
roots='/Game/Dungeons/HedgeMaze/CanopyRestR2/SM_CR2_'
def insert_at(key,block):
    global s
    if s.count(key)!=1:raise RuntimeError('catalog format changed: '+key)
    s=s.replace(key,block+key)
if not any(row['code']=='T8' for row in doc['theme_rooms']):
    insert_at('\n  ],\n  "leaf_litter":',''',
    {
      "code": "T8",
      "id": "HM_Theme_CanopyRest",
      "display_name": "沉眠之庭",
      "cells": [10, 8],
      "centerpiece": "canopy_rest",
      "accent_color": [0.51, 0.20, 0.16]
    }'''.replace(', \n',',\n'))
if '"HISM_CanopyBed":' not in s:
    insert_at('      "HISM_CloisterFont":','      "HISM_CanopyBed": {"feet": [[0, -11, 275, 130]], "round": false, "fill": 0.82},\n')
for key,suf in [('bed','Rest'),('leaves','Oak'),('verge','Coping')]:
    nm='rest8_'+key
    if nm in doc['meshes']:
        if doc['meshes'][nm]!=roots+suf:raise RuntimeError('other owner '+nm)
    else:insert_at('    "raven7_bedding":','    "'+nm+'": "'+roots+suf+'",\n')
new=s.replace('\n',nl).encode('utf8')
entries=[i for i in json.loads(new)['theme_rooms'] if i['code']=='T8']
if len(entries)!=1 or entries[0]['id']!='HM_Theme_CanopyRest':raise RuntimeError('theme conflict')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
manifest=job/'published.json'
old=json.loads(manifest.read_text()) if manifest.exists() else {}
packages={}
for name in ('SM_CR2_Rest','SM_CR2_Oak','SM_CR2_Coping','M_CR2_Rest','M_CR2_Twigs','M_CR2_Leaves','T_CR2_Oak_BC','T_CR2_Oak_N','T_CR2_Rest_BC','T_CR2_Rest_MR','T_CR2_Rest_N'):
    rel=folder/(name+'.uasset')
    shipped=sha(stage/rel);prior=sha(rel)
    if not shipped or prior not in (shipped,old.get(name)):raise RuntimeError('parallel change '+str(rel))
    packages[name]=shipped
folder.mkdir(exist_ok=True,parents=True)
for name,digest in packages.items():
    rel=folder/(name+'.uasset')
    if sha(rel)==digest:continue
    temp=rel.with_suffix('.t8copy')
    if temp.exists():raise FileExistsError(temp)
    shutil.copy2(stage/rel,temp)
    if sha(temp)!=digest or sha(rel)!=old.get(name):raise RuntimeError('parallel edit')
    os.replace(temp,rel)
manifest.write_text(json.dumps(packages,indent=2))
if new!=raw:
    if cat.read_bytes()!=raw:raise RuntimeError('catalog changed while publishing')
    (job/'catalog_before_merge.json').write_bytes(raw)
    temp=cat.with_suffix('.canopy8')
    with temp.open('xb') as f:f.write(new)
    os.replace(temp,cat)
print('T8 packages',len(packages),'theme',entries[0])
