"""Revise only the new, not yet published 12 lining textures. Archive the first bake and source digests."""
from author import *
import shutil
def update_lining():
    folder=batch/'SurfaceR2'
    ledger=batch/'SleeveR1/saved.json'
    earlier=folder/'first_bake.json'
    if not earlier.is_file():save(earlier,read(ledger))
    original=read(earlier);rows=read(ledger)
    revised={}
    for ref,q in original.items():
        if '/SleeveR1/Surface/T_Wear_' not in ref:continue
        n=ref.split('/')[-1]
        path=disk(ref)
        f=source/'SurfaceR2/Maps'/(n.removeprefix('T_Wear_')+'.png')
        if rows[ref]['stamp']==sha(f) and rows[ref]['sha256']==sha(path):
            revised[ref]=rows[ref];continue
        if sha(path)!=q['sha256'] or E.get_metadata_tag(load(ref),'WardrobeBatch')!='SleeveR1':
            raise RuntimeError('Changed staged material '+ref)
        for ext in ('.uasset','.ubulk','.uexp'):
            old=path.with_suffix(ext)
            if old.exists()and not (folder/old.name).exists():shutil.copy2(old,folder/old.name)
        task=u.AssetImportTask()
        task.filename=str(f);task.destination_path=ref.rsplit('/',1)[0];task.destination_name=n
        task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
        A.import_asset_tasks([task])
        t=load(ref)
        if not any(x.split('.')[0]==ref for x in task.imported_object_paths):raise RuntimeError('Unexpected output '+str(task.imported_object_paths))
        role=n.split('_')[-1]
        bucket=dict(BaseColor=u.TextureCompressionSettings.TC_DEFAULT,NormalDX=u.TextureCompressionSettings.TC_NORMALMAP,ORM=u.TextureCompressionSettings.TC_MASKS)
        for k,v in dict(srgb=role=='BaseColor',flip_green_channel=False,compression_no_alpha=True,never_stream=False,
              address_x=u.TextureAddress.TA_WRAP,address_y=u.TextureAddress.TA_WRAP,compression_settings=bucket[role]).items():t.set_editor_property(k,v)
        E.set_metadata_tag(t,'WardrobeBatch','SurfaceR2')
        if not E.save_loaded_asset(t,False):raise RuntimeError('Texture save '+ref)
        rows[ref]=dict(path=q['path'],stamp=sha(f),sha256=sha(path),source=str(f))
        if rows[ref]['sha256']==q['sha256']:raise ValueError('unchanged '+ref)
        save(ledger,rows);revised[ref]=rows[ref]
    if len(revised)!=12:raise ValueError(len(revised))
    save(folder/'saved.json',revised)
    u.log('WARD_SURFACE 12/12')
