"""Read the actual QA container directory and the generators' runtime catalogs."""
from pathlib import Path
import argparse
import hashlib
import json
import struct

from verify_iostore_maps import check, require

ROOT = Path(__file__).resolve().parents[4]
CATALOGS = ('hedgemaze_catalog.json','hedgemaze_transition_rooms.json',
            'hedgemaze_theme_anchors.json','hedgemaze_furniture_rest.json','mine_cavern_catalog.json')


def facility_catalog(cooked, package):
    # ModuleCatalogJson is an FString on the baked generator, separate from
    # the legacy ModuleAssetPaths soft-reference array used during import.
    data = (cooked/(package.removeprefix('/Game/')+'.uexp')).read_bytes()
    for codec, width, sign in (('utf-16le',2,-1),('utf8',1,1)):
        needle = '{"'.encode(codec)
        pos = data.find(needle,4)
        while pos != -1:
            n = sign*struct.unpack_from('<i',data,pos-4)[0]
            end = pos+width*n
            if n>80 and end<=len(data) and data[end-width:end]==b'\0'*width:
                try:
                    raw = data[pos:end-width].decode(codec)
                    doc = json.loads(raw)
                except (ValueError,UnicodeError):
                    pass
                else:
                    if isinstance(doc,dict) and all(k in doc for k in ('modules','min_rooms','max_rooms','start_position')):
                        require(isinstance(doc['modules'],list) and doc['modules'],'Empty facility catalog')
                        return doc,hashlib.sha256(raw.encode('utf8')).hexdigest()
            pos=data.find(needle,pos+1)
    raise ValueError('No readable runtime module catalog in '+package)


def references(data, field=''):
    if isinstance(data,dict):
        for key,value in data.items(): yield from references(value,key)
    elif isinstance(data,list):
        for value in data: yield from references(value,field)
    elif isinstance(data,str) and data.lower().startswith('/game/'):
        # Only source-directory metadata, never a generic missing-package exception.
        if (field,data) in {('source','/Game/HospitalCorridor'),
                            ('mesh_group','/Game/Dungeons/MedicalExecutiveOffice20261010')}:
            return
        yield data.split('.',1)[0].lower()


def verify(release,cooked,report=None):
    evidence=report or release/'Evidence'
    exports=check(release,evidence,prefix='world-')
    native=json.loads((evidence/'world-containers.json').read_text(encoding='utf-8'))
    policy=json.loads((ROOT/'Config/Packaging/RuntimeMaps.json').read_text(encoding='utf-8-sig'))
    worlds=policy['worlds']
    require(set(native['maps'])=={p+'.umap' for p in worlds.values()},'World receipt disagrees with registered maps')
    doc,stamp=facility_catalog(cooked,worlds['facility'])
    manifest=(release/'Windows/Manifest_UFSFiles_Win64.txt').read_text(encoding='utf-8-sig').lower()
    pak=(release/'Windows/FPSGAME/Content/Paks/pakchunk1-Windows.pak').read_bytes().lower()
    sources={'facility':doc}
    for name in CATALOGS:
        label=name.lower().encode('ascii')
        require('fpsgame/content/coldsteeldata/'+name+'\t' in manifest and
                struct.pack('<I',len(label))+label in pak, 'Missing catalog in data pak: '+name)
        sources[name]=json.loads((ROOT/'Content/ColdSteelData'/name).read_text(encoding='utf-8-sig'))
    summary={'facilityModules':len(doc['modules']),'facilityCatalogSHA256':stamp,'catalogs':{}}
    missing=set()
    for title,data in sources.items():
        used=set(references(data))
        absent=used-exports
        missing.update(absent)
        summary['catalogs'][title]={'packages':len(used),'missing':sorted(absent)}
        print(f'QA catalog {title}: {len(used)} paths, {len(absent)} unavailable')
    with (evidence/'world-catalogs.json').open('x',encoding='utf-8') as out:
        json.dump(summary,out,indent=2)
    require(not missing,'Unresolved runtime dungeon packages: '+str(sorted(missing)[:12]))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--release',required=True,type=Path)
    p.add_argument('--cooked',required=True,type=Path)
    p.add_argument('--report',type=Path,help='Offline review folder for an existing release')
    a=p.parse_args()
    verify(a.release,a.cooked,a.report)
