"""Queued import of the six AP725 keys in both raw and framed form."""
from pathlib import Path
import sys,os,shutil,gc,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths725icons import *
sys.path.insert(0,str(ROOT/'Tools'/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as ue
KEYS=['ue_725_'+x for x in ('category_barrel','barrel_false','barrel_725_short_barrel','stock_false','stock_725_stockless','stock_725_xuanyu')]
TEXROOT='/Game/ColdSteelData/AttachmentIcons20260913'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def install():
    tools=ue.AssetToolsHelpers.get_asset_tools()
    backup=WORK/'Before'/'Icons'
    backup.mkdir(exist_ok=True,parents=True)
    log=OUT/'deployed.json'
    record=read(log) if log.exists() else {}
    inputs=[]
    previous=WORK/'Before'/'baseline.json'
    hashes=read(previous) if previous.exists() else {}
    for key in KEYS:
        for group in ('Raw','FramedFirearms'):
            suffix='' if group=='Raw' else '/FramedFirearms'
            dest=TEXROOT+suffix
            target=(ICONS if not suffix else FRAMES)/(key+'.png')
            file=OUT/group/target.name
            path=dest+'/'+key
            if not file.is_file():raise FileNotFoundError(file)
            for ext in ('.png','.uasset','.uexp','.ubulk'):
                old=target.with_suffix(ext)
                rel=old.relative_to(ICONS)
                if str(rel) not in hashes:
                    hashes[str(rel)]=sha(old) if old.exists() else None
                    if old.is_file():
                        snap=backup/rel;snap.parent.mkdir(parents=True,exist_ok=True)
                        if not snap.exists():shutil.copy2(old,snap)
            inputs.append((path,key,file,target,dest))
    write(previous,hashes)
    for path,key,file,target,dest in inputs:
        digest=sha(file)
        if path in record and record[path]['sha256']==digest and target.exists() and sha(target)==digest and ue.EditorAssetLibrary.does_asset_exist(path):continue
        if target.exists() and sha(target) not in (hashes[str(target.relative_to(ICONS))],digest):
            raise RuntimeError('Parallel icon change: '+str(target))
        temp=target.with_name(target.name+'.ap725_incoming')
        shutil.copy2(file,temp)
        os.replace(temp,target)
        task=ue.AssetImportTask()
        task.filename=str(target);task.destination_path=dest;task.destination_name=key
        task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
        tools.import_asset_tasks([task])
        if not task.imported_object_paths:raise RuntimeError('Texture import returned no object: '+path)
        tex=ue.load_asset(path)
        if not tex:raise RuntimeError('Texture not loaded: '+path)
        tex.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property('lod_group',ue.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property('srgb',True)
        tex.set_editor_property('never_stream',True)
        tex.set_editor_property('mip_gen_settings',ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.modify()
        if not ue.EditorAssetLibrary.save_loaded_asset(tex,False):raise RuntimeError('Cannot save '+path)
        record[path]=dict(sha256=digest,texture=tex.get_path_name(),size=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()],png=str(target.relative_to(ROOT)))
        write(log,record)
        print('AP725_ICON_SAVED',path,record[path]['size'],flush=True)
    print('AP725_ICONS_DONE',len(record),flush=True)
install()
gc.collect()
