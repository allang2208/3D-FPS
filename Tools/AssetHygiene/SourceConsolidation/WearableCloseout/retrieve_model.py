"""Recover one published editable LOD0 scene by UE package. Never reimport or save a UPackage."""
from argparse import ArgumentParser
from pathlib import Path
import re
from build import root, master, fresh, geometry, source_bytes, need, load, save, sha, digest


def retrieve(package, work_name):
    need(re.fullmatch(r'[A-Za-z0-9_-]{3,60}',work_name),'Use a new Work folder name')
    need(package.startswith('/Game/') and '..' not in package,'Expected a /Game/ package or object path')
    name=package.split('.',1)[0]
    need(package in (name,name+'.'+Path(name).name),'Use the package or its main object')
    catalog=load(master/'Shared/index.json')
    need(name in catalog['modelOwners'],'No wearable edition for this host. Consult the owning project.')
    relative=catalog['modelOwners'][name]
    entry=Path(relative).parts[0]
    need(re.fullmatch(r'ue_[a-z0-9_]+|Shared',entry),entry)
    spec=load(master/entry/'index.json')
    need(spec['id']==entry and sha(master/entry/'PackageGraph.json')==spec['packageGraphSha'],entry)
    key=digest(name.encode('utf8'))[:24]
    row=spec['geometry'][key]
    need(row['input']==relative==entry+'/Models/'+key+'.fbx.z' and row['package']==name,name)
    sections=catalog['loadedMaterialSections'][name]
    need(row['sha256']==sections['sha256']and row['slots']==sections['slots'],'Slot or source mismatch')
    target=root/'Work'/work_name
    fresh(target)
    raw=source_bytes(master,row)
    with (target/(key+'.fbx')).open('xb')as f:
        f.write(raw)
    need(sha(target/(key+'.fbx'))==row['fbx_sha256'],key)
    save(target/'Source.json',dict(edition=entry,model=row,renderLevels=sections['levels'],
        note='Editable LOD0 reconstruction. Preserve the installed UE package for native LODs, cloth and physical settings.'))
    geometry(target,{key:row},lambda _:raw,True,1)
    output=target/'scene-00/Editable'/(key+'.blend')
    need(output.is_file(),output)
    print(output)


if __name__=='__main__':
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('package')
    cli.add_argument('work_name')
    options=cli.parse_args()
    retrieve(options.package,options.work_name)
