"""Protect three related AKM accessory sources. Do not repair or replace any missing input."""
from inputs11 import *
from scenes import parse as scan,Scene
OLD_LINKS={'balanced_reargrip':'RearGripFinish20260913/AKM/balanced',
           'flashlight':'TacticalDevices20260913/HunyuanV3/AKM/flashlight',
           'laser':'TacticalDevices20260913/AKM/laser'}
def reference():
    originals=load(REC/'A762/manifest.json')
    result={};out={}
    for key,folder in OLD_LINKS.items():
        src=D/folder
        raw=src/'Editable.blend'
        target=model/'Accessories05'/('SM_A762_'+key+'.blend')
        physical=UE/'Weapons/A762/Accessories05/Meshes'/(target.stem+'.uasset')
        require(sha(target)==originals[target.relative_to(D).as_posix()]['sha256'],target)
        for p in files(src):out[p.relative_to(D).as_posix()]=p
        missing={}
        packed={row['name']:row for row in scan(Scene(raw))['images']}
        for tag,item,path in scan(Scene(target))['external']:
            loc=(target.parent/path[2:]).resolve()
            if loc.exists():continue
            require(tag=='image' and path.startswith('//') and loc.is_relative_to(src) and item in packed,path)
            missing[item]=dict(broken=path,related_sha256=packed[item]['sha'],related_bytes=packed[item]['size'])
        result[key]=dict(source=str(raw),source_sha=sha(raw),old=str(target),old_sha=sha(target),missing=missing,package=str(physical),asset_sha=sha(physical))
    require(sum(len(x['missing']) for x in result.values())==4 and len(out)==6,'accessories changed')
    return result,out
def guard_related():
    data,fileset=reference()
    stamp=load(REC/'Related/inputs-verified.json')
    listing=load(REC/'Related/inputs-manifest.json')
    require(stamp==load(NAS/'Related/inputs-verified.json') and sha(NAS/'Related/inputs-manifest.json')==stamp['manifestSHA256']==sha(REC/'Related/inputs-manifest.json'),'related manifest')
    require(Path(stamp['archive']).stat().st_size==stamp['stored'],'related archive')
    require(data==load(REC/'A762/accessories.json') and set(fileset)=={k for k,r in listing.items()if not r['stream']},'related inputs')
    for key,row in listing.items():
        p=Path(row['path'])
        require(plain(p) and sha(Path(str(p)+row['stream']))==row['sha256'],key)
        if not row['stream']:require(all(row[k]==v for k,v in ident(p).items()),key)
if __name__=='__main__':
    data,fileset=reference()
    dump(REC/'A762/accessories.json',data)
    archive('Related','Inputs',fileset)
    guard_related()
